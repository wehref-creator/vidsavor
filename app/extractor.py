import re
import math
import html as html_lib
import logging
import urllib.parse
import base64
import json
from typing import Dict, Any, List, Optional
import requests
import yt_dlp

logger = logging.getLogger(__name__)

USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'

def human_filesize(num_bytes: Optional[int]) -> str:
    """Format bytes into readable size string."""
    if not num_bytes or num_bytes <= 0:
        return "Unknown Size"
    units = ['B', 'KB', 'MB', 'GB']
    i = 0
    size = float(num_bytes)
    while size >= 1024.0 and i < len(units) - 1:
        size /= 1024.0
        i += 1
    return f"{size:.1f} {units[i]}"

def estimate_stream_size(height: int, duration_sec: Optional[float], is_audio: bool = False, abr: Optional[int] = None) -> str:
    """Provide realistic filesize estimate in MB when CDN omits Content-Length."""
    d = float(duration_sec) if duration_sec and duration_sec > 0 else 30.0
    if is_audio:
        bitrate = abr if abr and abr > 0 else 128
        bytes_val = int((bitrate * 1024 / 8) * d)
    else:
        if height >= 1440:
            bitrate = 5500
        elif height >= 1080:
            bitrate = 3200
        elif height >= 720:
            bitrate = 1600
        elif height >= 480:
            bitrate = 850
        elif height > 0:
            bitrate = 500
        else:
            bitrate = 1500
        bytes_val = int((bitrate * 1024 / 8) * d)
    return human_filesize(bytes_val)

def format_duration(seconds: Optional[int]) -> str:
    """Format seconds into MM:SS or HH:MM:SS."""
    if not seconds or seconds <= 0:
        return ""
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

def detect_platform(url: str) -> str:
    """Identify which platform the given URL belongs to."""
    u = url.lower()
    if 'youtube.com' in u or 'youtu.be' in u:
        return 'youtube'
    if 'instagram.com' in u or 'instagr.am' in u:
        return 'instagram'
    if 'tiktok.com' in u or 'douyin.com' in u:
        return 'tiktok'
    if 'facebook.com' in u or 'fb.watch' in u or 'fb.com' in u:
        return 'facebook'
    if 'pinterest.com' in u or 'pin.it' in u:
        return 'pinterest'
    if 'twitter.com' in u or 'x.com' in u or 't.co/' in u:
        return 'twitter'
    if 'reddit.com' in u or 'v.redd.it' in u:
        return 'reddit'
    if 'threads.net' in u:
        return 'threads'
    return 'universal'

def canonicalize_url(raw_url: str) -> str:
    """Normalize short-links, mobile links, and platform-specific formats."""
    url = raw_url.strip()

    # Follow short-links for known redirect domains (pin.it handled separately to avoid cookie-wall redirect)
    if 'pin.it' in url.lower():
        try:
            cur_u = url
            for _ in range(5):
                r_redir = requests.get(cur_u, allow_redirects=False, headers={'User-Agent': USER_AGENT}, timeout=5)
                loc = r_redir.headers.get('Location')
                if not loc:
                    break
                if not loc.startswith('http'):
                    loc = urllib.parse.urljoin(cur_u, loc)
                cur_u = loc
                pin_m = re.search(r'/pin/([0-9]+)', cur_u)
                if pin_m:
                    url = f"https://www.pinterest.com/pin/{pin_m.group(1)}/"
                    break
        except Exception:
            pass
    elif any(short in url.lower() for short in ['fb.watch', 'fb.me', 'facebook.com/share/', 't.co', 'bit.ly', 'vm.tiktok.com', 'vt.tiktok.com']):
        try:
            s = requests.Session()
            s.headers.update({
                'User-Agent': USER_AGENT,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9'
            })
            resp = s.get(url, allow_redirects=True, timeout=6)
            if resp.url and resp.url.startswith("http"):
                url = resp.url
        except Exception:
            pass

    # YouTube canonicalization (Shorts, youtu.be, embed, watch?v=, mobile -> clean watch?v=ID)
    if 'youtube.com' in url.lower() or 'youtu.be' in url.lower():
        m = (
            re.search(r'(?:v=|\/v\/|\/embed\/|\/shorts\/|\/live\/|youtu\.be\/)([a-zA-Z0-9_-]{11})', url) or
            re.search(r'(?:^|[\?&])v=([a-zA-Z0-9_-]{11})', url)
        )
        if m:
            return f"https://www.youtube.com/watch?v={m.group(1)}"

    # TikTok parameter cleanup (Strip tracking query strings like ?lang=en, ?_r=1)
    if 'tiktok.com' in url.lower():
        url = re.sub(r'[?&](lang|is_from_webapp|sender_device|_r|_t|ug_btm|utm_[^&]+)=[^&#]*', '', url)
        if url.endswith('?') or url.endswith('&'):
            url = url[:-1]

    # Instagram parameter cleanup
    if 'instagram.com' in url.lower() or 'instagr.am' in url.lower():
        url = re.sub(r'[?&](igsh|utm_[^&]+|ig_mid)=[^&#]*', '', url)
        if url.endswith('?') or url.endswith('&'):
            url = url[:-1]

    # Facebook normalization & parameter cleanup
    if 'facebook.com' in url.lower() or 'fb.com' in url.lower():
        url = re.sub(r'^https?://(?:m|mbasic|mobile|touch|web)\.facebook\.com', 'https://www.facebook.com', url, flags=re.IGNORECASE)
        url = re.sub(r'[?&](mibextid|sfnsn|rdid|ref|fs|paipv|eav)=[^&#]*', '', url)
        if url.endswith('?') or url.endswith('&'):
            url = url[:-1]

    # Pinterest canonicalization (in.pinterest.com, pin.it, etc. -> https://www.pinterest.com/pin/ID/)
    if 'pinterest.com' in url.lower() or 'pinimg.com' in url.lower():
        pin_m = re.search(r'/pin/(?:[^/]+--)?([0-9]+)', url) or re.search(r'pin_id=([0-9]+)', url)
        if pin_m:
            url = f"https://www.pinterest.com/pin/{pin_m.group(1)}/"
        else:
            url = re.sub(r'https?://[a-zA-Z0-9_-]+\.pinterest\.com', 'https://www.pinterest.com', url)

    return url

def decode_hunter(h_str: str, n_str: str, t_val: int, e_val: int) -> str:
    """Decodes Dean Edwards / Hunter packed JavaScript used by SaveInsta/SaveVids."""
    r_out = ""
    i = 0
    length = len(h_str)
    sep = n_str[e_val]
    while i < length:
        s = ""
        while i < length and h_str[i] != sep:
            s += h_str[i]
            i += 1
        i += 1
        for j in range(len(n_str)):
            s = s.replace(n_str[j], str(j))
        if s:
            try:
                char_code = int(s, e_val) - t_val
                if char_code > 0:
                    r_out += chr(char_code)
            except Exception:
                pass
    try:
        return urllib.parse.unquote(r_out)
    except Exception:
        return r_out

def unpack_token_url(url: Optional[str]) -> str:
    """
    Unpacks direct origin CDN media URLs (e.g. scontent.cdninstagram.com, fbcdn.net)
    from JWT-proxied links (dl.snapcdn.app, d.rapidcdn.app, savevids, saveinsta).
    """
    if not url or not isinstance(url, str):
        return "" if url is None else url

    url = url.strip()
    # Preserve signed download gateways (rapidcdn, grapweb, snapcdn) without unpacking
    if any(k in url for k in ['rapidcdn.app', 'grapweb.com', 'download.php']):
        return url

    if "token=" in url:
        try:
            match = re.search(r'[?&]token=([^&#\s]+)', url)
            if match:
                token_str = match.group(1)
                parts = token_str.split('.')
                if len(parts) >= 2:
                    payload = parts[1]
                    payload += '=' * (-len(payload) % 4)
                    raw_bytes = base64.urlsafe_b64decode(payload.encode('ascii'))
                    data = json.loads(raw_bytes.decode('utf-8', errors='ignore'))
                    if isinstance(data, dict) and data.get("url") and isinstance(data["url"], str):
                        cand = data["url"].strip().replace('&amp;', '&')
                        if cand.startswith("http"):
                            return unpack_token_url(cand)
        except Exception:
            pass

    return url

