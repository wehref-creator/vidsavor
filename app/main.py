import os
import re
import time
import json
import urllib.parse
import urllib.request
import logging
import requests
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, Query, Response
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.extractor import extractor, unpack_token_url

logger = logging.getLogger(__name__)

app = FastAPI(title="VidSavor API", description="Fast & HD Online Video Downloader API", version="2.0.0")

# Enable CORS for cross-domain or client integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")
PUBLIC_DIR = os.path.join(BASE_DIR, "public")

# Mount static files if static folder exists
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
if os.path.exists(PUBLIC_DIR):
    app.mount("/public", StaticFiles(directory=PUBLIC_DIR), name="public")

class FetchRequest(BaseModel):
    url: Optional[str] = None
    token: Optional[str] = None
    title: Optional[str] = "youtube_video"
    format: Optional[str] = "mp4"
    task_id: Optional[str] = None

@app.post("/fetch")
@app.post("/api/fetch")
@app.post("/api/index.py")
@app.post("/api")
async def fetch_media(request: Request, req: Optional[FetchRequest] = None):
    """Primary media extraction endpoint for VidSavor.com."""
    body_dict = {}
    try:
        body_dict = await request.json()
    except Exception:
        pass

    target_token = (req.token if req else None) or body_dict.get("token") or body_dict.get("task_id")
    target_url = (req.url if req else None) or body_dict.get("url")

    # If it's a resolve-youtube conversion request forwarded to /api/index.py
    if target_token or body_dict.get("task_id") or request.query_params.get("action") == "resolve" or "resolve" in str(request.url.path):
        return await resolve_youtube(
            request,
            token=target_token,
            title=body_dict.get("title", "youtube_video"),
            format=body_dict.get("format", "mp4"),
            task_id=body_dict.get("task_id"),
            url=target_url
        )

    if not target_url or not target_url.strip():
        return JSONResponse(
            status_code=200,
            content={"status": "error", "message": "Please paste a valid video or post link."}
        )
    
    result = extractor.extract(target_url.strip())
    return JSONResponse(status_code=200, content=result)

