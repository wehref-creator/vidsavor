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
    if 'linkedin.com' in u or 'lnkd.in' in u:
        return 'linkedin'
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
    elif any(short in url.lower() for short in ['fb.watch', 'fb.me', 'facebook.com/share/', 't.co', 'bit.ly', 'vm.tiktok.com', 'vt.tiktok.com', 'lnkd.in']):
        try:
            s = requests.Session()
            s.headers.update({
                'User-Agent': USER_AGENT,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Dest': 'document',
            })
            resp = s.get(url, allow_redirects=True, timeout=5)
            dest = resp.url or ""
            dest_lower = dest.lower()
            if any(w in dest_lower for w in ['/login', '/checkpoint', '/authwall', 'login.php']):
                qs_next = urllib.parse.parse_qs(urllib.parse.urlparse(dest).query).get('next', [])
                if qs_next and qs_next[0].startswith('http') and '/login' not in qs_next[0].lower():
                    url = qs_next[0]
            elif dest.startswith("http"):
                url = dest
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
        url = re.sub(r'[?&](mibextid|sfnsn|rdid|ref|fs|paipv|eav|__tn__|__cft__\[\d+\]|__cft__%5B\d+%5D)=[^&#]*', '', url)
        if url.endswith('?') or url.endswith('&'):
            url = url[:-1]

    # Pinterest canonicalization (in.pinterest.com, pin.it, etc. -> https://www.pinterest.com/pin/ID/)
    if 'pinterest.com' in url.lower() or 'pinimg.com' in url.lower():
        pin_m = re.search(r'/pin/(?:[^/]+--)?([0-9]+)', url) or re.search(r'pin_id=([0-9]+)', url)
        if pin_m:
            url = f"https://www.pinterest.com/pin/{pin_m.group(1)}/"
        else:
            url = re.sub(r'https?://[a-zA-Z0-9_-]+\.pinterest\.com', 'https://www.pinterest.com', url)

    # LinkedIn normalization & tracking parameter cleanup
    if 'linkedin.com' in url.lower():
        url = re.sub(r'[?&](utm_[^&]+|rcm|lipi|trk|originalSubdomain|licu|eBP)=[^&#]*', '', url)
        if url.endswith('?') or url.endswith('&'):
            url = url[:-1]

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
    # Preserve signed download gateways (rapidcdn, snapcdn) without unpacking
    if any(k in url for k in ['rapidcdn.app', 'download.php']):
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
                if item.get("audio_url"):
                    item["audio_url"] = unpack_token_url(item["audio_url"])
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

        # 7. LinkedIn Dedicated Handler
        elif platform == 'linkedin':
            res = self._extract_linkedin(url)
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
            'linkedin': "Could not fetch LinkedIn video. Please make sure the LinkedIn post is public (not connection-only or private) and contains a video.",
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

                    chosen_aud = best_m4a or best_opus
                    # If no pre-combined With-Sound stream exists (common on newer YouTube videos),
                    # synthesize With-Sound merged options (360p & 720p MP4 + M4A audio) for instant browser muxing
                    if not sound_res_set and chosen_aud:
                        mp4_vids = [v for v in clean_videos if v.get("format") == "mp4" and v.get("_res", 0) > 0]
                        mux_picks: List[Dict[str, Any]] = []
                        for target_res in (360, 720, 480):
                            cand = next((v for v in mp4_vids if v["_res"] == target_res), None)
                            if cand and len(mux_picks) < 2:
                                mux_picks.append(cand)
                        if not mux_picks and mp4_vids:
                            mux_picks.append(min(mp4_vids, key=lambda x: x["_res"]))

                        # Put highest picked With-Sound (720p) or fast low-res (360p) right at the top
                        mux_picks.sort(key=lambda x: x["_res"], reverse=True)
                        for mv in mux_picks:
                            res_val = mv["_res"]
                            merged_bytes = (mv.get("_clen") or 0) + (chosen_aud.get("_clen") or 0)
                            m_size = human_filesize(merged_bytes) if merged_bytes > 0 else mv["size"]
                            m_label = f"{res_val}p HD (With Sound)" if res_val >= 720 else f"{res_val}p (With Sound)"
                            clean_results.append({
                                "url": mv["url"],
                                "audio_url": chosen_aud["url"],
                                "audio_format": chosen_aud["format"],
                                "mux_required": True,
                                "type": "video",
                                "quality": m_label,
                                "has_audio": True,
                                "format": "mp4",
                                "size": m_size,
                                "thumbnail": thumbnail,
                            })

                    for v in clean_videos:
                        clean_results.append({k: val for k, val in v.items() if not k.startswith("_")})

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

        return None

    # =========================================================================
    # 2. TIKTOK EXTRACTOR
    # =========================================================================
    def _extract_tiktok(self, url: str) -> Optional[Dict[str, Any]]:
        # Clean URL query params (?lang=en, etc.)
        clean_url = re.sub(r'[?&].*', '', url).strip()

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
    # 3. INSTAGRAM EXTRACTOR (Multi-Tier: SaveInsta -> FreeVideoSave -> Embed -> yt-dlp)
    # =========================================================================
    def _extract_instagram(self, url: str) -> Optional[Dict[str, Any]]:
        clean_ig_url = canonicalize_url(url)

        # Tier 1: SaveInsta Token + SaveVids Ajax + Hunter Unpacker Decoder
        try:
            session = requests.Session()
            r_page = session.get('https://saveinsta.io', headers={'User-Agent': USER_AGENT}, timeout=4)
            exp_m = re.search(r'k_exp\s*=\s*["\'](\d+)["\']', r_page.text)
            token_m = re.search(r'k_token\s*=\s*["\']([a-f0-9]+)["\']', r_page.text)
            if exp_m and token_m:
                payload = {
                    'k_exp': exp_m.group(1),
                    'k_token': token_m.group(1),
                    'q': clean_ig_url,
                    't': 'media',
                    'lang': 'en',
                    'v': 'v2'
                }
                api_headers = {
                    'User-Agent': USER_AGENT,
                    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                    'Origin': 'https://saveinsta.io',
                    'Referer': 'https://saveinsta.io/',
                    'X-Requested-With': 'XMLHttpRequest'
                }
                res = session.post('https://savevids.to/api/ajaxSearch', data=payload, headers=api_headers, timeout=7)
                if res.status_code == 200:
                    j = res.json()
                    html = j.get('data', '')
                    if html:
                        m = re.search(r'}\s*\(\s*"([^"]+)"\s*,\s*(\d+|"[^"]*")\s*,\s*"([^"]+)"\s*,\s*(\d+)\s*,\s*(\d+)\s*,', html)
                        decoded = decode_hunter(m.group(1), m.group(3), int(m.group(4)), int(m.group(5))) if m else html

                        img_urls = re.findall(r'<img[^>]+src=\\?"([^"\\]+)\\?"', decoded)
                        thumb = unpack_token_url(img_urls[0]) if img_urls else ""

                        # Match all <a> tags regardless of attribute order (title before href OR href before title)
                        cand_links = []
                        for a_tag in re.findall(r'<a\b[^>]*>', decoded, flags=re.IGNORECASE):
                            href_m = re.search(r'href=\\?"([^"\\]+)\\?"', a_tag, flags=re.IGNORECASE)
                            if not href_m:
                                continue
                            href_val = href_m.group(1)
                            if not href_val.startswith("http"):
                                continue
                            title_m = re.search(r'title=\\?"([^"\\]*)\\?"', a_tag, flags=re.IGNORECASE)
                            title_val = title_m.group(1) if title_m else ""
                            cand_links.append((href_val, title_val))

                        videos = []
                        photos = []

                        for u, a_title in cand_links:
                            clean_u = unpack_token_url(u)
                            if not clean_u or not clean_u.startswith("http"):
                                continue
                            tl = a_title.lower()
                            cl = clean_u.lower()
                            if "download video" in tl:
                                is_v = True
                                is_img = False
                            else:
                                is_v = (
                                    ".mp4" in cl or "/o1/v/" in cl or
                                    ("video" in tl and "image" not in tl and "photo" not in tl and "thumb" not in tl)
                                )
                                is_img = (
                                    "download image" in tl or "download photo" in tl or "thumb" in tl or
                                    ".jpg" in cl or ".jpeg" in cl or ".png" in cl or ".webp" in cl or "/v/t51." in cl
                                )

                            if is_v and not is_img:
                                if clean_u not in videos:
                                    videos.append(clean_u)
                            elif is_img or "photo" in cl or "saveinsta" in cl or "snapcdn" in cl:
                                if clean_u not in photos:
                                    photos.append(clean_u)

                        results = []
                        is_carousel = (len(videos) + len(photos)) > 1
                        for idx, v in enumerate(videos):
                            q_label = f"Video #{idx + 1}" if is_carousel else ("1080p Full HD" if idx == 0 else "720p HD")
                            results.append({
                                "url": v,
                                "type": "video",
                                "quality": q_label,
                                "format": "mp4",
                                "has_audio": True,
                                "size": "HD MP4",
                                "thumbnail": thumb
                            })

                        for idx, p in enumerate(photos):
                            results.append({
                                "url": p,
                                "type": "photo",
                                "quality": f"Photo #{idx + 1}",
                                "format": "jpg",
                                "has_audio": False,
                                "size": "Original JPG",
                                "thumbnail": p
                            })

                        if thumb and not photos:
                            results.append({
                                "url": thumb,
                                "type": "photo",
                                "quality": "Cover Image",
                                "format": "jpg",
                                "has_audio": False,
                                "size": "Original JPG",
                                "thumbnail": thumb
                            })

                        if results:
                            return {
                                "status": "success",
                                "title": "Instagram Carousel" if is_carousel else "Instagram Media",
                                "thumbnail": thumb or (photos[0] if photos else ""),
                                "type": results[0]["type"],
                                "download": results[0]["url"],
                                "author": "Instagram Creator",
                                "duration": "",
                                "platform": "instagram",
                                "results": results
                            }
        except Exception as e:
            logger.warning(f"Instagram SaveInsta error: {e}")

        # Tier 2: FreeVideoSave Instagram Engine (supports /p/, carousels, and /reel/)
        try:
            fvs_resp = requests.post(
                "https://freevideosave.com/fetch",
                json={"url": clean_ig_url},
                headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'},
                timeout=7
            )
            if fvs_resp.status_code == 200:
                fvs_data = fvs_resp.json()
                if fvs_data.get("status") == "success" and fvs_data.get("results"):
                    fvs_thumb = unpack_token_url(fvs_data.get("thumbnail") or "")
                    fvs_title = str(fvs_data.get("title") or "Instagram Media").strip()
                    results = []
                    seen = set()
                    raw_items = fvs_data.get("results") or []
                    is_carousel = len(raw_items) > 1
                    v_idx = 0
                    p_idx = 0
                    for item in raw_items:
                        raw_u = str(item.get("url") or "").strip()
                        if not raw_u:
                            continue
                        if raw_u.startswith("/"):
                            raw_u = "https://freevideosave.com" + raw_u
                        unpacked = unpack_token_url(raw_u)
                        final_u = unpacked if unpacked.startswith("http") else raw_u
                        if final_u in seen:
                            continue
                        seen.add(final_u)

                        itype = str(item.get("type") or "").lower()
                        q_str = str(item.get("quality") or "").strip()
                        is_photo = itype in ("image", "photo") or (".jpg" in final_u.lower() and ".mp4" not in final_u.lower())
                        if is_photo:
                            p_idx += 1
                            results.append({
                                "url": final_u,
                                "type": "photo",
                                "quality": f"Photo #{p_idx}" if is_carousel else "Original Photo (HD)",
                                "format": "jpg",
                                "has_audio": False,
                                "size": "Original JPG",
                                "thumbnail": final_u
                            })
                        else:
                            v_idx += 1
                            results.append({
                                "url": final_u,
                                "type": "video",
                                "quality": f"Video #{v_idx}" if is_carousel else (q_str or "1080p Full HD"),
                                "format": "mp4",
                                "has_audio": True,
                                "size": "HD MP4",
                                "thumbnail": fvs_thumb
                            })

                    if results:
                        return {
                            "status": "success",
                            "title": fvs_title[:120] if fvs_title else "Instagram Media",
                            "thumbnail": fvs_thumb or results[0].get("thumbnail", ""),
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": "Instagram Creator",
                            "duration": "",
                            "platform": "instagram",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"Instagram FreeVideoSave fallback error: {e}")

        # Tier 3: Direct Instagram Embed Captioned Extractor (/p/, /reel/, /tv/)
        try:
            sc_m = re.search(r'/(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)', clean_ig_url)
            if sc_m:
                shortcode = sc_m.group(1)
                embed_url = f"https://www.instagram.com/p/{shortcode}/embed/captioned/"
                e_resp = requests.get(
                    embed_url,
                    headers={
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                        'Accept-Language': 'en-US,en;q=0.9'
                    },
                    timeout=5
                )
                if e_resp.status_code == 200 and '/accounts/login' not in str(e_resp.url) and e_resp.text:
                    raw_html = e_resp.text
                    results = []
                    seen = set()

                    # Extract EmbeddedMediaImage src on raw HTML before unescaping alt attributes
                    for img_tag in re.findall(r'<img[^>]+EmbeddedMediaImage[^>]*>', raw_html, flags=re.IGNORECASE):
                        src_m = re.search(r'src=["\'](https://[^"\']+)["\']', img_tag, flags=re.IGNORECASE)
                        if src_m:
                            im = html_lib.unescape(src_m.group(1)).strip()
                            if 'rsrc.php' not in im and 's150x150' not in im and im not in seen:
                                seen.add(im)
                                results.append({
                                    "url": im,
                                    "type": "photo",
                                    "quality": f"Photo #{sum(1 for r in results if r['type'] == 'photo') + 1}",
                                    "format": "jpg",
                                    "has_audio": False,
                                    "size": "Original JPG",
                                    "thumbnail": im
                                })

                    e_html_dec = re.sub(r'\\u0026', '&', raw_html.replace(r'\/', '/'))

                    # Extract video URLs if present in embed payload
                    for vm in re.findall(r'"video_url"\s*:\s*"(https://[^"]+)"', e_html_dec):
                        vm_clean = html_lib.unescape(vm)
                        if vm_clean not in seen:
                            seen.add(vm_clean)
                            results.insert(0, {
                                "url": vm_clean,
                                "type": "video",
                                "quality": f"Video #{sum(1 for r in results if r['type'] == 'video') + 1}",
                                "format": "mp4",
                                "has_audio": True,
                                "size": "HD MP4",
                                "thumbnail": ""
                            })

                    for im in re.findall(r'"display_url"\s*:\s*"(https://[^"]+)"', e_html_dec):
                        im_clean = html_lib.unescape(im)
                        if 'rsrc.php' in im_clean or 's150x150' in im_clean or im_clean in seen:
                            continue
                        seen.add(im_clean)
                        results.append({
                            "url": im_clean,
                            "type": "photo",
                            "quality": f"Photo #{sum(1 for r in results if r['type'] == 'photo') + 1}",
                            "format": "jpg",
                            "has_audio": False,
                            "size": "Original JPG",
                            "thumbnail": im_clean
                        })

                    if results:
                        first_img = next((r["url"] for r in results if r["type"] == "photo"), "")
                        for r in results:
                            if not r.get("thumbnail"):
                                r["thumbnail"] = first_img
                        return {
                            "status": "success",
                            "title": "Instagram Post" if len(results) == 1 else "Instagram Carousel",
                            "thumbnail": first_img,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": "Instagram Creator",
                            "duration": "",
                            "platform": "instagram",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"Instagram embed fallback error: {e}")

        # Tier 4: yt-dlp with mobile iOS client headers (video/reels)
        try:
            ydl_opts = dict(self.ydl_opts_base)
            ydl_opts['http_headers'] = {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1',
                'X-IG-App-ID': '936619743392459',
                'Referer': 'https://www.instagram.com/'
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(clean_ig_url, download=False)
                if info:
                    parsed = self._parse_info(info, 'instagram', clean_ig_url)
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

    @staticmethod
    def _extract_fb_target_id(url: str) -> str:
        """Extract the canonical numeric Facebook video/reel ID from a URL when present."""
        if not url:
            return ""
        patterns = [
            r'[?&](?:v|video_id|story_fbid)=(\d{7,22})',
            r'/(?:reel|videos?|watch)(?:/[^/?#]+)?/(\d{7,22})(?:[/?#]|$)',
            r'/video\.php\?(?:[^#]*&)?v=(\d{7,22})',
        ]
        for pat in patterns:
            m = re.search(pat, url, flags=re.IGNORECASE)
            if m:
                return m.group(1)
        return ""

    @staticmethod
    def _scope_fb_html_to_video(text: str, target_vid: str) -> str:
        """
        Isolate JSON slices belonging strictly to `target_vid` so Up Next / creator feed
        videos on the same Facebook page never leak into the stream candidate pool.
        """
        if not text or not target_vid:
            return ""

        vid_key_pat = re.compile(r'"(?:video_id|videoId|id|legacy_id)"\s*:\s*"(\d{7,22})"')
        target_pat = re.compile(rf'"(?:video_id|videoId|id|legacy_id|target_id)"\s*:\s*"{re.escape(target_vid)}"')
        matches = list(target_pat.finditer(text))
        if not matches:
            return ""

        # Bound each slice by clamping out the enclosing JSON objects of any non-target video IDs
        slices: List[str] = []
        covered_ranges: List[tuple] = []
        for m in matches:
            pos = m.start()
            # Skip if already inside an extracted slice
            if any(a <= pos <= b for a, b in covered_ranges):
                continue

            win_start = max(0, pos - 2200)
            win_end = min(len(text), pos + 6500)

            # Clamp start right after the closing '}' of the last different video object before `pos`
            prev_others = [o for o in vid_key_pat.finditer(text, win_start, pos) if o.group(1) != target_vid]
            if prev_others:
                last_other = prev_others[-1]
                depth = 0
                in_str = False
                esc = False
                cut_at = last_other.end()
                for idx in range(last_other.start(), pos):
                    ch = text[idx]
                    if esc:
                        esc = False
                    elif ch == '\\':
                        esc = True
                    elif ch == '"':
                        in_str = not in_str
                    elif not in_str:
                        if ch == '{':
                            depth += 1
                        elif ch == '}':
                            if depth == 0:
                                cut_at = idx + 1
                                break
                            depth -= 1
                win_start = max(win_start, cut_at)

            # Clamp end right before the opening '{' of the next different video object after `m.end()`
            next_others = [o for o in vid_key_pat.finditer(text, m.end(), win_end) if o.group(1) != target_vid]
            if next_others:
                first_other = next_others[0]
                depth = 0
                in_str = False
                esc = False
                cut_end = first_other.start()
                for idx in range(first_other.start() - 1, m.end() - 1, -1):
                    ch = text[idx]
                    if ch == '"' and (idx == 0 or text[idx - 1] != '\\'):
                        in_str = not in_str
                    elif not in_str:
                        if ch == '}':
                            depth += 1
                        elif ch == '{':
                            if depth == 0:
                                cut_end = idx
                                break
                            depth -= 1
                win_end = min(win_end, cut_end)

            if win_end > win_start:
                covered_ranges.append((win_start, win_end))
                slices.append(text[win_start:win_end])

        return "\n".join(slices)

    def _scrape_fb_html_sources(self, url: str) -> Dict[str, Any]:
        """Scrape HD/SD streams and rich metadata strictly for the requested Facebook video."""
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
        scoped = False
        target_vid = self._extract_fb_target_id(url)

        # Prefer single-video embed plugin first when URL isn't already plugin, as it never embeds creator "Up Next" feeds
        candidate_endpoints: List[tuple] = []
        if 'facebook.com' in url.lower() and '/plugins/video.php' not in url.lower():
            plugin_ep = f"https://www.facebook.com/plugins/video.php?href={urllib.parse.quote(url, safe='')}&show_text=0"
            candidate_endpoints.append((plugin_ep, True))
        candidate_endpoints.append((url, False))

        for idx, (endpoint, is_plugin) in enumerate(candidate_endpoints):
            # Skip full page if isolated plugin embed already returned both HD and metadata
            if idx > 0 and hd_urls and title and scoped:
                break
            try:
                r = requests.get(endpoint, headers=nav_headers, timeout=4, allow_redirects=True)
                if r.status_code != 200 or not r.text or any(w in str(r.url).lower() for w in ['/login', '/checkpoint']):
                    continue
                text = r.text.replace(r'\/', '/')

                # Discover target_vid from redirected URL or og:url / canonical if initial URL was a share/post link
                if not target_vid:
                    target_vid = self._extract_fb_target_id(str(r.url or ''))
                if not target_vid:
                    og_u_m = re.search(r'<meta[^>]+property=["\']og:url["\'][^>]+content=["\']([^"\']+)["\']', text)
                    if og_u_m:
                        target_vid = self._extract_fb_target_id(html_lib.unescape(og_u_m.group(1)))

                # Determine isolated search buffer for stream extraction
                if is_plugin:
                    scoped_plugin = self._scope_fb_html_to_video(text, target_vid) if target_vid else ""
                    stream_text = scoped_plugin or text
                    scoped = True
                elif target_vid:
                    scoped_slices = self._scope_fb_html_to_video(text, target_vid)
                    if scoped_slices:
                        stream_text = scoped_slices
                        scoped = True
                    else:
                        # Avoid pulling unrelated creator/Up-Next streams from unscoped full pages
                        stream_text = ""
                else:
                    # Unknown video ID on full page: only allow first match if no scoped source succeeded later
                    stream_text = text

                if stream_text:
                    # 1. Extract progressive_urls JSON blocks
                    for m in re.finditer(r'"progressive_url"\s*:\s*"([^"]+)"[^\}]{0,300}?"quality"\s*:\s*"([^"]+)"', stream_text):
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
                        for match_u in re.findall(pat, stream_text):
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
                        for match_u in re.findall(pat, stream_text):
                            u_dec = self._decode_fb_url(match_u)
                            if u_dec.startswith('http') and u_dec not in sd_urls and u_dec not in hd_urls:
                                sd_urls.append(u_dec)

                    # If unscoped full page was parsed, keep only the very first stream of each tier
                    if not is_plugin and not target_vid:
                        hd_urls = hd_urls[:1]
                        sd_urls = sd_urls[:1]

                # 4. Metadata (clean title, description, author, duration, thumbnail) — prefer scoped/plugin buffer
                meta_text = stream_text or text
                if not author:
                    for pat in [
                        r'"ownerName"\s*:\s*"([^"]+)"',
                        r'"video_owner"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"',
                        r'"actors"\s*:\s*\[\s*\{\s*"__typename"\s*:\s*"[^"]+"\s*,\s*"name"\s*:\s*"([^"]+)"',
                    ]:
                        am = re.search(pat, meta_text) or (re.search(pat, text) if meta_text is not text else None)
                        if am:
                            cand_author = html_lib.unescape(re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), am.group(1))).strip()
                            if cand_author and cand_author.lower() not in ('facebook', 'watch', 'reels'):
                                author = cand_author
                                break
                            elif cand_author and not author:
                                author = cand_author

                if duration_sec is None:
                    dm = re.search(r'"playable_duration_in_ms"\s*:\s*([0-9]+)', meta_text)
                    if dm:
                        ms_val = int(dm.group(1))
                        if ms_val > 0:
                            duration_sec = ms_val / 1000.0

                if not description:
                    for pat in [
                        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
                        r'"message"\s*:\s*\{\s*"text"\s*:\s*"([^"]+)"',
                    ]:
                        descm = re.search(pat, text if 'og:' in pat else meta_text)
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
                        thm = re.search(pat, text if 'og:' in pat else meta_text)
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
            "scoped": scoped,
        }

    def _extract_facebook(self, url: str) -> Optional[Dict[str, Any]]:
        hd_candidates: List[Dict[str, Any]] = []
        sd_candidates: List[Dict[str, Any]] = []
        audio_candidates: List[Dict[str, Any]] = []

        # Step 1: Direct Facebook HTML & Plugin Extraction (scoped to target video ID)
        scraped = self._scrape_fb_html_sources(url)
        thumb = scraped.get("thumb") or ""
        title = scraped.get("title") or ""
        description = scraped.get("description") or ""
        author = scraped.get("author") or ""
        duration_sec = scraped.get("duration_sec")
        is_scoped = bool(scraped.get("scoped"))

        for u in scraped.get("hd_urls", []):
            hd_candidates.append({"url": u, "height": self._parse_fb_efg(u).get("height") or 720, "source": "direct_hd"})
        for u in scraped.get("sd_urls", []):
            sd_candidates.append({"url": u, "height": self._parse_fb_efg(u).get("height") or 360, "source": "direct_sd"})

        # Step 2: yt-dlp (always run if scrape wasn't strictly scoped, HD missing, or title missing)
        if not is_scoped or not hd_candidates or not title:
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

                        yt_hd: List[Dict[str, Any]] = []
                        yt_sd: List[Dict[str, Any]] = []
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
                                    yt_hd.append(item)
                                else:
                                    yt_sd.append(item)

                        # When initial HTML wasn't strictly scoped, trust yt-dlp's exact target video streams first
                        if not is_scoped and (yt_hd or yt_sd):
                            hd_candidates = yt_hd
                            sd_candidates = yt_sd
                        else:
                            hd_candidates.extend(yt_hd)
                            sd_candidates.extend(yt_sd)
            except Exception as e:
                logger.warning(f"Facebook yt-dlp error: {e}")

        # Step 3: FreeVideoSave Facebook fallback (when datacenter IP hits Facebook login wall or lacks HD)
        if not hd_candidates:
            try:
                fvs_r = requests.post("https://freevideosave.com/fetch", json={"url": url}, timeout=8, headers={'User-Agent': USER_AGENT})
                if fvs_r.status_code == 200:
                    fvs_d = fvs_r.json()
                    if fvs_d.get("status") == "success" and fvs_d.get("results"):
                        if not thumb and fvs_d.get("thumbnail"):
                            thumb = unpack_token_url(fvs_d["thumbnail"])
                        if not title:
                            title = self._clean_fb_title(fvs_d.get("title") or "")
                        for m in fvs_d["results"]:
                            raw_m_url = m.get("url") or ""
                            if not raw_m_url:
                                continue
                            if raw_m_url.startswith("/"):
                                raw_m_url = "https://freevideosave.com" + raw_m_url
                            unpacked = unpack_token_url(raw_m_url)
                            q_str = str(m.get("quality") or "").lower()
                            is_hd = ('hd' in q_str) or ('1080' in q_str) or ('720' in q_str)
                            h = 1080 if '1080' in q_str else (720 if is_hd else 360)
                            item = {"url": raw_m_url, "unpacked": unpacked, "height": h, "bytes": 0, "source": "fvs"}
                            if is_hd:
                                hd_candidates.append(item)
                            else:
                                sd_candidates.append(item)
            except Exception as e:
                logger.warning(f"Facebook FreeVideoSave fallback error: {e}")

        # Deduplicate & probe actual byte sizes (limit network HEAD probes to avoid Vercel timeout)
        probe_budget = [3]
        def dedup_and_probe(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            seen = set()
            out = []
            for c in cands:
                key = unpack_token_url(c.get("unpacked") or c["url"])
                if not key or key in seen:
                    continue
                seen.add(key)
                b = c.get("bytes") or 0
                if not b and probe_budget[0] > 0:
                    probe_budget[0] -= 1
                    b = self._probe_fb_bytes(key, duration_sec)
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

        # Add Original Audio (M4A) under More Options (use genuine audio-only track when available)
        if audio_candidates:
            best_aud = max(audio_candidates, key=lambda x: x.get("abr", 0))
            aud_size = human_filesize(best_aud["bytes"]) if best_aud["bytes"] > 0 else estimate_stream_size(0, duration_sec, is_audio=True, abr=best_aud["abr"])
            results.append({
                "url": best_aud["url"],
                "type": "audio",
                "quality": "Original Audio (M4A)",
                "format": "m4a",
                "has_audio": True,
                "size": aud_size,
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
    # 5. PINTEREST EXTRACTOR (Verified Video + Exact Pin Original Resolution)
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
                    pin_m = re.search(r'/pin/(?:[^/]+--)?([0-9]+)', cur_u)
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

        # Tier 0 Meta: Pinterest Official oEmbed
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

        # Tier 1: Direct Pin HTML & Embedded Relay JSON Extraction
        video_results: List[Dict[str, Any]] = []
        photo_results: List[Dict[str, Any]] = []
        seen_urls = set()
        title = ""
        thumb = oe_thumb or ""
        html = ""

        try:
            r = requests.get(url, headers={'User-Agent': USER_AGENT, 'Accept-Language': 'en-US,en;q=0.9'}, timeout=5, allow_redirects=True)
            html = html_lib.unescape(r.text).replace('\\/', '/')

            title_m = re.findall(r'<title>([^<]+)</title>', html)
            title = title_m[0].split('|')[0].strip() if title_m else ""
            if not title or title.lower() == "pinterest":
                og_t = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:)?title["\'][^>]+content=["\']([^"\']+)["\']', html)
                if og_t:
                    title = og_t.group(1).split('|')[0].strip()
            if not title:
                title = oe_title or "Pinterest Media"

            og_img = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:)?image["\'][^>]+content=["\']([^"\']+)["\']', html)
            if og_img and og_img.group(1).startswith('http'):
                thumb = og_img.group(1)

            # 1a. Extract genuine MP4 URLs from Pinterest video_list JSON & HTML
            # Prioritize explicit V_1080P / V_720P / V_EXP7 / V_480P JSON entries first
            for vm in re.finditer(r'"(V_(?:1080P|720P|EXP7|480P|360P))"\s*:\s*\{[^}]*?"url"\s*:\s*"(https?://[^"]+\.mp4[^"]*)"', html):
                v_tag, v_u = vm.group(1), vm.group(2).split('&amp;')[0]
                if v_u not in seen_urls:
                    seen_urls.add(v_u)
                    q_label = "1080p Full HD Video" if "1080" in v_tag else ("720p HD Video" if "720" in v_tag or "EXP7" in v_tag else "480p Video")
                    video_results.append({
                        "url": v_u,
                        "type": "video",
                        "quality": q_label,
                        "format": "mp4",
                        "has_audio": True,
                        "size": "HD MP4" if "720" in q_label or "1080" in q_label else "SD MP4",
                        "thumbnail": thumb
                    })

            # 1b. Any remaining direct .mp4 URLs on v*.pinimg.com
            for m in re.findall(r'https?://v[0-9a-zA-Z]*\.pinimg\.com/videos/[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*', html):
                clean_m = m.split('&amp;')[0]
                if clean_m not in seen_urls:
                    seen_urls.add(clean_m)
                    q_label = "1080p HD Video" if "1080" in clean_m else ("720p HD Video" if "720" in clean_m else "HD Video (MP4)")
                    video_results.append({
                        "url": clean_m,
                        "type": "video",
                        "quality": q_label,
                        "format": "mp4",
                        "has_audio": True,
                        "size": "HD MP4",
                        "thumbnail": thumb
                    })

            # 1c. If only HLS .m3u8 exists in HTML, probe candidate progressive MP4 paths with HEAD so we never return a 404 link
            if not video_results:
                m3u8s = re.findall(r'https?://v[0-9a-zA-Z]*\.pinimg\.com/videos/[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*', html)
                for m_hls in m3u8s[:2]:
                    for variant in ['/720p/', '/expMp4/', '/480p/']:
                        cand_mp4 = re.sub(r'/hls/', variant, m_hls)
                        cand_mp4 = re.sub(r'master\.m3u8.*', 'video.mp4', cand_mp4)
                        cand_mp4 = re.sub(r'\.m3u8.*', '.mp4', cand_mp4)
                        if cand_mp4 in seen_urls:
                            continue
                        try:
                            hd = requests.head(cand_mp4, headers={'User-Agent': USER_AGENT}, timeout=2.0, allow_redirects=True)
                            if hd.status_code == 200:
                                seen_urls.add(cand_mp4)
                                video_results.append({
                                    "url": cand_mp4,
                                    "type": "video",
                                    "quality": "720p HD Video" if "720" in variant or "expMp4" in variant else "480p Video",
                                    "format": "mp4",
                                    "has_audio": True,
                                    "size": "HD MP4",
                                    "thumbnail": thumb
                                })
                                break
                        except Exception:
                            pass

            # 2. Extract exact Pin original image ("orig":{"width":...,"url":"..."}) BEFORE sidebar regexes
            orig_json_urls = re.findall(r'"orig"\s*:\s*\{[^}]*?"url"\s*:\s*"(https?://i\.pinimg\.com/originals/[^"]+)"', html)
            for oimg in orig_json_urls[:2]:
                if oimg not in seen_urls:
                    seen_urls.add(oimg)
                    ext = oimg.split('?')[0].split('.')[-1].lower()
                    if ext not in ('jpg', 'jpeg', 'png', 'webp', 'gif'):
                        ext = 'jpg'
                    photo_results.append({
                        "url": oimg,
                        "type": "photo",
                        "quality": f"Original High-Res ({ext.upper()})",
                        "format": ext,
                        "has_audio": False,
                        "size": "Original Resolution",
                        "thumbnail": oimg
                    })

            # Fallback to upgraded og:image / oEmbed thumbnail if no "orig" JSON match was found
            for candidate_thumb in [thumb, oe_thumb]:
                if candidate_thumb and candidate_thumb.startswith('http'):
                    orig_u = re.sub(r'https?://i\.pinimg\.com/[^/]+/', 'https://i.pinimg.com/originals/', candidate_thumb)
                    if orig_u not in seen_urls and '/avatars/' not in orig_u:
                        seen_urls.add(orig_u)
                        ext = orig_u.split('?')[0].split('.')[-1].lower()
                        if ext not in ('jpg', 'jpeg', 'png', 'webp', 'gif'):
                            ext = 'jpg'
                        photo_results.append({
                            "url": orig_u,
                            "type": "photo",
                            "quality": f"Original High-Res ({ext.upper()})",
                            "format": ext,
                            "has_audio": False,
                            "size": "Original Resolution",
                            "thumbnail": candidate_thumb
                        })

            # Fallback regex across HTML if neither JSON "orig" nor og:image/oEmbed yielded a Pin image
            if not photo_results:
                for img in re.findall(r'https?://i\.pinimg\.com/(?:originals|736x|564x|474x)/[a-zA-Z0-9/_-]{10,80}\.(?:jpg|jpeg|png|webp)', html):
                    if '/avatars/' in img or '/75x75' in img or '/30x30' in img:
                        continue
                    orig_img = re.sub(r'https?://i\.pinimg\.com/[^/]+/', 'https://i.pinimg.com/originals/', img)
                    if not thumb:
                        thumb = orig_img
                    if orig_img not in seen_urls:
                        seen_urls.add(orig_img)
                        ext = orig_img.split('.')[-1].lower()
                        photo_results.append({
                            "url": orig_img,
                            "type": "photo",
                            "quality": f"Original High-Res ({ext.upper()})",
                            "format": ext,
                            "has_audio": False,
                            "size": "Original Resolution",
                            "thumbnail": orig_img
                        })
                    if len(photo_results) >= 2:
                        break
        except Exception as e:
            logger.warning(f"Pinterest direct scrape error: {e}")

        # Tier 2 & 3: Only run yt-dlp / FreeVideoSave if no verified video was found AND HTML failed OR shows video signals
        html_has_video_hint = any(k in html.lower() for k in ['pinimg.com/videos', '.m3u8', '"is_video":true', 'video_list'])
        need_video_fallback = (not video_results) and (not photo_results or html_has_video_hint)

        if need_video_fallback:
            try:
                ydl_pin_opts = dict(self.ydl_opts_base)
                ydl_pin_opts['socket_timeout'] = 4
                with yt_dlp.YoutubeDL(ydl_pin_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    if info:
                        parsed = self._parse_info(info, 'pinterest', url)
                        if parsed and parsed.get('results'):
                            return parsed
            except Exception as e:
                logger.warning(f"Pinterest yt-dlp error: {e}")

        if need_video_fallback and not video_results:
            try:
                fvs_r = requests.post("https://freevideosave.com/fetch", json={"url": url}, headers={'User-Agent': USER_AGENT}, timeout=5)
                if fvs_r.status_code == 200:
                    fvs_d = fvs_r.json()
                    if fvs_d.get("status") == "success" and fvs_d.get("results"):
                        fvs_thumb = unpack_token_url(fvs_d.get("thumbnail") or "") or thumb
                        results = []
                        for m in fvs_d.get("results") or []:
                            raw_u = str(m.get("url") or "").strip()
                            if not raw_u:
                                continue
                            if raw_u.startswith("/"):
                                raw_u = "https://freevideosave.com" + raw_u
                            unpacked = unpack_token_url(raw_u)
                            final_u = unpacked if unpacked.startswith("http") else raw_u
                            itype = str(m.get("type") or "video").lower()
                            results.append({
                                "url": final_u,
                                "type": "photo" if itype in ("image", "photo") else "video",
                                "quality": str(m.get("quality") or "HD MP4"),
                                "format": "jpg" if itype in ("image", "photo") else "mp4",
                                "has_audio": itype not in ("image", "photo"),
                                "size": str(m.get("size") or "HD File"),
                                "thumbnail": fvs_thumb
                            })
                        if results:
                            return {
                                "status": "success",
                                "title": str(fvs_d.get("title") or title or "Pinterest Media")[:110],
                                "thumbnail": fvs_thumb,
                                "type": results[0]["type"],
                                "download": results[0]["url"],
                                "author": oe_author,
                                "duration": "",
                                "platform": "pinterest",
                                "results": results
                            }
            except Exception as e:
                logger.warning(f"Pinterest FreeVideoSave error: {e}")

        combined_results = video_results + photo_results
        if combined_results:
            final_thumb = thumb or oe_thumb or combined_results[0].get('thumbnail') or ""
            for item in combined_results:
                if not item.get('thumbnail'):
                    item['thumbnail'] = final_thumb
            return {
                "status": "success",
                "title": title or oe_title or "Pinterest Media",
                "thumbnail": final_thumb,
                "type": combined_results[0]["type"],
                "download": combined_results[0]["url"],
                "author": oe_author,
                "duration": "",
                "platform": "pinterest",
                "results": combined_results
            }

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
    # 7. LINKEDIN VIDEO & POST EXTRACTOR
    # =========================================================================
    def _extract_linkedin(self, url: str) -> Optional[Dict[str, Any]]:
        clean_li_url = canonicalize_url(url)

        # Tier 1: Direct Public LinkedIn Page + Embed Endpoint Scraper
        endpoints = [clean_li_url]
        urn_m = re.search(r'(urn:li:(?:activity|ugcPost|share):\d+)', clean_li_url)
        act_m = re.search(r'(?:activity|ugcPost)-(\d{15,25})', clean_li_url)
        if urn_m:
            endpoints.append(f"https://www.linkedin.com/embed/feed/update/{urn_m.group(1)}")
        elif act_m:
            endpoints.append(f"https://www.linkedin.com/embed/feed/update/urn:li:activity:{act_m.group(1)}")

        nav_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.linkedin.com/'
        }

        video_sources: List[Dict[str, Any]] = []
        seen_urls = set()
        thumb = ""
        title = ""
        author = ""

        for ep in endpoints:
            try:
                r = requests.get(ep, headers=nav_headers, timeout=6, allow_redirects=True)
                if r.status_code != 200 or not r.text or '/login' in str(r.url) or '/authwall' in str(r.url):
                    continue
                raw_html = r.text
                unesc_html = html_lib.unescape(raw_html).replace(r'\/', '/')

                # 1. Extract data-sources JSON arrays (highest-quality MP4 bitrates)
                for ds_raw in re.findall(r'data-sources=["\'](\[.*?\])["\']', raw_html, flags=re.DOTALL):
                    try:
                        sources = json.loads(html_lib.unescape(ds_raw))
                        for src_item in sources:
                            v_u = str(src_item.get('src') or '').strip()
                            if not v_u.startswith('http') or v_u in seen_urls:
                                continue
                            if '.m3u8' in v_u.lower():
                                continue
                            seen_urls.add(v_u)
                            br = int(src_item.get('data-bitrate') or src_item.get('bitrate') or 0)
                            res_h = 1080 if br >= 2000000 or '1080' in v_u else (720 if br >= 900000 or '720' in v_u else (480 if br >= 400000 or '480' in v_u else 360))
                            video_sources.append({"url": v_u, "bitrate": br, "height": res_h})
                    except Exception:
                        pass

                # 2. Extract JSON-LD VideoObject & dms.licdn.com MP4 links
                for u_cand in re.findall(r'(https://dms\.licdn\.com/playlist/vid/[^"\'\s<>\\]+)', unesc_html):
                    if u_cand in seen_urls or '.m3u8' in u_cand.lower():
                        continue
                    if '.mp4' in u_cand.lower() or 'mp4-' in u_cand.lower():
                        seen_urls.add(u_cand)
                        h_m = re.search(r'mp4-(\d{3,4})p', u_cand.lower())
                        res_h = int(h_m.group(1)) if h_m else (1080 if '1080' in u_cand else (720 if '720' in u_cand else 480))
                        video_sources.append({"url": u_cand, "bitrate": res_h * 1000, "height": res_h})

                # 3. Extract og:video fallback
                for vm in re.findall(r'<meta[^>]+property=["\']og:video(?::url|:secure_url)?["\'][^>]+content=["\']([^"\']+)["\']', raw_html, flags=re.IGNORECASE):
                    v_u = html_lib.unescape(vm).strip()
                    if v_u.startswith('http') and v_u not in seen_urls and '.m3u8' not in v_u.lower():
                        seen_urls.add(v_u)
                        video_sources.append({"url": v_u, "bitrate": 720000, "height": 720})

                # 4. Metadata (title, thumbnail, author)
                if not title:
                    tm = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', raw_html, flags=re.IGNORECASE)
                    if not tm:
                        tm = re.search(r'<title>([\s\S]*?)</title>', raw_html, flags=re.IGNORECASE)
                    if tm:
                        cand_t = re.sub(r'\s*\|\s*LinkedIn\s*$', '', html_lib.unescape(tm.group(1)), flags=re.IGNORECASE).strip()
                        if cand_t and 'sign in' not in cand_t.lower() and 'login' not in cand_t.lower():
                            title = cand_t
                if not thumb:
                    im = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', raw_html, flags=re.IGNORECASE)
                    if not im:
                        im = re.search(r'data-poster-url=["\']([^"\']+)["\']', raw_html, flags=re.IGNORECASE)
                    if im:
                        cand_img = html_lib.unescape(im.group(1)).strip()
                        if cand_img.startswith('http') and 'static.licdn.com/sc/h/' not in cand_img:
                            thumb = cand_img
                if not author and title and ' on LinkedIn:' in title:
                    author = title.split(' on LinkedIn:', 1)[0].strip()

                if video_sources:
                    break
            except Exception as e:
                logger.warning(f"LinkedIn direct HTML scrape error ({ep}): {e}")

        if video_sources:
            video_sources.sort(key=lambda x: (x['height'], x['bitrate']), reverse=True)
            results = []
            seen_h = set()
            for idx, vs in enumerate(video_sources):
                h = vs['height']
                q_label = f"{h}p {'Full HD' if h >= 1080 else 'HD' if h >= 720 else 'SD'}"
                if q_label in seen_h:
                    q_label = f"{h}p MP4 (#{idx + 1})"
                seen_h.add(q_label)
                results.append({
                    "url": vs['url'],
                    "type": "video",
                    "quality": q_label,
                    "format": "mp4",
                    "has_audio": True,
                    "size": "HD MP4" if h >= 720 else "Standard MP4",
                    "thumbnail": thumb
                })
            if thumb:
                results.append({
                    "url": thumb,
                    "type": "photo",
                    "quality": "Cover Photo",
                    "format": "jpg",
                    "has_audio": False,
                    "size": "Original JPG",
                    "thumbnail": thumb
                })
            return {
                "status": "success",
                "title": (title[:110] if title else "LinkedIn Video"),
                "thumbnail": thumb,
                "type": "video",
                "download": results[0]["url"],
                "author": author or "LinkedIn Creator",
                "duration": "",
                "platform": "linkedin",
                "results": results
            }

        # Tier 2: FreeVideoSave Fallback
        try:
            fvs_r = requests.post(
                "https://freevideosave.com/fetch",
                json={"url": clean_li_url},
                headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'},
                timeout=7
            )
            if fvs_r.status_code == 200:
                fvs_d = fvs_r.json()
                if fvs_d.get("status") == "success" and fvs_d.get("results"):
                    fvs_thumb = unpack_token_url(fvs_d.get("thumbnail") or "")
                    results = []
                    for m in fvs_d.get("results") or []:
                        raw_u = str(m.get("url") or "").strip()
                        if not raw_u:
                            continue
                        if raw_u.startswith("/"):
                            raw_u = "https://freevideosave.com" + raw_u
                        unpacked = unpack_token_url(raw_u)
                        final_u = unpacked if unpacked.startswith("http") else raw_u
                        itype = str(m.get("type") or "video").lower()
                        results.append({
                            "url": final_u,
                            "type": "photo" if itype in ("image", "photo") else "video",
                            "quality": str(m.get("quality") or "HD MP4"),
                            "format": "jpg" if itype in ("image", "photo") else "mp4",
                            "has_audio": itype not in ("image", "photo"),
                            "size": str(m.get("size") or "Direct Stream"),
                            "thumbnail": fvs_thumb
                        })
                    if results:
                        return {
                            "status": "success",
                            "title": str(fvs_d.get("title") or "LinkedIn Video")[:110],
                            "thumbnail": fvs_thumb,
                            "type": results[0]["type"],
                            "download": results[0]["url"],
                            "author": "LinkedIn Creator",
                            "duration": "",
                            "platform": "linkedin",
                            "results": results
                        }
        except Exception as e:
            logger.warning(f"LinkedIn FreeVideoSave fallback error: {e}")

        # Tier 3: yt-dlp built-in LinkedIn extractor
        try:
            ydl_opts = dict(self.ydl_opts_base)
            ydl_opts['http_headers'] = nav_headers
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(clean_li_url, download=False)
                if info:
                    parsed = self._parse_info(info, 'linkedin', clean_li_url)
                    if parsed and parsed.get('results'):
                        return parsed
        except Exception as e:
            logger.warning(f"LinkedIn yt-dlp error: {e}")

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