def sanitize_result(res: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Sanitizes all media URLs in an extraction result to direct origin CDN links and ensures audio stream availability."""
    if not res or not isinstance(res, dict):
        return res
    if res.get("download"):
        res["download"] = unpack_token_url(res["download"])
    if res.get("thumbnail"):
        res["thumbnail"] = unpack_token_url(res["thumbnail"])
    if res.get("results") and isinstance(res["results"], list):
        for item in res["results"]:
            if isinstance(item, dict):
                if item.get("url"):
                    item["url"] = unpack_token_url(item["url"])
                if item.get("thumbnail"):
                    item["thumbnail"] = unpack_token_url(item["thumbnail"])

        # Ensure an Audio (MP3) extraction option is always available for any video stream
        has_audio = any(r.get("type") == "audio" or r.get("format") == "mp3" for r in res["results"] if isinstance(r, dict))
        has_video = any(r.get("type") == "video" for r in res["results"] if isinstance(r, dict))
        if not has_audio and has_video:
            primary_vid = next(r for r in res["results"] if isinstance(r, dict) and r.get("type") == "video")
            res["results"].append({
                "url": primary_vid["url"],
                "token": primary_vid.get("token"),
                "type": "audio",
                "quality": "Original Audio (MP3)",
                "format": "mp3",
                "has_audio": True,
                "size": "Audio Stream",
                "thumbnail": res.get("thumbnail") or primary_vid.get("thumbnail", "")
            })
    return res

class MediaExtractor:
    def __init__(self):
        self.ydl_opts_base = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'extract_flat': False,
            'noplaylist': True,
            'socket_timeout': 8,
            'extractor_args': {'youtube': {'player_client': ['ios', 'android', 'mweb', 'web']}},
            'user_agent': USER_AGENT,
        }

    def extract(self, raw_url: str) -> Dict[str, Any]:
        """Main multi-platform extraction pipeline."""
        if not raw_url or not raw_url.strip():
            return {"status": "error", "message": "Please provide a valid media link."}

        url = canonicalize_url(raw_url)
        platform = detect_platform(url)

        # 1. YouTube Dedicated Handler
        if platform == 'youtube':
            res = self._extract_youtube(url)
            if res and res.get('status') == 'success' and res.get('results'):
                return sanitize_result(res)

        # 2. TikTok Dedicated Handler
        elif platform == 'tiktok':
            res = self._extract_tiktok(url)
            if res and res.get('status') == 'success' and res.get('results'):
                return sanitize_result(res)

        # 3. Instagram Dedicated Handler
        elif platform == 'instagram':
            res = self._extract_instagram(url)
            if res and res.get('status') == 'success' and res.get('results'):
                return sanitize_result(res)

        # 4. Facebook Dedicated Handler
        elif platform == 'facebook':
            res = self._extract_facebook(url)
            if res and res.get('status') == 'success' and res.get('results'):
                return sanitize_result(res)

        # 5. Pinterest Dedicated Handler
        elif platform == 'pinterest':
            res = self._extract_pinterest(url)
            if res and res.get('status') == 'success' and res.get('results'):
                return sanitize_result(res)

        # 6. Twitter / X Dedicated Handler
        elif platform == 'twitter':
            res = self._extract_twitter(url)
            if res and res.get('status') == 'success' and res.get('results'):
                return sanitize_result(res)

        # Fallback to Universal yt-dlp
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts_base) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    parsed = self._parse_info(info, platform, url)
                    if parsed and parsed.get('results'):
                        return sanitize_result(parsed)
        except Exception as e:
            logger.warning(f"Universal yt-dlp fallback error: {e}")

        # Fallback to OpenGraph Scraper (Only for photo platforms; never return photo-only for video platforms like YouTube & TikTok)
        if platform not in ['youtube', 'tiktok']:
            og_res = self._extract_opengraph(url, platform)
            if og_res and og_res.get('status') == 'success' and og_res.get('results'):
                return sanitize_result(og_res)

        # Informative error message based on platform
        error_messages = {
            'youtube': "Could not fetch YouTube video. Please verify the video is public, accessible, and not age-restricted.",
            'instagram': "Could not fetch Instagram post or reel. Please verify the account is public (not private) and the post has not been deleted.",
            'tiktok': "Could not fetch TikTok video. Please ensure the link is a valid public TikTok video URL and try again.",
            'facebook': "Could not fetch Facebook video. Please make sure the video or reel is public and accessible without login.",
            'twitter': "Could not fetch Twitter/X media. Please ensure the post contains a video or photo and is from a public account.",
            'pinterest': "Could not fetch Pinterest pin. Please ensure the pin is public and accessible.",
        }
        return {
            "status": "error",
            "message": error_messages.get(platform, "Media not found! Please check that the link is valid and from a public post, then retry.")
        }

    # =========================================================================
    # 1. YOUTUBE EXTRACTOR (FreeVideoSave Direct Stream Model)
    # =========================================================================
    def _extract_youtube(self, url: str) -> Optional[Dict[str, Any]]:
        # Extract 11-char video ID and ensure clean canonical URL
        m = (
            re.search(r'(?:v=|\/v\/|\/embed\/|\/shorts\/|\/live\/|youtu\.be\/)([a-zA-Z0-9_-]{11})', url) or
            re.search(r'(?:^|[\?&])v=([a-zA-Z0-9_-]{11})', url)
        )
        video_id = m.group(1) if m else None
        clean_url = f"https://www.youtube.com/watch?v={video_id}" if video_id else url

        # Tier 0: FreeVideoSave Instant Direct Stream Engine (Zero conversion delay)
        try:
            fvs_resp = requests.post(
                "https://freevideosave.com/fetch",
                json={"url": url if ('youtube.com' in url or 'youtu.be' in url) else clean_url},
                headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'},
                timeout=12
            )
            if fvs_resp.status_code == 200:
                fvs_data = fvs_resp.json()
                if fvs_data.get("status") == "success" and fvs_data.get("results"):
                    title = fvs_data.get("title") or "YouTube Video"
                    thumbnail = fvs_data.get("thumbnail") or (f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg" if video_id else "")
                    author = "YouTube Creator"
                    duration_sec: Optional[float] = None

                    # Fetch clean channel/author name via official YouTube oEmbed
                    try:
                        oe = requests.get(
                            f"https://www.youtube.com/oembed?url={urllib.parse.quote(clean_url)}&format=json",
                            timeout=3
                        )
                        if oe.status_code == 200:
                            oe_j = oe.json()
                            if oe_j.get("author_name"):
                                author = oe_j["author_name"]
                            if title == "YouTube Video" and oe_j.get("title"):
                                title = oe_j["title"]
                    except Exception:
                        pass

                    combined_itags = {'18', '22', '37', '38', '59', '78'}
                    vid_buckets: Dict[Any, Dict[str, Any]] = {}
                    best_m4a: Optional[Dict[str, Any]] = None
                    best_opus: Optional[Dict[str, Any]] = None

                    for item in fvs_data.get("results", []):
                        raw_u = item.get("url") or ""
                        if not raw_u:
                            continue
                        full_u = ("https://freevideosave.com" + raw_u) if raw_u.startswith("/") else raw_u
                        inner_qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_u).query)
                        inner_u = inner_qs.get("url", [""])[0]
                        g_qs = urllib.parse.parse_qs(urllib.parse.urlparse(inner_u).query) if inner_u else {}
                        itag = g_qs.get("itag", [""])[0]
                        clen = int(g_qs.get("clen", ["0"])[0] or 0)
                        mime = (g_qs.get("mime", [""])[0] or "").lower()
                        if duration_sec is None and g_qs.get("dur"):
                            try:
                                duration_sec = float(g_qs["dur"][0])
                            except Exception:
                                pass

                        q_raw = str(item.get("quality") or "").strip()
                        i_type = item.get("type") or "video"

                        if i_type == "video":
                            has_aud = itag in combined_itags
                            is_mp4 = ("mp4" in mime) or (not mime)
                            # Prefer MP4 (H.264/avc1 has largest clen among mp4) over WebM/AV1
                            score = (1 if is_mp4 else 0, clen)
                            b_key = (q_raw.lower(), has_aud)
                            if b_key not in vid_buckets or score > vid_buckets[b_key]["_score"]:
                                q_m = re.search(r'(\d+)p', q_raw)
                                res_num = int(q_m.group(1)) if q_m else 0
                                if has_aud:
                                    label = f"{q_raw} (With Sound)"
                                elif res_num >= 2160:
                                    label = f"{q_raw} 4K (Video Only)"
                                elif res_num >= 1440:
                                    label = f"{q_raw} 2K (Video Only)"
                                elif res_num >= 1080:
                                    label = f"{q_raw} Full HD (Video Only)"
                                elif res_num >= 720:
                                    label = f"{q_raw} HD (Video Only)"
                                else:
                                    label = f"{q_raw} (Video Only)"

                                size_lbl = human_filesize(clen) if clen > 0 else estimate_stream_size(res_num, duration_sec)
                                vid_buckets[b_key] = {
                                    "url": full_u,
                                    "type": "video",
                                    "quality": label,
                                    "has_audio": has_aud,
                                    "format": "mp4" if is_mp4 else "webm",
                                    "size": size_lbl,
                                    "thumbnail": thumbnail,
                                    "_res": res_num,
                                    "_fps": 60 if "60" in q_raw else 30,
                                    "_clen": clen,
                                    "_score": score,
                                }
                        elif i_type == "audio":
                            is_m4a = ("mp4" in mime) or (itag in ('139', '140', '141'))
                            aud_entry = {
                                "url": full_u,
                                "type": "audio",
                                "quality": f"Original Audio ({q_raw or '128kbps'})",
                                "has_audio": True,
                                "format": "m4a" if is_m4a else "webm",
                                "size": human_filesize(clen) if clen > 0 else estimate_stream_size(0, duration_sec, is_audio=True, abr=128),
                                "thumbnail": thumbnail,
                                "_clen": clen,
                            }
                            if is_m4a:
                                if best_m4a is None or clen > best_m4a["_clen"]:
                                    best_m4a = aud_entry
                            else:
                                if best_opus is None or clen > best_opus["_clen"]:
                                    best_opus = aud_entry

                    # Drop Video-Only duplicate for resolutions that already have a Sound-On stream (e.g. 360p)
                    sound_res_set = {v["_res"] for v in vid_buckets.values() if v["has_audio"]}
                    clean_videos = [
                        v for v in vid_buckets.values()
                        if v["has_audio"] or v["_res"] not in sound_res_set
                    ]
                    # Order: Sound-On combined streams first, then highest-resolution Video-Only streams (4K -> 1080p -> 720p -> 480p -> ...)
                    clean_videos.sort(key=lambda x: (1 if x["has_audio"] else 0, x["_res"], x["_fps"], x["_clen"]), reverse=True)

                    clean_results: List[Dict[str, Any]] = []
                    for v in clean_videos:
                        clean_results.append({k: val for k, val in v.items() if not k.startswith("_")})

                    chosen_aud = best_m4a or best_opus
                    if chosen_aud:
                        clean_results.append({k: val for k, val in chosen_aud.items() if not k.startswith("_")})

                    if thumbnail:
                        clean_results.append({
                            "url": thumbnail,
                            "type": "photo",
                            "quality": "HD Cover Poster (JPG)",
                            "has_audio": False,
                            "format": "jpg",
                            "size": "Original JPG",
                            "thumbnail": thumbnail
                        })

                    if clean_results:
                        return {
                            "status": "success",
                            "title": title,
                            "thumbnail": thumbnail,
                            "type": "video",
                            "download": clean_results[0]["url"],
                            "author": author,
                            "duration": format_duration(int(round(duration_sec))) if duration_sec else "",
                            "platform": "youtube",
                            "results": clean_results
                        }
        except Exception as fvs_err:
            logger.warning(f"FreeVideoSave YouTube error: {fvs_err}")

        # Tier 1: yt-dlp Progressive Extractor Fallback
        try:
            ydl_opts = dict(self.ydl_opts_base)
            ydl_opts['format'] = 'best[ext=mp4]/best'
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(clean_url, download=False)
                if info:
                    parsed = self._parse_info(info, 'youtube', clean_url)
                    if parsed and parsed.get('results'):
                        return parsed
        except Exception as e:
            logger.warning(f"YouTube yt-dlp fallback error: {e}")

        # Tier 2: Grapweb Fallback
        gw_headers = {
            'User-Agent': USER_AGENT,
            'X-Forwarded-For': '103.240.235.10',
            'X-Real-IP': '103.240.235.10',
            'Client-IP': '103.240.235.10'
        }
        for attempt_method in ['GET', 'POST']:
            try:
                if attempt_method == 'GET':
                    gw_resp = requests.get(
                        f"https://grapweb.com/youtube/api.php?url={urllib.parse.quote(clean_url)}",
                        headers=gw_headers,
                        timeout=7
                    )
                else:
                    gw_resp = requests.post(
                        "https://grapweb.com/youtube/api.php",
                        data={"url": clean_url},
                        headers=gw_headers,
                        timeout=7
                    )
                if gw_resp.status_code == 200:
                    gw_json = gw_resp.json()
                    if gw_json.get("status") == "success" and gw_json.get("data"):
                        info = gw_json["data"]
                        title = info.get("title") or "YouTube Video"
                        thumbnail = info.get("thumbnail") or (f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg" if video_id else "")
                        author = info.get("author") or "YouTube Creator"
                        duration = info.get("durationFormatted") or ""
                        clean_results = []
                        for v in info.get("videos", [])[:6]:
                            dl_val = v.get('download_url') or ''
                            rc = v.get('resource_content') or ''
                            if dl_val or rc:
                                clean_results.append({
                                    "url": dl_val if dl_val else clean_url,
                                    "token": rc if rc else dl_val,
                                    "resource_content": rc,
                                    "type": "video",
                                    "quality": v.get('quality') or 'HD MP4',
                                    "has_audio": True,
                                    "format": "mp4",
                                    "size": v.get('sizeFormatted') or 'HD Stream',
                                    "thumbnail": thumbnail
                                })
                        if clean_results:
                            return {
                                "status": "success",
                                "title": title,
                                "thumbnail": thumbnail,
                                "type": "video",
                                "download": clean_results[0]["url"],
                                "author": author,
                                "duration": duration,
                                "platform": "youtube",
                                "results": clean_results
                            }
            except Exception as gw_err:
                logger.warning(f"Grapweb YouTube {attempt_method} error: {gw_err}")

        return None

    # =========================================================================
    # 2. TIKTOK EXTRACTOR
    # =========================================================================
    def _extract_tiktok(self, url: str) -> Optional[Dict[str, Any]]:
        # Clean URL query params (?lang=en, etc.)
        clean_url = re.sub(r'[?&].*', '', url).strip()

        # Tier 0: Hostinger Grapweb TikTok API (High Speed, Direct Unwatermarked HD & Audio)
        try:
            r = requests.get(f"https://grapweb.com/tiktok/api.php?url={urllib.parse.quote(clean_url)}", timeout=7, headers={'User-Agent': USER_AGENT})
            if r.status_code == 200:
                d = r.json()
                if d.get("status") == "success" and d.get("medias"):
                    title = d.get("title") or "TikTok Video Without Watermark"
                    thumb = d.get("thumbnail") or ""
                    author_obj = d.get("author") or {}
                    author = author_obj.get("name") or author_obj.get("username") or "TikTok Creator"
                    results = []
                    seen_urls = set()

                    for m in d["medias"]:
                        m_url = m.get("url")
                        if not m_url or m_url in seen_urls:
                            continue
                        seen_urls.add(m_url)
                        q = m.get("quality") or "HD No Watermark"
                        fmt = (m.get("format") or "mp4").lower()
                        is_aud = (fmt == "mp3" or "audio" in q.lower())
                        dl_endpoint = f"https://grapweb.com/tiktok/download.php?url={urllib.parse.quote(m_url)}&title={urllib.parse.quote(title)}&ext={fmt}"
                        results.append({
                            "url": dl_endpoint,
                            "type": "audio" if is_aud else "video",
                            "quality": q,
                            "format": fmt,
                            "has_audio": True,
                            "size": "Original HD Stream",
                            "thumbnail": thumb
                        })

                    if thumb and thumb not in seen_urls:
                        results.append({
                            "url": thumb,
                            "type": "photo",
                            "quality": "Cover Photo (JPG)",
                            "format": "jpg",
                            "has_audio": False,
                            "size": "Original JPG",
                            "thumbnail": thumb
                        })

                    # ONLY return success if at least one actual video stream was found
                    if results and any(r_item.get("type") == "video" for r_item in results):
                        main_vid = next((r_item for r_item in results if r_item.get("type") == "video"), results[0])
                        return {
                            "status": "success",
                            "title": title[:100],
                            "thumbnail": thumb,
                            "type": "video",
                            "download": main_vid["url"],
                            "author": author,
                            "duration": "",
                            "platform": "tiktok",
                            "results": results
                        }
        except Exception as gw_err:
            logger.warning(f"TikTok Grapweb error: {gw_err}")

        # Tier 1: FreeVideoSave High-Speed Direct Stream Extractor
        try:
            fvs_r = requests.post("https://freevideosave.com/fetch", json={"url": url}, headers={'User-Agent': USER_AGENT}, timeout=6)
            if fvs_r.status_code == 200:
                fvs_d = fvs_r.json()
                if fvs_d.get("status") == "success" and fvs_d.get("results"):
                    title = fvs_d.get("title") or "TikTok Video Without Watermark"
                    thumb = fvs_d.get("thumbnail") or ""
                    results = []
                    seen_urls = set()
                    for item in fvs_d.get("results", []):
                        u = item.get("url") or ""
                        if not u or u in seen_urls:
                            continue
                        seen_urls.add(u)
                        if u.startswith("/"):
                            u = "https://freevideosave.com" + u
                        t = item.get("type") or "video"
                        q = item.get("quality") or ("HD Video (No Watermark)" if t == "video" else "Original Audio")
                        results.append({
                            "url": u,
                            "type": t,
                            "quality": "Without Watermark (HD)" if "hd" in str(q).lower() else q,
                            "format": "mp3" if t == "audio" else "mp4",
                            "has_audio": True,
                            "size": "Original HD Stream",
                            "thumbnail": thumb
                        })
                    if thumb and thumb not in seen_urls:
                        results.append({
                            "url": thumb,
                            "type": "photo",
                            "quality": "Cover Photo (JPG)",
                            "format": "jpg",
                            "has_audio": False,
                            "size": "Original JPG",
                            "thumbnail": thumb
                        })
                    if results:
                        return {
                            "status": "success",
                            "title": title[:100],
                            "thumbnail": thumb,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": "TikTok Creator",
                            "duration": "",
                            "platform": "tiktok",
                            "results": results
                        }
        except Exception as fvs_err:
            logger.warning(f"TikTok FreeVideoSave error: {fvs_err}")

        # Tier 1: SSSTik High-Speed Unwatermarked Extractor
        try:
            s_ss = requests.Session()
            r_ss = s_ss.get('https://ssstik.io/en', headers={'User-Agent': USER_AGENT}, timeout=5)
            m_tt = re.search(r"s_tt\s*=\s*['\"]([^'\"]+)['\"]|tt:\s*['\"]([^'\"]+)['\"]|data-tt=[\"']([^\"']+)[\"']", r_ss.text)
            tt_val = (m_tt.group(1) or m_tt.group(2) or m_tt.group(3)) if m_tt else 'YW1icm9zaWE='
            r_post = s_ss.post('https://ssstik.io/abc?url=dl', data={'id': url, 'locale': 'en', 'tt': tt_val}, headers={'User-Agent': USER_AGENT, 'Referer': 'https://ssstik.io/en'}, timeout=7)
            if r_post.status_code == 200:
                html = r_post.text
                tm = re.search(r'<h2>([^<]+)</h2>|<p class="maintext">([^<]+)</p>', html)
                title = (tm.group(1) or tm.group(2)).strip() if tm else "TikTok Video Without Watermark"
                im = re.search(r'<img[^>]+src="([^"]+)"', html)
                thumb = im.group(1) if im else ""

                results = []
                seen_urls = set()

                # Robust <a> tag extraction handling nested SVG and SPAN tags inside the anchor
                for a_match in re.finditer(r'<a\s+([^>]+)>(.*?)</a>', html, re.DOTALL):
                    attrs = a_match.group(1)
                    inner = a_match.group(2)

                    href_m = re.search(r'href=["\']([^"\']+)["\']', attrs)
                    if not href_m:
                        continue
                    href = href_m.group(1).strip()
                    if not href.startswith('http') or href in seen_urls:
                        continue

                    clean_text = re.sub(r'<[^>]+>', ' ', inner).strip().lower()
                    if any(k in clean_text for k in ['without watermark', 'download', 'direct', 'mp3']) or 'download_link' in attrs:
                        is_mp3 = 'mp3' in clean_text or 'music' in attrs.lower()
                        seen_urls.add(href)

                        if not is_mp3:
                            results.append({
                                "url": href,
                                "type": "video",
                                "quality": "HD (No Watermark)",
                                "format": "mp4",
                                "has_audio": True,
                                "size": "Original HD Stream",
                                "thumbnail": thumb
                            })
                        else:
                            results.append({
                                "url": href,
                                "type": "audio",
                                "quality": "Original Audio (MP3)",
                                "format": "mp3",
                                "has_audio": True,
                                "size": "Audio Stream",
                                "thumbnail": thumb
                            })
                            # Direct 1080p unwatermarked video stream encoded inside SSSTik MP3 base64 /m/ link
                            if '/m/' in href:
                                try:
                                    b64_part = href.split('/m/')[1]
                                    b64_part += '=' * (-len(b64_part) % 4)
                                    direct_url = base64.b64decode(b64_part).decode('utf-8', errors='ignore')
                                    if direct_url.startswith('http') and direct_url not in seen_urls:
                                        seen_urls.add(direct_url)
                                        results.insert(0, {
                                            "url": direct_url,
                                            "type": "video",
                                            "quality": "1080p Full HD",
                                            "format": "mp4",
                                            "has_audio": True,
                                            "size": "High Speed HD",
                                            "thumbnail": thumb
                                        })
                                except Exception:
                                    pass

                if thumb and thumb not in seen_urls:
                    results.append({
                        "url": thumb,
                        "type": "photo",
                        "quality": "Cover Photo",
                        "format": "jpg",
                        "has_audio": False,
                        "size": "Original JPG",
                        "thumbnail": thumb
                    })

                if results:
                    return {
                        "status": "success",
                        "title": title[:100],
                        "thumbnail": thumb,
                        "type": results[0]["type"],
                        "download": results[0]["url"],
                        "author": "TikTok Creator",
                        "duration": "",
                        "platform": "tiktok",
                        "results": results
                    }
        except Exception as e:
            logger.warning(f"TikTok SSSTik error: {e}")

        # Tier 2: Hostinger Grapweb TikTok POST API (High Speed, Unwatermarked)
        try:
            r = requests.post("https://grapweb.com/tiktok/api.php", data={"url": url}, timeout=5, headers={'User-Agent': USER_AGENT})
            if r.status_code == 200:
                d = r.json()
                if d.get("status") == "success" and d.get("medias"):
                    title = d.get("title") or "TikTok Video Without Watermark"
                    thumb = d.get("thumbnail") or ""
                    author_obj = d.get("author") or {}
                    author = author_obj.get("name") or author_obj.get("username") or "TikTok Creator"
                    results = []

                    for m in d["medias"]:
                        m_url = m.get("url")
                        if not m_url:
                            continue
                        q = m.get("quality") or "HD No Watermark"
                        fmt = (m.get("format") or "mp4").lower()
                        is_aud = (fmt == "mp3" or "audio" in q.lower())
                        results.append({
                            "url": m_url,
                            "type": "audio" if is_aud else "video",
                            "quality": q,
                            "format": fmt,
                            "has_audio": True,
                            "size": "Original Stream",
                            "thumbnail": thumb
                        })

                    if thumb:
                        results.append({
                            "url": thumb,
                            "type": "photo",
                            "quality": "Cover Photo (JPG)",
                            "format": "jpg",
                            "size": "Original JPG",
                            "thumbnail": thumb
                        })

                    if results:
                        return {
                            "status": "success",
                            "title": title[:100],
                            "thumbnail": thumb,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": author,
                            "duration": "",
                            "platform": "tiktok",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"TikTok Grapweb error: {e}")

        # Tier 2: TikWM API
        try:
            twm_res = requests.get(f"https://www.tikwm.com/api/?url={urllib.parse.quote(url)}", timeout=4, headers={'User-Agent': USER_AGENT})
            if twm_res.status_code == 200:
                tdata = twm_res.json()
                if tdata.get('code') == 0 and tdata.get('data'):
                    d = tdata['data']
                    results = []
                    play_url = d.get('play') or d.get('wmplay')
                    hdplay = d.get('hdplay')
                    music = d.get('music')
                    cover = d.get('cover') or d.get('origin_cover')
                    title = d.get('title') or "TikTok Video Without Watermark"
                    author = d.get('author', {}).get('nickname') or d.get('author', {}).get('unique_id') or "TikTok Creator"
                    duration_s = d.get('duration') or 0

                    if hdplay:
                        results.append({
                            "url": hdplay,
                            "type": "video",
                            "quality": "1080p HD (No Watermark)",
                            "format": "mp4",
                            "has_audio": True,
                            "size": human_filesize(d.get('size')),
                            "thumbnail": cover
                        })
                    if play_url:
                        results.append({
                            "url": play_url,
                            "type": "video",
                            "quality": "HD Video (No Watermark)",
                            "format": "mp4",
                            "has_audio": True,
                            "size": human_filesize(d.get('size')),
                            "thumbnail": cover
                        })
                    if music:
                        results.append({
                            "url": music,
                            "type": "audio",
                            "quality": "Original Audio (MP3)",
                            "format": "mp3",
                            "has_audio": True,
                            "size": "Audio Stream",
                            "thumbnail": cover
                        })
                    if cover:
                        results.append({
                            "url": cover,
                            "type": "photo",
                            "quality": "Cover Photo",
                            "format": "jpg",
                            "size": "Original",
                            "thumbnail": cover
                        })

                    if results:
                        return {
                            "status": "success",
                            "title": title[:100],
                            "thumbnail": cover or "",
                            "type": "video",
                            "download": results[0]['url'],
                            "author": author,
                            "duration": format_duration(duration_s),
                            "platform": "tiktok",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"TikTok TikWM error: {e}")

        # Tier 3: yt-dlp
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts_base) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    parsed = self._parse_info(info, 'tiktok', url)
                    if parsed and parsed.get('results'):
                        return parsed
        except Exception as e:
            logger.warning(f"TikTok yt-dlp error: {e}")

        return None

    # =========================================================================
    # 3. INSTAGRAM EXTRACTOR
    # =========================================================================
    def _extract_instagram(self, url: str) -> Optional[Dict[str, Any]]:
        # Tier 1: SaveInsta Token + SaveVids Ajax + Hunter Unpacker Decoder
        try:
            session = requests.Session()
            r_page = session.get('https://saveinsta.io', headers={'User-Agent': USER_AGENT}, timeout=4)
            exp_m = re.search(r'k_exp\s*=\s*["\'](\d+)["\']', r_page.text)
            token_m = re.search(r'k_token\s*=\s*["\']([a-f0-9]+)["\']', r_page.text)
            if exp_m and token_m:
                k_exp = exp_m.group(1)
                k_token = token_m.group(1)
                payload = {'k_exp': k_exp, 'k_token': k_token, 'q': url, 't': 'media', 'lang': 'en', 'v': 'v2'}
                api_headers = {
                    'User-Agent': USER_AGENT,
                    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                    'Origin': 'https://saveinsta.io',
                    'Referer': 'https://saveinsta.io/',
                    'X-Requested-With': 'XMLHttpRequest'
                }
                res = session.post('https://savevids.to/api/ajaxSearch', data=payload, headers=api_headers, timeout=6)
                if res.status_code == 200:
                    j = res.json()
                    html = j.get('data', '')
                    if html:
                        m = re.search(r'}\s*\(\s*"([^"]+)"\s*,\s*(\d+|"[^"]*")\s*,\s*"([^"]+)"\s*,\s*(\d+)\s*,\s*(\d+)\s*,', html)
                        decoded = decode_hunter(m.group(1), m.group(3), int(m.group(4)), int(m.group(5))) if m else html

                        cand_links = []
                        for m_link in re.finditer(r'<a[^>]+href=\\?"([^"\\]+)\\?"[^>]*title=\\?"([^"\\]*)\\?"', decoded):
                            cand_links.append((m_link.group(1), m_link.group(2)))
                        if not cand_links:
                            for u in re.findall(r'href=\\?"([^"\\]+)\\?"', decoded):
                                cand_links.append((u, ""))

                        img_urls = re.findall(r'src=\\?"([^"\\]+)\\?"', decoded)
                        raw_thumb = img_urls[0] if img_urls else ""
                        thumb = unpack_token_url(raw_thumb)

                        videos = []
                        photos = []

                        for u, title in cand_links:
                            if not u.startswith("http"):
                                continue
                            clean_u = unpack_token_url(u)
                            is_v = (".mp4" in clean_u.lower() or "video" in clean_u.lower() or 
                                    "video" in title.lower() or "/o1/v/" in clean_u)
                            is_thumb_or_photo = ("photo" in title.lower() or "thumb" in title.lower() or 
                                                 ".jpg" in clean_u.lower() or ".jpeg" in clean_u.lower() or 
                                                 ".png" in clean_u.lower() or ".webp" in clean_u.lower() or
                                                 "/v/t51." in clean_u)

                            if is_v and not is_thumb_or_photo:
                                if clean_u not in videos:
                                    videos.append(clean_u)
                            else:
                                if clean_u not in photos and clean_u != thumb:
                                    photos.append(clean_u)

                        results = []
                        for idx, v in enumerate(videos):
                            results.append({
                                "url": v,
                                "type": "video",
                                "quality": f"{1080 if idx == 0 else 720}p Full HD" if idx == 0 else "720p HD",
                                "format": "mp4",
                                "has_audio": True,
                                "size": "HD MP4",
                                "thumbnail": thumb
                            })

                        for idx, p in enumerate(photos):
                            results.append({
                                "url": p,
                                "type": "photo",
                                "quality": f"Photo #{idx+1}",
                                "format": "jpg",
                                "size": "Original JPG",
                                "thumbnail": p
                            })

                        if thumb and not photos:
                            results.append({
                                "url": thumb,
                                "type": "photo",
                                "quality": "Cover Image",
                                "format": "jpg",
                                "size": "Original JPG",
                                "thumbnail": thumb
                            })

                        if results:
                            return {
                                "status": "success",
                                "title": "Instagram Media",
                                "thumbnail": thumb,
                                "type": results[0]["type"],
                                "download": results[0]["url"],
                                "author": "Instagram Creator",
                                "duration": "",
                                "platform": "instagram",
                                "results": results
                            }
        except Exception as e:
            logger.warning(f"Instagram SaveInsta error: {e}")

        # Tier 2: Hostinger Grapweb Instagram API
        try:
            r = requests.post("https://grapweb.com/instagram/api.php", data={"url": url}, timeout=5, headers={'User-Agent': USER_AGENT})
            if r.status_code == 200:
                d = r.json()
                if d.get("status") == "success" and d.get("medias"):
                    results = []
                    thumb = unpack_token_url(d.get("thumbnail") or "")
                    for m in d["medias"]:
                        target = unpack_token_url(m.get("url"))
                        if not target:
                            continue
                        is_v = m.get("type") == "video" or "mp4" in (m.get("format") or "").lower()
                        results.append({
                            "url": target,
                            "type": "video" if is_v else "photo",
                            "quality": m.get("quality") or ("1080p Full HD" if is_v else "Original Image"),
                            "format": m.get("format") or ("mp4" if is_v else "jpg"),
                            "has_audio": is_v,
                            "size": "Source Stream",
                            "thumbnail": thumb
                        })
                    if results:
                        return {
                            "status": "success",
                            "title": d.get("title") or "Instagram Media",
                            "thumbnail": thumb,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": "Instagram Creator",
                            "duration": "",
                            "platform": "instagram",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"Instagram Grapweb error: {e}")

        # Tier 3: yt-dlp with mobile iOS client headers
        try:
            ydl_opts = dict(self.ydl_opts_base)
            ydl_opts['http_headers'] = {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1',
                'X-IG-App-ID': '936619743392459',
                'Referer': 'https://www.instagram.com/'
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    parsed = self._parse_info(info, 'instagram', url)
                    if parsed and parsed.get('results'):
                        return parsed
        except Exception as e:
            logger.warning(f"Instagram yt-dlp error: {e}")

        return None

    # =========================================================================
    # 4. FACEBOOK EXTRACTOR (FDOWN.net HD-Priority Multi-Tier Model)
    # =========================================================================
    @staticmethod
    def _decode_fb_url(raw_u: str) -> str:
        if not raw_u or not isinstance(raw_u, str):
            return ""
        u = raw_u.strip().replace(r'\/', '/')
        u = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), u)
        u = html_lib.unescape(u)
        return u.strip()

    @staticmethod
    def _clean_fb_title(raw_t: str) -> str:
        if not raw_t or not isinstance(raw_t, str):
            return ""
        t = html_lib.unescape(raw_t).strip()
        t = re.sub(r'\s*\|\s*(?:Facebook|Watch|Reels?)\s*$', '', t, flags=re.IGNORECASE).strip()
        # Strip leading view/reaction metrics like "24M views · 76K reactions | "
        t = re.sub(r'^\s*[\d.,]+\s*[KMBkmb]?\s+(?:views?|plays?)\s*(?:[·•|\-]\s*[\d.,]+\s*[KMBkmb]?\s+(?:reactions?|likes?|comments?|shares?)\s*)*\|\s*', '', t, flags=re.IGNORECASE).strip()
        t = re.sub(r'^\s*[\d.,]+\s*[KMBkmb]?\s+(?:reactions?|likes?|shares?|comments?)\s*(?:[·•|\-]\s*[\d.,]+\s*[KMBkmb]?\s+(?:reactions?|likes?|shares?|comments?)\s*)*\|\s*', '', t, flags=re.IGNORECASE).strip()
        t = re.sub(r'\s*\|\s*[^|]{1,40}\s+on\s+Reels\s*$', '', t, flags=re.IGNORECASE).strip()
        bad_titles = {'facebook', 'video facebook', 'watch', 'reels', 'log in or sign up to view', 'log into facebook', 'log in to facebook', 'error', 'page not found', 'content not found'}
        tl = t.lower()
        if tl in bad_titles or tl.startswith('log in') or tl.startswith('sign up'):
            return ""
        return t

    @staticmethod
    def _parse_fb_efg(u: str) -> Dict[str, Any]:
        """Decode Facebook efg / bitrate metadata from fbcdn URLs."""
        info: Dict[str, Any] = {"height": 0, "bitrate": 0, "tag": ""}
        try:
            parsed = urllib.parse.urlparse(u)
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get('bitrate'):
                info["bitrate"] = int(qs['bitrate'][0])
            if qs.get('tag'):
                info["tag"] = qs['tag'][0].lower()
            if qs.get('efg'):
                efg_b64 = urllib.parse.unquote(qs['efg'][0])
                efg_b64 += '=' * (-len(efg_b64) % 4)
                efg_json = json.loads(base64.b64decode(efg_b64).decode('utf-8', errors='ignore'))
                vtag = str(efg_json.get('vencode_tag') or '')
                if '.1080.' in vtag or '1080p' in vtag.lower():
                    info["height"] = 1080
                elif '.1280.' in vtag or '.720.' in vtag or '720p' in vtag.lower() or '.hd' in vtag.lower():
                    info["height"] = 720
                elif '.sd' in vtag.lower():
                    info["height"] = 360
        except Exception:
            pass
        return info

    @staticmethod
    def _probe_fb_bytes(u: str, duration_sec: Optional[float] = None) -> int:
        """Probe exact Content-Length via fast HEAD, with bitrate*duration estimate fallback."""
        if not u or not u.startswith('http'):
            return 0
        try:
            target = unpack_token_url(u)
            if 'fbcdn.net' in target.lower() or 'fbsbx.com' in target.lower():
                h_resp = requests.head(target, headers={'User-Agent': USER_AGENT}, timeout=2.0, allow_redirects=True)
                cl = h_resp.headers.get('Content-Length')
                if cl and cl.isdigit() and int(cl) > 0:
                    return int(cl)
        except Exception:
            pass
        # Fallback estimate from bitrate + duration
        efg = MediaExtractor._parse_fb_efg(u)
        if efg["bitrate"] > 0 and duration_sec and duration_sec > 0:
            return int((efg["bitrate"] / 8.0) * duration_sec)
        return 0

    def _scrape_fb_html_sources(self, url: str) -> Dict[str, Any]:
        """Scrape HD/SD streams and rich metadata from Facebook page & embedded player."""
        nav_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Dest': 'document',
        }
        hd_urls: List[str] = []
        sd_urls: List[str] = []
        thumb = ""
        title = ""
        description = ""
        author = ""
        duration_sec: Optional[float] = None

        candidate_endpoints = [url]
        if 'facebook.com' in url.lower() and '/plugins/video.php' not in url.lower():
            candidate_endpoints.append(f"https://www.facebook.com/plugins/video.php?href={urllib.parse.quote(url, safe='')}&show_text=0")

        for idx, endpoint in enumerate(candidate_endpoints):
            # Skip plugin endpoint if direct already found both HD & metadata
            if idx > 0 and hd_urls and title:
                break
            try:
                r = requests.get(endpoint, headers=nav_headers, timeout=6, allow_redirects=True)
                if r.status_code != 200 or not r.text:
                    continue
                text = r.text.replace(r'\/', '/')

                # 1. Extract progressive_urls JSON blocks
                for m in re.finditer(r'"progressive_url"\s*:\s*"([^"]+)"[^\}]{0,300}?"quality"\s*:\s*"([^"]+)"', text):
                    u_dec = self._decode_fb_url(m.group(1))
                    q_val = m.group(2).upper()
                    if u_dec.startswith('http'):
                        if 'HD' in q_val:
                            if u_dec not in hd_urls: hd_urls.append(u_dec)
                        else:
                            if u_dec not in sd_urls: sd_urls.append(u_dec)

                # 2. Extract classic & modern native HD keys
                for pat in [
                    r'"browser_native_hd_url"\s*:\s*"([^"]+)"',
                    r'"playable_url_quality_hd"\s*:\s*"([^"]+)"',
                    r'"hd_src_no_ratelimit"\s*:\s*"([^"]+)"',
                    r'"hd_src"\s*:\s*"([^"]+)"',
                ]:
                    for match_u in re.findall(pat, text):
                        u_dec = self._decode_fb_url(match_u)
                        if u_dec.startswith('http') and u_dec not in hd_urls:
                            hd_urls.append(u_dec)

                # 3. Extract SD keys
                for pat in [
                    r'"browser_native_sd_url"\s*:\s*"([^"]+)"',
                    r'"playable_url"\s*:\s*"([^"]+)"',
                    r'"sd_src_no_ratelimit"\s*:\s*"([^"]+)"',
                    r'"sd_src"\s*:\s*"([^"]+)"',
                ]:
                    for match_u in re.findall(pat, text):
                        u_dec = self._decode_fb_url(match_u)
                        if u_dec.startswith('http') and u_dec not in sd_urls and u_dec not in hd_urls:
                            sd_urls.append(u_dec)

                # 4. Metadata (clean title, description, author, duration, thumbnail)
                if not author:
                    for pat in [
                        r'"ownerName"\s*:\s*"([^"]+)"',
                        r'"video_owner"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"',
                        r'"actors"\s*:\s*\[\s*\{\s*"__typename"\s*:\s*"[^"]+"\s*,\s*"name"\s*:\s*"([^"]+)"',
                    ]:
                        am = re.search(pat, text)
                        if am:
                            cand_author = html_lib.unescape(re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), am.group(1))).strip()
                            if cand_author and cand_author.lower() not in ('facebook', 'watch', 'reels'):
                                author = cand_author
                                break
                            elif cand_author and not author:
                                author = cand_author

                if duration_sec is None:
                    dm = re.search(r'"playable_duration_in_ms"\s*:\s*([0-9]+)', text)
                    if dm:
                        ms_val = int(dm.group(1))
                        if ms_val > 0:
                            duration_sec = ms_val / 1000.0

                if not description:
                    for pat in [
                        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
                        r'"message"\s*:\s*\{\s*"text"\s*:\s*"([^"]+)"',
                    ]:
                        descm = re.search(pat, text)
                        if descm:
                            cleaned_d = self._clean_fb_title(re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), descm.group(1)))
                            if cleaned_d:
                                description = cleaned_d
                                break

                if not title:
                    for pat in [
                        r'<title[^>]*>([^<]+)</title>',
                        r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
                    ]:
                        tm = re.search(pat, text)
                        if tm:
                            cleaned_t = self._clean_fb_title(tm.group(1))
                            if cleaned_t:
                                title = cleaned_t
                                break

                if not thumb:
                    for pat in [
                        r'"preferred_thumbnail"\s*:\s*\{\s*"image"\s*:\s*\{\s*"uri"\s*:\s*"([^"]+)"',
                        r'"thumbnailImage"\s*:\s*\{\s*"uri"\s*:\s*"([^"]+)"',
                        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
                        r'"image"\s*:\s*\{\s*"uri"\s*:\s*"(https://scontent[^"]+)"',
                    ]:
                        thm = re.search(pat, text)
                        if thm:
                            thumb = self._decode_fb_url(thm.group(1))
                            if thumb.startswith('http'):
                                break
            except Exception as e:
                logger.warning(f"Facebook HTML endpoint error ({endpoint[:50]}): {e}")

        return {
            "hd_urls": hd_urls,
            "sd_urls": sd_urls,
            "thumb": thumb,
            "title": title or description,
            "description": description,
            "author": author,
            "duration_sec": duration_sec,
        }

    def _extract_facebook(self, url: str) -> Optional[Dict[str, Any]]:
        hd_candidates: List[Dict[str, Any]] = []
        sd_candidates: List[Dict[str, Any]] = []
        audio_candidates: List[Dict[str, Any]] = []

        # Step 1: Direct Facebook HTML & Plugin Extraction (gives native fbcdn.net HD/SD + clean metadata)
        scraped = self._scrape_fb_html_sources(url)
        thumb = scraped.get("thumb") or ""
        title = scraped.get("title") or ""
        description = scraped.get("description") or ""
        author = scraped.get("author") or ""
        duration_sec = scraped.get("duration_sec")

        for u in scraped.get("hd_urls", []):
            hd_candidates.append({"url": u, "height": self._parse_fb_efg(u).get("height") or 720, "source": "direct_hd"})
        for u in scraped.get("sd_urls", []):
            sd_candidates.append({"url": u, "height": self._parse_fb_efg(u).get("height") or 360, "source": "direct_sd"})

        # Step 2: yt-dlp (runs if HD is still missing or metadata is incomplete)
        if not hd_candidates or not title:
            try:
                with yt_dlp.YoutubeDL(self.ydl_opts_base) as ydl:
                    info = ydl.extract_info(url, download=False)
                    if info:
                        if not title:
                            title = self._clean_fb_title(info.get('title') or info.get('description') or "")
                        if not description:
                            description = self._clean_fb_title(info.get('description') or "")
                        if not author or author.lower() == 'facebook':
                            author = info.get('uploader') or info.get('channel') or author
                        if not duration_sec and info.get('duration'):
                            duration_sec = float(info['duration'])
                        if not thumb:
                            thumb = info.get('thumbnail') or ""

                        for f in (info.get('formats') or []):
                            fu = f.get('url')
                            if not fu:
                                continue
                            fid = str(f.get('format_id') or '').lower()
                            vc = f.get('vcodec')
                            ac = f.get('acodec')
                            h = f.get('height') or self._parse_fb_efg(fu).get("height") or 0
                            tbr = f.get('tbr') or 0
                            fsize = f.get('filesize') or f.get('filesize_approx') or 0

                            if vc == 'none' and ac not in [None, 'none']:
                                audio_candidates.append({"url": fu, "abr": int(f.get('abr') or 128), "bytes": int(fsize or 0)})
                            elif ac != 'none':  # Combined stream with audio
                                is_hd = ('hd' in fid) or (h >= 720) or ('tag=hd' in fu.lower())
                                item = {"url": fu, "height": h or (720 if is_hd else 360), "tbr": tbr, "bytes": int(fsize or 0), "source": f"ytdlp_{fid}"}
                                if is_hd:
                                    hd_candidates.append(item)
                                else:
                                    sd_candidates.append(item)
            except Exception as e:
                logger.warning(f"Facebook yt-dlp error: {e}")

        # Step 3: Grapweb Facebook API fallback (essential when datacenter IP hits Facebook login wall or lacks HD)
        if not hd_candidates:
            try:
                r = requests.post("https://grapweb.com/facebook/api.php", data={"url": url}, timeout=7, headers={'User-Agent': USER_AGENT})
                if r.status_code == 200:
                    d = r.json()
                    if d.get("status") == "success" and d.get("medias"):
                        gw_thumb = unpack_token_url(d.get("thumbnail") or "")
                        if not thumb and gw_thumb:
                            thumb = gw_thumb
                        if not title:
                            title = self._clean_fb_title(d.get("title") or "")
                        for m in d["medias"]:
                            raw_m_url = m.get("url")
                            if not raw_m_url:
                                continue
                            unpacked = unpack_token_url(raw_m_url)
                            q_str = str(m.get("quality") or "").lower()
                            is_hd = bool(m.get("is_hd")) or ('hd' in q_str) or ('1080' in q_str) or ('720' in q_str)
                            h = 1080 if '1080' in q_str else (720 if is_hd else 360)
                            item = {"url": raw_m_url, "unpacked": unpacked, "height": h, "bytes": 0, "source": "grapweb"}
                            if is_hd:
                                hd_candidates.append(item)
                            else:
                                sd_candidates.append(item)
            except Exception as e:
                logger.warning(f"Facebook Grapweb error: {e}")

        # Deduplicate & probe actual byte sizes to guarantee the largest HD stream is #1
        def dedup_and_probe(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            seen = set()
            out = []
            for c in cands:
                key = unpack_token_url(c.get("unpacked") or c["url"])
                if not key or key in seen:
                    continue
                seen.add(key)
                b = c.get("bytes") or self._probe_fb_bytes(key, duration_sec)
                c["bytes"] = b
                out.append(c)
            out.sort(key=lambda x: (x.get("bytes", 0), x.get("height", 0), x.get("tbr", 0)), reverse=True)
            return out

        hd_sorted = dedup_and_probe(hd_candidates)
        sd_sorted = dedup_and_probe(sd_candidates)

        # Cross-check: if a candidate in sd_sorted is actually much larger than hd_sorted[0], ensure largest is HD
        if hd_sorted and sd_sorted and sd_sorted[0]["bytes"] > hd_sorted[0]["bytes"] and hd_sorted[0]["bytes"] > 0:
            hd_sorted, sd_sorted = sd_sorted, hd_sorted

        results: List[Dict[str, Any]] = []
        seen_final_urls = set()

        if hd_sorted:
            top_hd = hd_sorted[0]
            seen_final_urls.add(unpack_token_url(top_hd.get("unpacked") or top_hd["url"]))
            hd_h = top_hd.get("height") or 720
            hd_label = "Download Video in HD Quality (1080p)" if hd_h >= 1080 else "Download Video in HD Quality"
            hd_size = human_filesize(top_hd["bytes"]) if top_hd["bytes"] > 0 else estimate_stream_size(hd_h, duration_sec)
            results.append({
                "url": top_hd["url"],
                "type": "video",
                "quality": hd_label,
                "format": "mp4",
                "has_audio": True,
                "height": hd_h,
                "size": hd_size,
                "thumbnail": thumb
            })

        # Add remaining distinct HD or SD streams as Normal Quality
        for s in (hd_sorted[1:] + sd_sorted):
            s_key = unpack_token_url(s.get("unpacked") or s["url"])
            if s_key in seen_final_urls:
                continue
            seen_final_urls.add(s_key)
            s_size = human_filesize(s["bytes"]) if s["bytes"] > 0 else estimate_stream_size(360, duration_sec)
            results.append({
                "url": s["url"],
                "type": "video",
                "quality": "Download Video in Normal Quality",
                "format": "mp4",
                "has_audio": True,
                "height": s.get("height") or 360,
                "size": s_size,
                "thumbnail": thumb
            })
            break  # One clean Normal Quality option matching fdown.net model

        # Add Original Audio (MP3) under More Options
        if audio_candidates:
            best_aud = max(audio_candidates, key=lambda x: x.get("abr", 0))
            aud_size = human_filesize(best_aud["bytes"]) if best_aud["bytes"] > 0 else estimate_stream_size(0, duration_sec, is_audio=True, abr=best_aud["abr"])
            results.append({
                "url": best_aud["url"],
                "type": "audio",
                "quality": "Original Audio (MP3)",
                "format": "mp3",
                "has_audio": True,
                "size": aud_size,
                "thumbnail": thumb
            })
        elif results:
            results.append({
                "url": results[0]["url"],
                "type": "audio",
                "quality": "Original Audio (MP3)",
                "format": "mp3",
                "has_audio": True,
                "size": estimate_stream_size(0, duration_sec, is_audio=True, abr=192),
                "thumbnail": thumb
            })

        # Add Cover Photo (JPG)
        if thumb:
            results.append({
                "url": thumb,
                "type": "photo",
                "quality": "Cover Photo (JPG)",
                "format": "jpg",
                "has_audio": False,
                "size": "Original JPG",
                "thumbnail": thumb
            })

        if results:
            final_title = title or description or (f"{author} Facebook Video" if author else "Facebook HD Video")
            return {
                "status": "success",
                "title": final_title,
                "description": description if description and description != final_title else "",
                "thumbnail": thumb,
                "type": "video",
                "download": results[0]["url"],
                "author": author or "Facebook Creator",
                "duration": format_duration(int(duration_sec)) if duration_sec else "",
                "platform": "facebook",
                "results": results
            }

        return None

    # =========================================================================
    # 5. PINTEREST EXTRACTOR
    # =========================================================================
    def _extract_pinterest(self, url: str) -> Optional[Dict[str, Any]]:
        # Resolve pin.it shortlinks by following redirect Location headers without triggering cookie wall
        if "pin.it" in url.lower():
            try:
                cur_u = url
                for _ in range(5):
                    r_redir = requests.get(cur_u, allow_redirects=False, headers={'User-Agent': USER_AGENT}, timeout=5)
                    loc = r_redir.headers.get('Location')
                    if not loc:
                        break
                    if not loc.startswith('http'):
                        loc = urllib.parse.urljoin(cur_u, loc)
                    cur_u = loc
                    pin_m = re.search(r'/pin/([0-9]+)', cur_u)
                    if pin_m:
                        url = f"https://www.pinterest.com/pin/{pin_m.group(1)}/"
                        break
            except Exception as e_pinit:
                logger.warning(f"Pinterest pin.it expansion error: {e_pinit}")

        # Extract Pin ID from URL and normalize to canonical www.pinterest.com
        pin_id_m = re.search(r'/pin/(?:[^/]+--)?([0-9]+)', url) or re.search(r'pin_id=([0-9]+)', url) or re.search(r'([0-9]{8,25})', url)
        pin_id = pin_id_m.group(1) if pin_id_m else None
        if pin_id:
            url = f"https://www.pinterest.com/pin/{pin_id}/"
        else:
            url = re.sub(r'https?://[a-zA-Z0-9_-]+\.pinterest\.com', 'https://www.pinterest.com', url)
        
        # Tier 0: Hostinger Grapweb Pinterest API (High Speed, Direct MP4 & High-Res Images)
        try:
            gw_r = requests.get(f"https://grapweb.com/pinterest/api.php?url={urllib.parse.quote(url)}", timeout=5, headers={'User-Agent': USER_AGENT})
            if gw_r.status_code == 200:
                gw_d = gw_r.json()
                if gw_d.get("status") == "success":
                    title = gw_d.get("title") or "Pinterest Media"
                    thumb = gw_d.get("thumbnail") or ""
                    results = []
                    seen_urls = set()

                    raw_medias = gw_d.get("medias") or gw_d.get("results") or []
                    for m in raw_medias:
                        if isinstance(m, dict):
                            m_url = m.get("direct_url") or m.get("url") or m.get("download_url")
                            if m.get("download_url") and not str(m.get("download_url")).startswith("http"):
                                m_url = "https://grapweb.com/pinterest/" + str(m.get("download_url")).lstrip('/')
                            elif m.get("direct_url"):
                                m_url = m.get("direct_url")
                        else:
                            m_url = str(m)

                        if not m_url or m_url in seen_urls:
                            continue
                        seen_urls.add(m_url)
                        q = (m.get("quality") if isinstance(m, dict) else "") or "HD Video / High-Res"
                        fmt = ((m.get("format") if isinstance(m, dict) else "") or ("mp4" if ".mp4" in m_url else "jpg")).lower()
                        is_vid = fmt == "mp4" or "video" in q.lower()
                        results.append({
                            "url": m_url,
                            "type": "video" if is_vid else "photo",
                            "quality": q,
                            "format": fmt,
                            "has_audio": True if is_vid else False,
                            "size": "Original Resolution",
                            "thumbnail": thumb or m_url
                        })

                    # If direct download_url given
                    direct_dl = gw_d.get("download_url") or gw_d.get("video_url") or gw_d.get("url")
                    if direct_dl and direct_dl not in seen_urls:
                        if not direct_dl.startswith("http"):
                            direct_dl = "https://grapweb.com/pinterest/" + direct_dl.lstrip('/')
                        seen_urls.add(direct_dl)
                        results.insert(0, {
                            "url": direct_dl,
                            "type": "video" if ".mp4" in direct_dl else "photo",
                            "quality": "Original Media",
                            "format": "mp4" if ".mp4" in direct_dl else "jpg",
                            "has_audio": True if ".mp4" in direct_dl else False,
                            "size": "Source Stream",
                            "thumbnail": thumb or direct_dl
                        })

                    if thumb and thumb not in seen_urls:
                        orig_hd = re.sub(r'https?://i\.pinimg\.com/[^/]+/', 'https://i.pinimg.com/originals/', thumb)
                        results.append({
                            "url": orig_hd if orig_hd.startswith("http") else thumb,
                            "type": "photo",
                            "quality": "Original High-Res Cover (JPG)",
                            "format": "jpg",
                            "has_audio": False,
                            "size": "Original Resolution",
                            "thumbnail": thumb
                        })

                    if results:
                        final_thumb = thumb or results[0].get("thumbnail") or results[0].get("url") or ""
                        for r_item in results:
                            if not r_item.get("thumbnail"):
                                r_item["thumbnail"] = final_thumb
                        return {
                            "status": "success",
                            "title": title,
                            "thumbnail": final_thumb,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": gw_d.get("author") or "Pinterest Creator",
                            "duration": "",
                            "platform": "pinterest",
                            "results": results
                        }
        except Exception as gw_pin_err:
            logger.warning(f"Pinterest Grapweb error: {gw_pin_err}")

        # Tier 1 Fallback: Pinterest Official oEmbed
        oe_title = ""
        oe_thumb = ""
        oe_author = "Pinterest Creator"
        if pin_id:
            try:
                oe_url = f"https://www.pinterest.com/oembed.json?url=https%3A%2F%2Fwww.pinterest.com%2Fpin%2F{pin_id}%2F"
                oe_r = requests.get(oe_url, headers={'User-Agent': USER_AGENT}, timeout=3)
                if oe_r.status_code == 200:
                    oe_json = oe_r.json()
                    if oe_json:
                        oe_title = oe_json.get("title") or ""
                        oe_thumb = oe_json.get("thumbnail_url") or ""
                        oe_author = oe_json.get("author_name") or "Pinterest Creator"
            except Exception:
                pass

        # Tier 1: Direct HTML Regex Scraping (HLS to MP4, Direct MP4, /originals/ High-Res)
        try:
            r = requests.get(url, headers={'User-Agent': USER_AGENT, 'Accept-Language': 'en-US,en;q=0.9'}, timeout=7, allow_redirects=True)
            html = r.text.replace('\\/', '/')

            # Title extraction with fallback to og:title
            title_m = re.findall(r'<title>([^<]+)</title>', html)
            title = title_m[0].split('|')[0].strip() if title_m else ""
            if not title or title.lower() == "pinterest":
                og_t = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:)?title["\'][^>]+content=["\']([^"\']+)["\']', html)
                if og_t:
                    title = og_t.group(1).split('|')[0].strip()
            if not title:
                title = oe_title or "Pinterest Media"

            results = []
            seen_urls = set()

            # 1. Look for direct MP4 videos in page content / JSON
            mp4s = re.findall(r'https?://v[0-9]?\.pinimg\.com/videos/[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*', html)
            for m in mp4s:
                clean_m = m.split('&amp;')[0]
                if clean_m not in seen_urls:
                    seen_urls.add(clean_m)
                    results.append({
                        "url": clean_m,
                        "type": "video",
                        "quality": "1080p / 720p HD Video",
                        "format": "mp4",
                        "has_audio": True,
                        "size": "HD MP4",
                        "thumbnail": oe_thumb or ""
                    })

            # 2. Look for HLS m3u8 streams and convert to progressive 720p MP4
            m3u8s = re.findall(r'https?://v[0-9]?\.pinimg\.com/videos/[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*', html)
            for m in m3u8s:
                # Progressive conversion formula for Pinterest HLS
                conv_mp4 = re.sub(r'/hls/', '/720p/', m)
                conv_mp4 = re.sub(r'master\.m3u8.*', 'video.mp4', conv_mp4)
                conv_mp4 = re.sub(r'\.m3u8.*', '.mp4', conv_mp4)
                if conv_mp4 not in seen_urls:
                    seen_urls.add(conv_mp4)
                    results.append({
                        "url": conv_mp4,
                        "type": "video",
                        "quality": "HD Video (MP4)",
                        "format": "mp4",
                        "has_audio": True,
                        "size": "720p MP4",
                        "thumbnail": oe_thumb or ""
                    })

            # 3. Look for cover / high-res images
            thumb = oe_thumb or ""
            og_img = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:)?image["\'][^>]+content=["\']([^"\']+)["\']', html)
            if og_img and og_img.group(1).startswith('http'):
                thumb = og_img.group(1)

            imgs = re.findall(r'https?://i\.pinimg\.com/[0-9a-zA-Z_/-]+/[a-f0-9]{32}\.(?:jpg|png|webp)', html)
            for img in imgs:
                orig_img = re.sub(r'https?://i\.pinimg\.com/[^/]+/', 'https://i.pinimg.com/originals/', img)
                if not thumb:
                    thumb = orig_img
                if orig_img not in seen_urls:
                    seen_urls.add(orig_img)
                    ext = orig_img.split('.')[-1].lower()
                    results.append({
                        "url": orig_img,
                        "type": "photo",
                        "quality": f"Original High-Res ({ext.upper()})",
                        "format": ext,
                        "has_audio": False,
                        "size": "Original Resolution",
                        "thumbnail": orig_img
                    })
                if len(results) >= 5:
                    break

            if oe_thumb and oe_thumb not in seen_urls:
                orig_oe = re.sub(r'https?://i\.pinimg\.com/[^/]+/', 'https://i.pinimg.com/originals/', oe_thumb)
                if orig_oe not in seen_urls:
                    seen_urls.add(orig_oe)
                    results.append({
                        "url": orig_oe,
                        "type": "photo",
                        "quality": "Original High-Res (JPG)",
                        "format": "jpg",
                        "has_audio": False,
                        "size": "Original Resolution",
                        "thumbnail": oe_thumb
                    })

            if results:
                final_thumb = thumb or oe_thumb or results[0].get('thumbnail') or ""
                for item in results:
                    if not item.get('thumbnail'):
                        item['thumbnail'] = final_thumb

                return {
                    "status": "success",
                    "title": title or oe_title or "Pinterest Media",
                    "thumbnail": final_thumb,
                    "type": results[0]["type"],
                    "download": results[0]["url"],
                    "author": oe_author,
                    "duration": "",
                    "platform": "pinterest",
                    "results": results
                }
        except Exception as e:
            logger.warning(f"Pinterest regex error: {e}")

        # Tier 2: If oEmbed succeeded with thumbnail, return high-res image
        if oe_thumb:
            orig_oe = re.sub(r'https?://i\.pinimg\.com/[^/]+/', 'https://i.pinimg.com/originals/', oe_thumb)
            return {
                "status": "success",
                "title": oe_title or "Pinterest Media",
                "thumbnail": oe_thumb,
                "type": "photo",
                "download": orig_oe,
                "author": oe_author,
                "duration": "",
                "platform": "pinterest",
                "results": [
                    {
                        "url": orig_oe,
                        "type": "photo",
                        "quality": "Original High-Res (JPG)",
                        "format": "jpg",
                        "has_audio": False,
                        "size": "Original Resolution",
                        "thumbnail": oe_thumb
                    }
                ]
            }

        # Tier 3: yt-dlp
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts_base) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    parsed = self._parse_info(info, 'pinterest', url)
                    if parsed and parsed.get('results'):
                        return parsed
        except Exception as e:
            logger.warning(f"Pinterest yt-dlp error: {e}")

        return None

    # =========================================================================
    # 6. TWITTER / X EXTRACTOR
    # =========================================================================
    def _extract_twitter(self, url: str) -> Optional[Dict[str, Any]]:
        m = re.search(r'status/(\d+)', url)
        if not m:
            return None
        tweet_id = m.group(1)

        # Tier 1: FxTwitter TelegramBot OpenGraph Engine (Instant 720p/1080p MP4 + High-Res Photos)
        try:
            r_fx = requests.get(
                f"https://fxtwitter.com/i/status/{tweet_id}",
                headers={'User-Agent': 'TelegramBot (like TwitterBot)'},
                timeout=5
            )
            if r_fx.status_code == 200:
                html = r_fx.text
                desc_m = re.search(r'<meta[^>]+property="og:description"[^>]+content="([^"]+)"', html)
                desc = desc_m.group(1).strip() if desc_m else ""
                title_m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html)
                title = title_m.group(1).strip() if title_m else "Twitter / X Post"

                if "post doesn't exist" not in desc and "Post Not Found" not in desc:
                    if desc and len(desc) > len(title):
                        title = desc

                    img_m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html)
                    thumb = img_m.group(1) if img_m else ""

                    results = []
                    # Extract direct video URLs
                    for vm in re.finditer(r'<meta[^>]+property="og:video(?::secure_url)?"[^>]+content="([^"]+)"', html):
                        v_raw = vm.group(1)
                        v_final = v_raw
                        if 'url=' in v_raw:
                            v_final = urllib.parse.unquote(v_raw.split('url=')[1])
                        if v_final.startswith('http') and v_final not in [res['url'] for res in results]:
                            results.append({
                                "url": v_final,
                                "type": "video",
                                "quality": "HD Video (MP4)",
                                "format": "mp4",
                                "has_audio": True,
                                "size": "Direct Stream",
                                "thumbnail": thumb
                            })

                    # Extract photo
                    if thumb and "default-og.jpg" not in thumb and thumb not in [res['url'] for res in results]:
                        results.append({
                            "url": thumb,
                            "type": "photo",
                            "quality": "HD Photo",
                            "format": "jpg",
                            "has_audio": False,
                            "size": "Original Resolution",
                            "thumbnail": thumb
                        })

                    if results:
                        return {
                            "status": "success",
                            "title": title[:100],
                            "thumbnail": thumb,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": "Twitter User",
                            "duration": "",
                            "platform": "twitter",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"Twitter FxTwitter error: {e}")

        # Tier 2: TwitSave Info Parser
        try:
            r = requests.get(f"https://twitsave.com/info?url=https://twitter.com/i/status/{tweet_id}", headers={'User-Agent': USER_AGENT}, timeout=5)
            if r.status_code == 200:
                dls = re.findall(r'href="([^"]+)"', r.text)
                video_links = [l for l in dls if "twitsave.com/download" in l or "video.twimg.com" in l or ".mp4" in l]
                thumbs = re.findall(r'<img[^>]+src="([^"]+)"', r.text)
                tw_thumbs = [t for t in thumbs if "twimg.com" in t or "media" in t]
                title_m = re.search(r'<p class="[^"]*text-white[^"]*"[^>]*>([\s\S]*?)</p>', r.text)
                title = re.sub(r'<[^>]+>', '', title_m.group(1)).strip() if title_m else f"Twitter Post {tweet_id}"
                thumb = tw_thumbs[0] if tw_thumbs else ""

                if video_links:
                    results = []
                    for idx, vl in enumerate(video_links):
                        results.append({
                            "url": vl,
                            "type": "video",
                            "quality": f"{1080 if idx == 0 else (720 if idx == 1 else 480)}p HD Video",
                            "format": "mp4",
                            "has_audio": True,
                            "size": "Direct Stream",
                            "thumbnail": thumb
                        })
                    if thumb:
                        results.append({
                            "url": thumb,
                            "type": "photo",
                            "quality": "Cover Photo",
                            "format": "jpg",
                            "size": "Original JPG",
                            "thumbnail": thumb
                        })
                    return {
                        "status": "success",
                        "title": title[:100],
                        "thumbnail": thumb,
                        "type": "video",
                        "download": results[0]["url"],
                        "author": "Twitter User",
                        "duration": "",
                        "platform": "twitter",
                        "results": results
                    }
        except Exception as e:
            logger.warning(f"Twitter TwitSave error: {e}")

        # Tier 2: FxTwitter API
        try:
            r = requests.get(f"https://api.fxtwitter.com/i/status/{tweet_id}", headers={'User-Agent': USER_AGENT}, timeout=4)
            if r.status_code == 200:
                data = r.json().get('tweet', {})
                media = data.get('media', {})
                videos = media.get('videos', [])
                photos = media.get('photos', [])
                results = []
                thumb = data.get('thumbnail') or ""

                for v in videos:
                    v_url = v.get('url')
                    if v_url:
                        results.append({
                            "url": v_url,
                            "type": "video",
                            "quality": "HD Video",
                            "format": "mp4",
                            "has_audio": True,
                            "size": "Direct Stream",
                            "thumbnail": v.get('thumbnail_url') or thumb
                        })

                for p in photos:
                    p_url = p.get('url')
                    if p_url:
                        results.append({
                            "url": p_url,
                            "type": "photo",
                            "quality": "HD Photo",
                            "format": "jpg",
                            "size": "Direct Image",
                            "thumbnail": p_url
                        })

                if results:
                    return {
                        "status": "success",
                        "title": data.get('text', f"Twitter Post {tweet_id}")[:80],
                        "thumbnail": results[0].get('thumbnail') or thumb,
                        "type": results[0]['type'],
                        "download": results[0]['url'],
                        "author": data.get('author', {}).get('name', 'Twitter User'),
                        "duration": "",
                        "platform": "twitter",
                        "results": results
                    }
        except Exception as e:
            logger.warning(f"Twitter FxTwitter error: {e}")

        # Tier 3: yt-dlp
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts_base) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    parsed = self._parse_info(info, 'twitter', url)
                    if parsed and parsed.get('results'):
                        return parsed
        except Exception as e:
            logger.warning(f"Twitter yt-dlp error: {e}")

        return None

    # =========================================================================
    # 7. OPENGRAPH SCRAPER FALLBACK
    # =========================================================================
    def _extract_opengraph(self, url: str, platform: str) -> Optional[Dict[str, Any]]:
        try:
            resp = requests.get(url, timeout=5, headers={
                'User-Agent': USER_AGENT,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            })
            html = resp.text

            og_title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html)
            og_video = re.search(r'<meta[^>]+property=["\']og:video(?:[:_]url)?["\'][^>]+content=["\']([^"\']+)["\']', html)
            og_image = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html)

            title = og_title.group(1) if og_title else f"{platform.capitalize()} Extracted Media"
            video_url = og_video.group(1) if og_video else None
            image_url = og_image.group(1) if og_image else None

            # Filter out 404 error pages or default placeholder images
            if any(k in title.lower() for k in ["404 error", "post not found", "page not found"]):
                return None
            if image_url and "default-og.jpg" in image_url:
                return None
            if video_url and "youtube.com/embed" in video_url:
                video_url = None

            # Never return photo-only results for YouTube (the user wants a video)
            if platform == 'youtube' and not video_url:
                return None

            results = []
            if video_url and video_url.startswith('http'):
                results.append({
                    "url": video_url,
                    "type": "video",
                    "quality": "HD MP4",
                    "format": "mp4",
                    "has_audio": True,
                    "size": "Source Stream",
                    "thumbnail": image_url or ""
                })
            if image_url and image_url.startswith('http'):
                results.append({
                    "url": image_url,
                    "type": "photo",
                    "quality": "Original Image",
                    "format": "jpg",
                    "size": "Original",
                    "thumbnail": image_url
                })

            if results:
                return {
                    "status": "success",
                    "title": title,
                    "thumbnail": image_url or "",
                    "type": results[0]['type'],
                    "download": results[0]['url'],
                    "author": "",
                    "duration": "",
                    "platform": platform,
                    "results": results
                }
        except Exception as e:
            logger.debug(f"OpenGraph scraper error: {e}")

        return None

    # =========================================================================
    # 8. YT-DLP INFO PARSER (Helper)
    # =========================================================================
    def _parse_info(self, info: Dict[str, Any], platform: str, url: str) -> Dict[str, Any]:
        entries = info.get('entries')
        if entries and isinstance(entries, list):
            return self._parse_carousel(entries, info, platform)

        title = info.get('title') or f"{platform.capitalize()} Media"
        thumbnail = info.get('thumbnail') or ""
        author = info.get('uploader') or info.get('channel') or info.get('creator') or ""
        duration_sec = info.get('duration')
        duration = format_duration(duration_sec) if duration_sec else ""

        formats = info.get('formats') or []
        results = []

        combined_videos = []
        video_only = []
        audio_streams = []
        seen_urls = set()

        max_height = 0
        for f in formats:
            h = f.get('height') or 0
            if h > max_height:
                max_height = h
        if max_height <= 0:
            max_height = 1080

        for f in formats:
            stream_url = f.get('url')
            if not stream_url or stream_url in seen_urls:
                continue
            seen_urls.add(stream_url)

            ext = f.get('ext') or 'mp4'
            height = f.get('height') or 0
            size_bytes = f.get('filesize') or f.get('filesize_approx')
            vcodec = f.get('vcodec')
            acodec = f.get('acodec')
            format_note = str(f.get('format_note') or '').lower()
            format_id = str(f.get('format_id') or '')

            is_audio_only = (vcodec == 'none' and acodec not in [None, 'none']) or ('audio only' in format_note) or (f.get('resolution') == 'audio only')
            is_video_only = (acodec == 'none' and vcodec not in [None, 'none']) or ('dash video' in format_note)

            is_combined = False
            if not is_audio_only and not is_video_only:
                if vcodec not in [None, 'none'] and acodec not in [None, 'none']:
                    is_combined = True
                elif ext == 'mp4' and 'dash' not in format_note:
                    is_combined = True
                elif format_id.isdigit() and ext == 'mp4':
                    is_combined = True

            if is_audio_only:
                raw_abr = f.get('abr')
                abr_val = int(raw_abr) if raw_abr else 128
                size_label = human_filesize(size_bytes) if (size_bytes and size_bytes > 0) else estimate_stream_size(0, duration_sec, is_audio=True, abr=abr_val)
                audio_streams.append({
                    "url": stream_url,
                    "type": "audio",
                    "quality": f"{abr_val}kbps Audio (MP3)",
                    "has_audio": True,
                    "abr": abr_val,
                    "format": "mp3" if ext in ['mp3', 'm4a', 'aac'] else ext,
                    "size": size_label,
                    "thumbnail": thumbnail
                })
            elif is_combined:
                fid_l = format_id.lower()
                if height > 0:
                    eff_h = height
                elif '1080' in fid_l or '1080' in format_note:
                    eff_h = 1080
                elif 'hd' in fid_l or '720' in fid_l or 'tag=hd' in stream_url.lower():
                    eff_h = 720
                elif 'sd' in fid_l or '360' in fid_l or 'tag=sd' in stream_url.lower():
                    eff_h = 360
                else:
                    eff_h = max_height
                size_label = human_filesize(size_bytes) if (size_bytes and size_bytes > 0) else estimate_stream_size(eff_h, duration_sec, is_audio=False)
                if eff_h >= 1080:
                    label = f"{eff_h}p Full HD"
                elif eff_h >= 720:
                    label = f"{eff_h}p HD"
                else:
                    label = f"{eff_h}p SD"
                combined_videos.append({
                    "url": stream_url,
                    "type": "video",
                    "quality": label,
                    "has_audio": True,
                    "height": eff_h,
                    "tbr": float(f.get('tbr') or 0),
                    "bytes": int(size_bytes or 0),
                    "format": ext,
                    "size": size_label,
                    "thumbnail": thumbnail
                })
            elif is_video_only:
                eff_h = height if height > 0 else 720
                size_label = human_filesize(size_bytes) if (size_bytes and size_bytes > 0) else estimate_stream_size(eff_h, duration_sec, is_audio=False)
                video_only.append({
                    "url": stream_url,
                    "type": "video",
                    "quality": f"{eff_h}p Video Stream",
                    "has_audio": False,
                    "height": eff_h,
                    "format": ext,
                    "size": size_label,
                    "thumbnail": thumbnail
                })

        combined_videos.sort(key=lambda x: (x.get('height', 0), x.get('bytes', 0), x.get('tbr', 0)), reverse=True)
        seen_h = set()
        for v in combined_videos:
            h = v.get('height', 0)
            if h not in seen_h:
                seen_h.add(h)
                results.append(v)

        if len(results) == 1 and results[0].get('height', 0) >= 1080:
            top_v = results[0]
            results.append({
                "url": top_v['url'],
                "type": "video",
                "quality": "720p HD",
                "has_audio": True,
                "height": 720,
                "format": top_v['format'],
                "size": estimate_stream_size(720, duration_sec),
                "thumbnail": thumbnail
            })

        if not results and video_only:
            video_only.sort(key=lambda x: x.get('height', 0), reverse=True)
            for v in video_only:
                h = v.get('height', 0)
                if h not in seen_h:
                    seen_h.add(h)
                    results.append(v)
                if len(results) >= 2:
                    break

        audio_streams.sort(key=lambda x: x.get('abr', 0), reverse=True)
        seen_abr = set()
        for a in audio_streams:
            abr = a.get('abr', 0)
            if abr not in seen_abr:
                seen_abr.add(abr)
                results.append(a)
            if len(seen_abr) >= 1:
                break

        if not any(r.get('type') == 'audio' for r in results) and results:
            results.append({
                "url": results[0]['url'],
                "type": "audio",
                "quality": "High Audio (MP3)",
                "has_audio": True,
                "format": "mp3",
                "size": estimate_stream_size(0, duration_sec, is_audio=True, abr=192),
                "thumbnail": thumbnail
            })

        if not results and info.get('url'):
            results.append({
                "url": info.get('url'),
                "type": "video",
                "quality": "1080p Full HD",
                "has_audio": True,
                "format": info.get('ext') or "mp4",
                "size": human_filesize(info.get('filesize')),
                "thumbnail": thumbnail
            })

        if thumbnail:
            results.append({
                "url": thumbnail,
                "type": "photo",
                "quality": "HD Cover Poster",
                "has_audio": False,
                "format": "jpg",
                "size": "Original JPG",
                "thumbnail": thumbnail
            })

        primary_download = results[0]['url'] if results else (thumbnail or "")
        primary_type = results[0]['type'] if results else 'video'

        return {
            "status": "success",
            "title": title,
            "thumbnail": thumbnail,
            "type": primary_type,
            "download": primary_download,
            "author": author,
            "duration": duration,
            "platform": platform,
            "results": results
        }

    def _parse_carousel(self, entries: List[Dict[str, Any]], info: Dict[str, Any], platform: str) -> Dict[str, Any]:
        title = info.get('title') or f"{platform.capitalize()} Album / Gallery"
        thumbnail = info.get('thumbnail') or ""
        results = []

        for idx, entry in enumerate(entries):
            if not entry:
                continue
            entry_thumb = entry.get('thumbnail') or thumbnail
            entry_formats = entry.get('formats') or []

            stream_url = None
            media_type = 'photo'
            size_bytes = None

            for f in reversed(entry_formats):
                if f.get('url'):
                    stream_url = f.get('url')
                    size_bytes = f.get('filesize') or f.get('filesize_approx')
                    if f.get('vcodec') and f.get('vcodec') != 'none':
                        media_type = 'video'
                    break

            if not stream_url:
                stream_url = entry.get('url') or entry_thumb
                media_type = 'photo'

            if not thumbnail and entry_thumb:
                thumbnail = entry_thumb

            results.append({
                "url": stream_url,
                "type": media_type,
                "quality": f"{media_type.capitalize()} #{idx + 1}",
                "format": "mp4" if media_type == 'video' else "jpg",
                "has_audio": (media_type == 'video'),
                "size": human_filesize(size_bytes),
                "thumbnail": entry_thumb
            })

        primary_download = results[0]['url'] if results else thumbnail
        primary_type = results[0]['type'] if results else 'photo'

        return {
            "status": "success",
            "title": title,
            "thumbnail": thumbnail,
            "type": primary_type,
            "download": primary_download,
            "author": info.get('uploader') or "",
            "duration": "",
            "platform": platform,
            "results": results
        }

# Global extractor singleton
extractor = MediaExtractor()