@app.api_route("/api/resolve-youtube", methods=["GET", "POST"])
@app.api_route("/resolve-youtube", methods=["GET", "POST"])
async def resolve_youtube(
    request: Request,
    token: Optional[str] = Query(None),
    title: Optional[str] = Query("youtube_video"),
    format: Optional[str] = Query("mp4"),
    url: Optional[str] = Query(None),
    task_id: Optional[str] = Query(None)
):
    """
    Resolves YouTube video streams into direct downloads using yt-dlp.
    """
    body_data = {}
    if request.method == "POST":
        try:
            body_data = await request.json()
        except Exception:
            try:
                form = await request.form()
                body_data = dict(form)
            except Exception:
                pass

    req_title = body_data.get("title") or request.query_params.get("title") or (title if isinstance(title, str) else "youtube_video")
    req_format = body_data.get("format") or request.query_params.get("format") or (format if isinstance(format, str) else "mp4")
    req_token = body_data.get("token") or body_data.get("url") or (token if isinstance(token, str) else "") or request.query_params.get("token") or request.query_params.get("url") or ""
    req_task_id = body_data.get("task_id") or request.query_params.get("task_id") or (task_id if isinstance(task_id, str) else "") or ""
    original_url = body_data.get("url") or (url if isinstance(url, str) else "") or request.query_params.get("url") or ""
    want_redirect = str(request.query_params.get("redirect") or "").lower() in ("1", "true")

    # Sanitize title and format
    clean_title = re.sub(r'[^a-zA-Z0-9_\-\s]', '', str(req_title or "youtube_video")).strip()
    clean_title = re.sub(r'\s+', '_', clean_title)[:60] or "youtube_video"
    clean_format = str(req_format or "mp4").lower().strip()
    if clean_format.startswith("ytmux:") or clean_format.startswith("savenow:"):
        clean_format = clean_format.split(":", 1)[1].strip()
    if isinstance(req_token, str) and (req_token.startswith("ytmux:") or req_token.startswith("savenow:")):
        tok_fmt = req_token.split(":", 1)[1].strip()
        if tok_fmt in ["360", "480", "720", "1080", "mp3", "m4a"]:
            clean_format = tok_fmt
    if clean_format not in ["mp4", "mp3", "m4a", "webm", "1080", "720", "480", "360", "2160", "1440"]:
        clean_format = "mp4"

    target_ext = "mp3" if clean_format in ["mp3", "m4a"] else "mp4"
    mux_fmt = clean_format if clean_format in ["360", "480", "720", "1080", "mp3", "m4a"] else "360"

    # Fast stateless poll if task_id is a progress URL
    if req_task_id and req_task_id.startswith("https://") and any(h in req_task_id.lower() for h in ("affadaffa.com", "loader.to", "savenow.to")):
        try:
            pr = requests.get(req_task_id, headers={"User-Agent": "Mozilla/5.0"}, timeout=6).json()
            if pr.get("download_url"):
                return JSONResponse({
                    "status": "success",
                    "download_url": pr["download_url"],
                    "filename": f"{clean_title}.{target_ext}"
                })
            pct_val = int(round(min(95, max(10, float(pr.get("progress") or 100) / 10.0))))
            return JSONResponse({"status": "pending", "task_id": req_task_id, "progress": pct_val})
        except Exception as pe:
            logger.warning(f"YouTube progress poll error: {pe}")
            return JSONResponse({"status": "pending", "task_id": req_task_id, "progress": 30})

    # Extract clean canonical YouTube watch URL
    yt_url = original_url or (req_token if ("youtube.com" in req_token or "youtu.be" in req_token) else "")
    if not yt_url and len(req_token) == 11 and not req_token.startswith(("savenow:", "ytmux:")):
        yt_url = f"https://www.youtube.com/watch?v={req_token}"

    m_yt = re.search(r'(?:v=|\/v\/|\/embed\/|\/shorts\/|\/live\/|youtu\.be\/)([a-zA-Z0-9_-]{11})', yt_url)
    if m_yt:
        yt_url = f"https://www.youtube.com/watch?v={m_yt.group(1)}"
    elif not yt_url.startswith("http"):
        if req_token and not req_token.startswith(("savenow:", "ytmux:")):
            yt_url = f"https://www.youtube.com/watch?v={req_token}"

    if not yt_url:
        return JSONResponse({"status": "error", "message": "Could not identify YouTube video URL"}, status_code=200)

    # Combined Video+Audio muxed resolver (returns direct attachment MP4 with audio)
    try:
        lr = requests.get(
            "https://loader.to/ajax/download.php",
            params={"format": mux_fmt, "url": yt_url},
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://loader.to/"},
            timeout=6,
        )
        if lr.status_code == 200:
            lj = lr.json()
            prog_url = lj.get("progress_url")
            if lj.get("download_url"):
                if want_redirect:
                    return RedirectResponse(lj["download_url"], status_code=302)
                return JSONResponse({"status": "success", "download_url": lj["download_url"], "filename": f"{clean_title}.{target_ext}"})
            if prog_url:
                import asyncio
                max_polls = 5 if want_redirect else 2
                for _ in range(max_polls):
                    await asyncio.sleep(1.2)
                    pr = requests.get(prog_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=5).json()
                    if pr.get("download_url"):
                        if want_redirect:
                            return RedirectResponse(pr["download_url"], status_code=302)
                        return JSONResponse({"status": "success", "download_url": pr["download_url"], "filename": f"{clean_title}.{target_ext}"})
                if not want_redirect:
                    return JSONResponse({"status": "pending", "task_id": prog_url, "progress": 25})
    except Exception as l_err:
        logger.warning(f"Combined YouTube resolver error: {l_err}")

    # Direct yt-dlp progressive stream fallback
    try:
        import yt_dlp
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'socket_timeout': 6,
            'format': 'best[ext=mp4]/best' if target_ext == 'mp4' else 'bestaudio/best',
            'extractor_args': {'youtube': {'player_client': ['ios', 'android', 'mweb']}}
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            yt_info = ydl.extract_info(yt_url, download=False)
            stream_url = yt_info.get('url')
            if not stream_url and yt_info.get('formats'):
                for f in reversed(yt_info['formats']):
                    if f.get('url') and (target_ext != 'mp4' or f.get('vcodec') != 'none'):
                        stream_url = f['url']
                        break
            if stream_url:
                proxy_link = f"/api/proxy-download?url={urllib.parse.quote(stream_url)}&filename={urllib.parse.quote(clean_title + '.' + target_ext)}"
                return JSONResponse({
                    "status": "success",
                    "download_url": proxy_link,
                    "filename": f"{clean_title}.{target_ext}"
                })
    except Exception as ydl_err:
        logger.warning(f"yt-dlp fallback error in resolve_youtube: {ydl_err}")

    return JSONResponse({
        "status": "error",
        "message": "Could not prepare YouTube stream. Please choose another quality or retry."
    }, status_code=200)

# =========================================================================
# CREATOR HUB: LIVE INFINITE SEARCH & FEED ENGINES
# =========================================================================

CACHED_CLIPS_DATA = []
CACHED_SOUNDS_DATA = []

def get_hub_clips():
    global CACHED_CLIPS_DATA
    if not CACHED_CLIPS_DATA:
        for p in [
            os.path.join(STATIC_DIR, "data", "clips.json"),
            os.path.join(BASE_DIR, "public", "data", "clips.json"),
            os.path.join(BASE_DIR, "static", "data", "clips.json")
        ]:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        CACHED_CLIPS_DATA = json.load(f)
                        break
                except Exception:
                    pass
    return CACHED_CLIPS_DATA

