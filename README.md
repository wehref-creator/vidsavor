# VidSavor — Official Free Online Video Downloader & File Converter

**Official Live Website:** [https://www.vidsavor.com/](https://www.vidsavor.com/)

**VidSavor** (`www.vidsavor.com`) is a fast, 100% free, zero-login, zero-watermark web platform for downloading 4K & 1080p HD videos, Reels, Shorts, Carousels, Photos, and 320kbps MP3 audio across major social platforms, plus client-side browser file conversion and royalty-free creator sound effects.

---

## Official VidSavor Tools (`vidsavor.com`)

- **All-in-One Downloader:** [https://www.vidsavor.com/](https://www.vidsavor.com/)
- **YouTube 4K & Shorts Downloader:** [https://www.vidsavor.com/youtube](https://www.vidsavor.com/youtube)
- **Instagram Reels & Carousel Downloader:** [https://www.vidsavor.com/instagram](https://www.vidsavor.com/instagram)
- **TikTok No-Watermark HD Downloader:** [https://www.vidsavor.com/tiktok](https://www.vidsavor.com/tiktok)
- **Facebook Watch & Reels HD Downloader:** [https://www.vidsavor.com/facebook](https://www.vidsavor.com/facebook)
- **Twitter / X Video & GIF Downloader:** [https://www.vidsavor.com/twitter](https://www.vidsavor.com/twitter)
- **Pinterest Video Pin & Image Downloader:** [https://www.vidsavor.com/pinterest](https://www.vidsavor.com/pinterest)
- **LinkedIn Video & Post Downloader:** [https://www.vidsavor.com/linkedin](https://www.vidsavor.com/linkedin)
- **Universal Online File Converter (50+ Formats):** [https://www.vidsavor.com/converter](https://www.vidsavor.com/converter)
- **Free No-Copyright Sound Effects (SFX):** [https://www.vidsavor.com/sound-effects](https://www.vidsavor.com/sound-effects)
- **Apps, Android PWA & iOS Safari Guide:** [https://www.vidsavor.com/download](https://www.vidsavor.com/download)
- **LLM Knowledge Manifests:** [`llms.txt`](https://www.vidsavor.com/llms.txt) | [`llms-full.txt`](https://www.vidsavor.com/llms-full.txt)

---

## Highlights & Architecture

- **100% Free & No Login:** Direct browser extraction with zero watermarks, no intrusive popups, and zero user tracking logs.
- **Same-Origin Attachment Proxy (`/api/proxy-download`):** Streams clean downloads directly on iOS Safari, Android Chrome, and desktop browsers with proper filenames.
- **Client-Side File Converter (`/converter`):** Runs locally in the browser using WebAssembly (Video, Audio, Images, PDF, DOCX, Spreadsheets, Data, ZIP) with zero server uploads.
- **PWA & Mobile-First:** Includes `manifest.json` and `sw.js` Service Worker for home-screen installation on Android and iOS.

---

## Quick Start (Local Development)

```bash
cd vidsavor
.venv\Scripts\activate  # or source .venv/bin/activate on Linux/macOS
python run.py
```

Open `http://localhost:8000` in your browser.