def get_hub_sounds():
    global CACHED_SOUNDS_DATA
    if not CACHED_SOUNDS_DATA:
        for p in [
            os.path.join(STATIC_DIR, "data", "sounds.json"),
            os.path.join(BASE_DIR, "public", "data", "sounds.json"),
            os.path.join(BASE_DIR, "static", "data", "sounds.json")
        ]:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        CACHED_SOUNDS_DATA = json.load(f)
                        break
                except Exception:
                    pass
    return CACHED_SOUNDS_DATA

def live_search_vlipsy_remote(query: str):
    if not query or len(query.strip()) < 2:
        return []
    enc = urllib.parse.quote(query.strip())
    url = f"https://vlipsy.com/search/clips?q={enc}"
    h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=5) as r:
            html = r.read().decode('utf-8', errors='ignore')
            clips = []
            seen = set()
            for m in re.finditer(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.DOTALL):
                chunk = m.group(1)
                if 'initialData' in chunk or 'media' in chunk:
                    try:
                        decoded = json.loads('"' + chunk + '"')
                        idx = decoded.find('"initialData"')
                        if idx != -1:
                            d_idx = decoded.find('"data":[', idx)
                            if d_idx != -1:
                                start = d_idx + 7
                                count = 0
                                end = start
                                for i in range(start, len(decoded)):
                                    if decoded[i] == '[': count += 1
                                    elif decoded[i] == ']':
                                        count -= 1
                                        if count == 0:
                                            end = i + 1
                                            break
                                items = json.loads(decoded[start:end])
                                for item in items:
                                    cid = item.get('id')
                                    if cid and cid not in seen:
                                        seen.add(cid)
                                        title = item.get('metadata', {}).get('title', '')
                                        videos = item.get('media', {}).get('videos', {})
                                        mp4_url = videos.get('480p', {}).get('url') or videos.get('360p', {}).get('url')
                                        images = item.get('media', {}).get('images', {})
                                        thumb_url = images.get('thumbnail', {}).get('url') or images.get('preview', {}).get('url')
                                        dur = round(float(item.get('duration', 3.0)), 1)
                                        tags = item.get('metadata', {}).get('tags', [])[:5]
                                        if title and mp4_url and thumb_url:
                                            clips.append({
                                                'id': cid,
                                                'title': title,
                                                'duration': dur,
                                                'mp4_url': mp4_url,
                                                'thumb_url': thumb_url,
                                                'tags': tags,
                                                'category': 'search'
                                            })
                    except Exception:
                        pass
            return clips
    except Exception:
        return []

def live_search_myinstants_remote(query: str, page: int = 1):
    if not query or len(query.strip()) < 2:
        return []
    enc = urllib.parse.quote(query.strip())
    url = f"https://www.myinstants.com/search/?name={enc}&page={page}"
    h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=5) as r:
            html = r.read().decode('utf-8', errors='ignore')
            matches = re.findall(r"play\('([^']+\.mp3)'[^)]*\)", html)
            names = re.findall(r'class="instant-link link-secondary"[^>]*>(.*?)</a>', html)
            sounds = []
            for m, n in zip(matches, names):
                clean_name = n.strip()
                sid = m.split('/')[-1].replace('.mp3', '')
                mp3_url = "https://www.myinstants.com" + m if not m.startswith("http") else m
                sounds.append({
                    "id": sid,
                    "title": clean_name,
                    "mp3_url": mp3_url,
                    "is_local": False
                })
            return sounds
    except Exception:
        return []

def live_trending_myinstants_remote(country: str = "in", page: int = 1):
    url = f"https://www.myinstants.com/en/index/{country}/?page={page}"
    h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    try:
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=5) as r:
            html = r.read().decode('utf-8', errors='ignore')
            matches = re.findall(r"play\('([^']+\.mp3)'[^)]*\)", html)
            names = re.findall(r'class="instant-link link-secondary"[^>]*>(.*?)</a>', html)
            sounds = []
            for m, n in zip(matches, names):
                clean_name = n.strip()
                sid = m.split('/')[-1].replace('.mp3', '')
                mp3_url = "https://www.myinstants.com" + m if not m.startswith("http") else m
                sounds.append({
                    "id": sid,
                    "title": clean_name,
                    "mp3_url": mp3_url,
                    "is_local": False
                })
            return sounds
    except Exception:
        return []

@app.get("/api/clips/search")
def api_clips_search(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query("all"),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100)
):
    """
    Infinite searchable stream of viral meme video clips from Vlipsy.
    Supports instant local filtering and dynamic remote query fallback.
    """
    query = q.lower().strip() if isinstance(q, str) else ""
    cat = category.lower().strip() if isinstance(category, str) else "all"
    p = page if isinstance(page, int) and page >= 1 else 1
    l = limit if isinstance(limit, int) and limit >= 1 else 24
    clips = get_hub_clips()
    filtered = []
    
    if query:
        for c in clips:
            title = (c.get('title') or '').lower()
            tags = " ".join(c.get('tags') or []).lower()
            if query in title or query in tags:
                filtered.append(c)
        if len(filtered) < l or p > 2:
            remote_clips = live_search_vlipsy_remote(query)
            seen_ids = {c['id'] for c in filtered}
            for rc in remote_clips:
                if rc['id'] not in seen_ids:
                    filtered.append(rc)
                    seen_ids.add(rc['id'])
    elif cat != "all":
        for c in clips:
            c_cat = (c.get('category') or '').lower()
            c_tags = " ".join(c.get('tags') or []).lower()
            c_title = (c.get('title') or '').lower()
            if cat in c_cat or cat in c_tags or cat in c_title:
                filtered.append(c)
        if not filtered:
            filtered = clips
    else:
        filtered = clips

    total = len(filtered)
    start = (p - 1) * l
    end = start + l
    page_clips = filtered[start:end]

    return JSONResponse({
        "status": "ok",
        "total": total,
        "page": p,
        "limit": l,
        "has_more": end < total or (bool(query) and len(page_clips) == l),
        "clips": page_clips
    })

@app.get("/api/meme-sounds/search")
def api_meme_sounds_search(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query("all"),
    page: int = Query(1, ge=1),
    limit: int = Query(36, ge=1, le=100)
):
    """
    Infinite searchable stream of viral meme soundboard buttons from Myinstants/Memeinstants.
    Supports real-time search, category sorting, and infinite pagination.
    """
    query = q.lower().strip() if isinstance(q, str) else ""
    cat = category.lower().strip() if isinstance(category, str) else "all"
    p = page if isinstance(page, int) and page >= 1 else 1
    l = limit if isinstance(limit, int) and limit >= 1 else 36
    sounds = get_hub_sounds()
    filtered = []

    if query:
        for s in sounds:
            title = (s.get('title') or '').lower()
            if query in title:
                filtered.append(s)
        if len(filtered) < l or p > (len(filtered) // l if len(filtered) > l else 1):
            remote_sounds = live_search_myinstants_remote(query, page=p)
            seen_ids = {s.get('id') or s['title'] for s in filtered}
            for rs in remote_sounds:
                sid = rs.get('id') or rs['title']
                if sid not in seen_ids:
                    filtered.append(rs)
                    seen_ids.add(sid)
    elif cat == "indian":
        for s in sounds:
            t = (s.get('title') or '').lower()
            if any(k in t for k in ['aayein', 'babu', 'hera', 'pheri', 'paisa', 'modi', 'carry', 'rahul', 'gandhi', 'baap', 'dhoti', 'chup', 'kya', 'hai', 'jalwa', 'cheating', 'yaar', 'dil', 'bhai', 'hindi', 'india']):
                filtered.append(s)
        if not filtered:
            filtered = sounds
    else:
        filtered = sounds

    total = len(filtered)
    start = (p - 1) * l
    end = start + l
    page_sounds = filtered[start:end]

    # If endless scroll reaches beyond local cache, fetch next page from remote trending feed
    if not page_sounds and p > 1:
        country = "in" if cat == "indian" else "us"
        page_sounds = live_trending_myinstants_remote(country=country, page=p)

    return JSONResponse({
        "status": "ok",
        "total": total,
        "page": p,
        "limit": l,
        "has_more": True,
        "sounds": page_sounds
    })

@app.api_route("/api/index.py", methods=["GET", "POST", "HEAD"])
async def index_py_dispatcher(
    request: Request,
    url: Optional[str] = Query(None),
    token: Optional[str] = Query(None),
    task_id: Optional[str] = Query(None),
    filename: Optional[str] = Query("video.mp4")
):
    body_dict = {}
    if request.method == "POST":
        try:
            body_dict = await request.json()
        except Exception:
            pass
    req_token = token or body_dict.get("token")
    req_task_id = task_id or body_dict.get("task_id")
    req_url = url or body_dict.get("url")

    if req_task_id or req_token or request.query_params.get("action") == "resolve" or "resolve" in str(request.url.path):
        return await resolve_youtube(
            request,
            token=req_token,
            url=req_url,
            task_id=req_task_id,
            title=body_dict.get("title", "youtube_video"),
            format=body_dict.get("format", "mp4")
        )
    endpoint = request.query_params.get("endpoint") or ""
    matched_path = request.headers.get("x-matched-path") or request.headers.get("x-vercel-matched-path") or ""

    if endpoint == "clips_search" or "clips/search" in matched_path or "clips" in matched_path:
        try: p_val = int(request.query_params.get("page", 1))
        except Exception: p_val = 1
        try: l_val = int(request.query_params.get("limit", 24))
        except Exception: l_val = 24
        return api_clips_search(q=request.query_params.get("q"), category=request.query_params.get("category", "all"), page=p_val, limit=l_val)

    if endpoint == "sounds_search" or "meme-sounds/search" in matched_path or "meme-sounds" in matched_path:
        try: p_val = int(request.query_params.get("page", 1))
        except Exception: p_val = 1
        try: l_val = int(request.query_params.get("limit", 36))
        except Exception: l_val = 36
        return api_meme_sounds_search(q=request.query_params.get("q"), category=request.query_params.get("category", "all"), page=p_val, limit=l_val)

    if req_url and request.method == "POST":
        return await fetch_media(request)
    if req_url:
        return await proxy_download(request, url=req_url, filename=filename)
    return JSONResponse({"status": "ok", "service": "VidSavor Multi-Platform Engine v2.0"})

@app.api_route("/api/proxy-download", methods=["GET", "HEAD"])
@app.api_route("/proxy-download", methods=["GET", "HEAD"])
async def proxy_download(
    request: Request,
    url: Optional[str] = Query(None),
    filename: Optional[str] = Query("video.mp4"),
    referer: Optional[str] = Query(None)
):
    """
    High-performance binary streaming proxy that forces direct attachment download
    to the user's local disk with zero page redirection.
    """
    target_url = url or request.query_params.get("url")
    if not target_url or not target_url.strip():
        # If called without url parameter, return service status
        return JSONResponse({"status": "ok", "service": "VidSavor Download Proxy Engine v2.0"})

    target_url = unpack_token_url(target_url)

    raw_filename = filename or request.query_params.get("filename") or request.query_params.get("title") or "vidsavor_video.mp4"
    clean_filename = urllib.parse.unquote(raw_filename).replace('"', '').replace('\r', '').replace('\n', '').strip()
    if not clean_filename:
        clean_filename = "vidsavor_video.mp4"

    client_ref = referer or request.query_params.get("referer") or ""

    try:
        # Clean and unquote nested target_url
        while '%25' in target_url or '%3A' in target_url or '%3a' in target_url:
            target_url = urllib.parse.unquote(target_url)

        if "url=" in target_url:
            try:
                u_m = re.search(r'[?&]url=([^&]+)', target_url)
                if u_m:
                    inner_u = u_m.group(1)
                    while '%25' in inner_u or '%3A' in inner_u or '%3a' in inner_u:
                        inner_u = urllib.parse.unquote(inner_u)
                    target_url = inner_u
            except Exception:
                pass

        if "googlevideo.com" in target_url and "title=" not in target_url:
            target_url += ("&" if "?" in target_url else "?") + f"title={urllib.parse.quote(clean_filename)}"

        parsed = urllib.parse.urlparse(target_url)
        domain = (parsed.netloc or "").lower()

        client_range = request.headers.get("range")
        base_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Encoding': 'identity',
            'Sec-Fetch-Dest': 'video',
            'Sec-Fetch-Mode': 'no-cors',
            'Sec-Fetch-Site': 'cross-site'
        }
        if client_range:
            base_headers['Range'] = client_range

        # Build list of candidate header strategies for strict platform CDNs (TikTok, Instagram, YouTube)
        candidate_headers = []
        if any(k in domain for k in ["tiktok", "byteoversea", "ibytedtos", "musical.ly"]):
            if client_ref and "tiktok.com" in client_ref:
                candidate_headers.append({**base_headers, 'Referer': client_ref})
            candidate_headers.append({**base_headers, 'Referer': 'https://www.tiktok.com/'})
            candidate_headers.append(base_headers)
        elif any(k in domain for k in ["instagram", "cdninstagram"]):
            if client_ref and "instagram.com" in client_ref:
                candidate_headers.append({**base_headers, 'Referer': client_ref})
            candidate_headers.append({**base_headers, 'Referer': 'https://www.instagram.com/'})
            candidate_headers.append(base_headers)
        elif any(k in domain for k in ["googlevideo", "youtube", "ytimg"]):
            candidate_headers.append({**base_headers, 'Referer': 'https://www.youtube.com/'})
            candidate_headers.append(base_headers)
        else:
            if client_ref:
                candidate_headers.append({**base_headers, 'Referer': client_ref})
            candidate_headers.append(base_headers)

        req = None
        for h in candidate_headers:
            try:
                r = requests.get(target_url, headers=h, stream=True, timeout=25)
                if r.status_code in (200, 206):
                    req = r
                    break
            except Exception as conn_err:
                logger.warning(f"Connection attempt failed: {conn_err}")

        # Fallback to yt-dlp urlopen if direct requests were blocked by CDN
        ydl_stream = None
        if req is None or req.status_code not in (200, 206):
            try:
                import yt_dlp
                ydl = yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True})
                ydl_res = ydl.urlopen(target_url)
                code = getattr(ydl_res, 'status', getattr(ydl_res, 'code', 200))
                if code in (200, 206):
                    ydl_stream = ydl_res
            except Exception as ydl_err:
                logger.warning(f"yt-dlp proxy fallback error: {ydl_err}")

        # If neither engine could acquire stream, return clean error response
        if req is None and ydl_stream is None:
            logger.warning(f"All proxy attempts failed for {target_url}")
            return JSONResponse(
                {
                    "status": "error",
                    "message": "Source video stream could not be loaded or has expired. Please choose another quality."
                },
                status_code=400
            )

        # Determine accurate Content-Type and Length
        content_type = None
        content_length = None
        if req is not None:
            content_type = req.headers.get("Content-Type")
            content_length = req.headers.get("Content-Length")
        elif ydl_stream is not None:
            content_type = ydl_stream.headers.get("Content-Type")
            content_length = ydl_stream.headers.get("Content-Length")

        if not content_type or "text/html" in content_type:
            if clean_filename.endswith((".mp3", ".m4a")):
                content_type = "audio/mpeg"
            elif clean_filename.endswith((".jpg", ".jpeg")):
                content_type = "image/jpeg"
            elif clean_filename.endswith(".png"):
                content_type = "image/png"
            elif clean_filename.endswith(".webp"):
                content_type = "image/webp"
            else:
                content_type = "video/mp4"

        # Ensure filename has an appropriate extension if none provided
        if "." not in clean_filename:
            if "audio" in content_type:
                clean_filename += ".mp3"
            elif "image" in content_type:
                clean_filename += ".jpg"
            else:
                clean_filename += ".mp4"

        # CRITICAL HEADERS TO FORCE BROWSER ATTACHMENT DOWNLOAD DIRECTLY IN-PAGE
        resp_headers = {
            "Content-Disposition": f'attachment; filename="{clean_filename}"',
            "Content-Type": content_type,
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Expose-Headers": "Content-Disposition, Content-Length",
            "Cache-Control": "public, max-age=3600"
        }
        if content_length:
            resp_headers["Content-Length"] = str(content_length)

        # Handle HEAD requests immediately without streaming body
        if request.method == "HEAD":
            if req is not None:
                req.close()
            if ydl_stream is not None:
                try:
                    ydl_stream.close()
                except Exception:
                    pass
            return Response(status_code=200, headers=resp_headers)

        def iter_stream():
            try:
                if req is not None:
                    for chunk in req.iter_content(chunk_size=131072): # 128KB chunks
                        if chunk:
                            yield chunk
                elif ydl_stream is not None:
                    while True:
                        chunk = ydl_stream.read(131072)
                        if not chunk:
                            break
                        yield chunk
            except Exception as stream_err:
                logger.error(f"Streaming error: {stream_err}")
            finally:
                if req is not None:
                    req.close()
                if ydl_stream is not None:
                    try:
                        ydl_stream.close()
                    except Exception:
                        pass

        return StreamingResponse(iter_stream(), media_type=content_type, headers=resp_headers)

    except Exception as e:
        logger.error(f"Proxy download exception: {e}")
        return JSONResponse({"status": "error", "message": f"Download proxy failed: {str(e)}"}, status_code=500)

@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "VidSavor Core API v2.0"}

# Page Routes for SEO and Multi-Platform Support
def get_page_path(filename: str):
    root_file = os.path.join(BASE_DIR, filename)
    if os.path.exists(root_file) and os.path.isfile(root_file):
        return root_file
    static_file = os.path.join(STATIC_DIR, filename)
    if os.path.exists(static_file) and os.path.isfile(static_file):
        return static_file
    return None

def serve_html_file(filename: str):
    path = get_page_path(filename)
    if path and os.path.exists(path):
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                with open(path, "r", encoding=enc, errors="replace") as f:
                    return HTMLResponse(content=f.read(), status_code=200)
            except Exception:
                continue
    p_404 = os.path.join(BASE_DIR, "404.html")
    if os.path.exists(p_404):
        with open(p_404, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=404)
    return HTMLResponse(content="<h1>404 Not Found</h1>", status_code=404)

@app.get("/", response_class=HTMLResponse)
async def serve_home():
    return serve_html_file("index.html")

@app.get("/instagram", response_class=HTMLResponse)
@app.get("/instagram/", response_class=HTMLResponse)
@app.get("/reels", response_class=HTMLResponse)
@app.get("/reels/", response_class=HTMLResponse)
async def serve_instagram():
    return serve_html_file("instagram.html")

@app.get("/youtube", response_class=HTMLResponse)
@app.get("/youtube/", response_class=HTMLResponse)
async def serve_youtube():
    return serve_html_file("youtube.html")

@app.get("/tiktok", response_class=HTMLResponse)
@app.get("/tiktok/", response_class=HTMLResponse)
async def serve_tiktok():
    return serve_html_file("tiktok.html")

@app.get("/facebook", response_class=HTMLResponse)
@app.get("/facebook/", response_class=HTMLResponse)
async def serve_facebook():
    return serve_html_file("facebook.html")

@app.get("/twitter", response_class=HTMLResponse)
@app.get("/twitter/", response_class=HTMLResponse)
async def serve_twitter():
    return serve_html_file("twitter.html")

@app.get("/pinterest", response_class=HTMLResponse)
@app.get("/pinterest/", response_class=HTMLResponse)
async def serve_pinterest():
    return serve_html_file("pinterest.html")

@app.get("/download", response_class=HTMLResponse)
@app.get("/download/", response_class=HTMLResponse)
@app.get("/download.html", response_class=HTMLResponse)
async def serve_download():
    return serve_html_file("download.html")

@app.get("/downloads/{filename:path}")
@app.get("/static/downloads/{filename:path}")
async def serve_download_file(filename: str):
    for folder in [
        os.path.join(BASE_DIR, "downloads"),
        os.path.join(STATIC_DIR, "downloads"),
        os.path.join(BASE_DIR, "static", "downloads")
    ]:
        filepath = os.path.join(folder, filename)
        if os.path.exists(filepath) and os.path.isfile(filepath):
            return FileResponse(
                path=filepath,
                filename=filename,
                media_type="application/octet-stream",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'}
            )
    raise HTTPException(status_code=404, detail="Requested file not found")

@app.get("/about-us", response_class=HTMLResponse)
@app.get("/about-us/", response_class=HTMLResponse)
@app.get("/about", response_class=HTMLResponse)
async def serve_about():
    return serve_html_file("about-us.html")

@app.get("/faq", response_class=HTMLResponse)
@app.get("/faq/", response_class=HTMLResponse)
@app.get("/help", response_class=HTMLResponse)
async def serve_faq():
    return serve_html_file("faq.html")

@app.get("/contact-us", response_class=HTMLResponse)
@app.get("/contact-us/", response_class=HTMLResponse)
@app.get("/contact", response_class=HTMLResponse)
async def serve_contact():
    return serve_html_file("contact-us.html")

@app.get("/blog", response_class=HTMLResponse)
@app.get("/blog/", response_class=HTMLResponse)
async def serve_blog():
    return serve_html_file("blog.html")

@app.get("/dmca-policy", response_class=HTMLResponse)
@app.get("/dmca-policy/", response_class=HTMLResponse)
@app.get("/dmca", response_class=HTMLResponse)
async def serve_dmca():
    return serve_html_file("dmca-policy.html")

@app.get("/privacy-policy", response_class=HTMLResponse)
@app.get("/privacy-policy/", response_class=HTMLResponse)
@app.get("/privacy", response_class=HTMLResponse)
async def serve_privacy():
    return serve_html_file("privacy-policy.html")

@app.get("/terms-of-service", response_class=HTMLResponse)
@app.get("/terms-of-service/", response_class=HTMLResponse)
@app.get("/terms", response_class=HTMLResponse)
async def serve_terms():
    return serve_html_file("terms-of-service.html")

@app.get("/audio", response_class=HTMLResponse)
@app.get("/audio/", response_class=HTMLResponse)
async def serve_audio():
    return serve_html_file("audio.html")

@app.get("/photo", response_class=HTMLResponse)
@app.get("/photo/", response_class=HTMLResponse)
async def serve_photo():
    return serve_html_file("photo.html")

@app.get("/sound-effects", response_class=HTMLResponse)
@app.get("/sound-effects/", response_class=HTMLResponse)
async def serve_sound_effects():
    return serve_html_file("sound-effects.html")

@app.get("/meme-sounds", response_class=HTMLResponse)
@app.get("/meme-sounds/", response_class=HTMLResponse)
async def serve_meme_sounds():
    return serve_html_file("meme-sounds.html")

@app.get("/meme-clips", response_class=HTMLResponse)
@app.get("/meme-clips/", response_class=HTMLResponse)
async def serve_meme_clips():
    return serve_html_file("meme-clips.html")

@app.get("/robots.txt")
def serve_robots():
    for f in [os.path.join(PUBLIC_DIR, "robots.txt"), os.path.join(STATIC_DIR, "robots.txt"), os.path.join(BASE_DIR, "robots.txt")]:
        if os.path.exists(f):
            with open(f, "r", encoding="utf-8") as fp:
                return Response(content=fp.read(), media_type="text/plain; charset=utf-8")
    return Response(content="User-agent: *\nAllow: /\nSitemap: https://www.vidsavor.com/sitemap.xml", media_type="text/plain; charset=utf-8")

@app.get("/sitemap.xml")
def serve_sitemap():
    for f in [os.path.join(PUBLIC_DIR, "sitemap.xml"), os.path.join(STATIC_DIR, "sitemap.xml"), os.path.join(BASE_DIR, "sitemap.xml")]:
        if os.path.exists(f):
            with open(f, "r", encoding="utf-8") as fp:
                return Response(content=fp.read(), media_type="application/xml; charset=utf-8")
    return Response(content='<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>', media_type="application/xml; charset=utf-8")

@app.get("/manifest.json")
def serve_manifest():
    for f in [os.path.join(PUBLIC_DIR, "manifest.json"), os.path.join(STATIC_DIR, "manifest.json"), os.path.join(BASE_DIR, "manifest.json")]:
        if os.path.exists(f):
            with open(f, "r", encoding="utf-8") as fp:
                return Response(content=fp.read(), media_type="application/manifest+json; charset=utf-8")
    return Response(content="{}", media_type="application/manifest+json; charset=utf-8")

@app.get("/favicon.ico")
def serve_favicon():
    for f in [os.path.join(PUBLIC_DIR, "favicon.ico"), os.path.join(STATIC_DIR, "assets", "favicon.ico"), os.path.join(BASE_DIR, "favicon.ico")]:
        if os.path.exists(f):
            return FileResponse(f, media_type="image/x-icon")
    raise HTTPException(status_code=404)

# UNIVERSAL CATCH-ALL ROUTE FOR GET AND POST (Zero 405 Method Not Allowed)

@app.api_route("/{catch_all:path}", methods=["GET", "POST", "HEAD"])
async def universal_catch_all(catch_all: str, request: Request):
    # Intercept any proxy download requests that fall through
    if "proxy-download" in catch_all or "proxy" in catch_all or request.query_params.get("url"):
        target_url = request.query_params.get("url")
        if target_url:
            return await proxy_download(request, url=target_url, filename=request.query_params.get("filename", "vidsavor_video.mp4"))

    if request.method == "POST":
        try:
            data = await request.json()
            target_url = data.get("url")
            if target_url and target_url.strip():
                result = extractor.extract(target_url.strip())
                return JSONResponse(status_code=200, content=result)
        except Exception:
            pass
        return JSONResponse(status_code=200, content={"status": "error", "message": "Please provide a valid media link."})

    # Direct static file check FIRST (e.g. robots.txt, sitemap.xml, favicon.png, sw.js, images)
    clean_path = catch_all.strip("/")
    if any(clean_path.endswith(ext) for ext in [".txt", ".xml", ".json", ".ico", ".png", ".svg", ".js", ".jpg", ".jpeg", ".webp", ".zip"]):
        for folder in [PUBLIC_DIR, STATIC_DIR, os.path.join(STATIC_DIR, "assets"), BASE_DIR]:
            candidate = os.path.join(folder, clean_path)
            if os.path.exists(candidate) and os.path.isfile(candidate):
                media_type = "text/plain"
                if clean_path.endswith(".xml"): media_type = "application/xml"
                elif clean_path.endswith(".json"): media_type = "application/json"
                elif clean_path.endswith(".png"): media_type = "image/png"
                elif clean_path.endswith(".jpg") or clean_path.endswith(".jpeg"): media_type = "image/jpeg"
                elif clean_path.endswith(".svg"): media_type = "image/svg+xml"
                elif clean_path.endswith(".ico"): media_type = "image/x-icon"
                elif clean_path.endswith(".js"): media_type = "application/javascript"
                elif clean_path.endswith(".zip"): media_type = "application/zip"
                return FileResponse(candidate, media_type=media_type)

    # If GET request: check if matches static page (HTML files should always render in browser)
    clean = clean_path.replace(".html", "")
    target = f"{clean}.html"
    for folder in [BASE_DIR, STATIC_DIR]:
        candidate = os.path.join(folder, target)
        if os.path.exists(candidate) and os.path.isfile(candidate):
            return serve_html_file(target)

    # If GET request: check if it's an explicit downloadable package in downloads/
    if catch_all.startswith("downloads/") or catch_all.startswith("static/downloads/"):
        for folder in [BASE_DIR, STATIC_DIR]:
            direct_file = os.path.join(folder, catch_all)
            if os.path.exists(direct_file) and os.path.isfile(direct_file):
                filename = os.path.basename(direct_file)
                if filename.endswith(".html"):
                    return serve_html_file(filename)
                return FileResponse(
                    path=direct_file,
                    filename=filename,
                    media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'}
                )

    # Default fallback to real HTTP 404 for non-existent pages (eliminates Soft 404 penalty)
    p_404 = os.path.join(BASE_DIR, "404.html")
    if os.path.exists(p_404):
        with open(p_404, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=404)
    return HTMLResponse(content="<h1>404 Not Found</h1>", status_code=404)
