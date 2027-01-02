(() => {
    'use strict';

    // ------------------------------------------------------------------
    // 1. Format Catalog & Compatibility Matrix
    // ------------------------------------------------------------------
    const AUDIO_TARGETS = ['aac', 'aiff', 'flac', 'm4a', 'mp3', 'ogg', 'opus', 'wav', 'wma'];
    const VIDEO_TARGETS = ['mp4', 'webm', 'mov', 'mkv', 'avi', 'flv', 'gif'];
    const IMAGE_TARGETS = ['png', 'jpg', 'webp', 'gif', 'bmp', 'ico'];
    const DOC_TARGETS = ['pdf', 'html', 'md', 'txt'];
    const DATA_TARGETS = ['xlsx', 'csv', 'tsv', 'json', 'xml', 'yaml', 'html', 'md', 'txt', 'pdf'];

    const FORMAT_CATEGORIES = {
        image: ['png', 'jpg', 'jpeg', 'webp', 'bmp', 'ico', 'gif', 'svg', 'avif'],
        audio: ['mp3', 'wav', 'm4a', 'ogg', 'aac', 'flac', 'aiff', 'wma', 'opus'],
        video: ['mp4', 'webm', 'mov', 'mkv', 'avi', 'm4v', 'flv'],
        document: ['pdf', 'docx', 'md', 'html', 'txt'],
        spreadsheet: ['xlsx', 'xls', 'ods', 'csv', 'tsv'],
        data: ['json', 'csv', 'tsv', 'xml', 'yaml', 'yml', 'md', 'html'],
        archive: ['zip']
    };

    const TARGET_MATRIX = {
        png: ['jpg', 'webp', 'gif', 'bmp', 'ico', 'pdf', 'zip'],
        jpg: ['png', 'webp', 'gif', 'bmp', 'ico', 'pdf', 'zip'],
        jpeg: ['png', 'webp', 'gif', 'bmp', 'ico', 'pdf', 'zip'],
        webp: ['png', 'jpg', 'gif', 'bmp', 'ico', 'pdf', 'zip'],
        bmp: ['png', 'jpg', 'webp', 'gif', 'ico', 'pdf', 'zip'],
        ico: ['png', 'jpg', 'webp', 'bmp', 'zip'],
        gif: ['png', 'jpg', 'webp', 'bmp', 'mp4', 'webm', 'mov', 'pdf', 'zip'],
        svg: ['png', 'jpg', 'webp', 'bmp', 'ico', 'pdf', 'zip'],
        avif: ['png', 'jpg', 'webp', 'bmp', 'pdf', 'zip'],

        mp3: [...AUDIO_TARGETS, 'mp4', 'webm', 'mov', 'zip'],
        wav: [...AUDIO_TARGETS, 'mp4', 'webm', 'mov', 'zip'],
        m4a: [...AUDIO_TARGETS, 'mp4', 'webm', 'mov', 'zip'],
        ogg: [...AUDIO_TARGETS, 'mp4', 'webm', 'zip'],
        aac: [...AUDIO_TARGETS, 'mp4', 'webm', 'zip'],
        flac: [...AUDIO_TARGETS, 'mp4', 'webm', 'zip'],
        aiff: [...AUDIO_TARGETS, 'mp4', 'webm', 'zip'],
        wma: [...AUDIO_TARGETS, 'mp4', 'webm', 'zip'],
        opus: [...AUDIO_TARGETS, 'mp4', 'webm', 'zip'],

        mp4: ['mp3', 'gif', 'webm', 'mov', 'mkv', 'avi', 'wav', 'm4a', 'aac', 'ogg', 'flac', 'opus', 'png', 'jpg', 'webp', 'zip'],
        webm: ['mp4', 'mp3', 'gif', 'mov', 'mkv', 'avi', 'wav', 'ogg', 'opus', 'png', 'jpg', 'webp', 'zip'],
        mov: ['mp4', 'mp3', 'gif', 'webm', 'mkv', 'avi', 'wav', 'm4a', 'aac', 'png', 'jpg', 'webp', 'zip'],
        mkv: ['mp4', 'mp3', 'gif', 'webm', 'mov', 'avi', 'wav', 'flac', 'opus', 'png', 'jpg', 'webp', 'zip'],
        avi: ['mp4', 'mp3', 'gif', 'webm', 'mov', 'mkv', 'wav', 'png', 'jpg', 'webp', 'zip'],
        m4v: ['mp4', 'mp3', 'gif', 'webm', 'mov', 'mkv', 'wav', 'm4a', 'png', 'jpg', 'webp', 'zip'],
        flv: ['mp4', 'mp3', 'gif', 'webm', 'mov', 'avi', 'wav', 'png', 'jpg', 'webp', 'zip'],

        pdf: ['png', 'jpg', 'webp', 'txt', 'zip'],
        docx: [...DOC_TARGETS, 'zip'],
        md: [...DOC_TARGETS, 'zip'],
        html: [...DOC_TARGETS, 'csv', 'json', 'zip'],
        txt: [...DOC_TARGETS, 'zip'],

        xlsx: DATA_TARGETS.concat(['zip']),
        xls: DATA_TARGETS.concat(['zip']),
        ods: DATA_TARGETS.concat(['zip']),
        csv: DATA_TARGETS.concat(['zip']),
        tsv: DATA_TARGETS.concat(['zip']),
        json: DATA_TARGETS.concat(['zip']),
        xml: ['json', 'csv', 'yaml', 'txt', 'zip'],
        yaml: ['json', 'csv', 'xml', 'txt', 'zip'],
        yml: ['json', 'csv', 'xml', 'txt', 'zip'],
        zip: ['extract']
    };

    const PICKER_CATEGORIES = [
        { id: 'Audio', label: 'Audio', formats: ['aac', 'aiff', 'flac', 'm4a', 'mp3', 'ogg', 'opus', 'wav', 'wma'] },
        { id: 'Video', label: 'Video', formats: ['mp4', 'webm', 'mov', 'mkv', 'avi', 'flv', 'gif'] },
        { id: 'Image', label: 'Image', formats: ['png', 'jpg', 'webp', 'bmp', 'ico', 'gif', 'svg'] },
        { id: 'Document', label: 'Document', formats: ['pdf', 'docx', 'html', 'md', 'txt'] },
        { id: 'Spreadsheet', label: 'Spreadsheet', formats: ['xlsx', 'csv', 'tsv'] },
        { id: 'Data', label: 'Data', formats: ['json', 'xml', 'yaml'] },
        { id: 'Archive', label: 'Other', formats: ['zip', 'extract'] }
    ];

    const POPULAR_CATALOG = [
        { ext: 'MP4', cat: 'Video', desc: 'Convert MP4 to MP3 audio, animated GIF, WebM, MOV, or MKV.', pairs: [['mp4', 'mp3'], ['mp4', 'gif'], ['mp4', 'webm']] },
        { ext: 'MP3', cat: 'Audio', desc: 'Convert MP3 to uncompressed WAV or WebM, or extract audio from video.', pairs: [['mp3', 'wav'], ['wav', 'mp3'], ['m4a', 'mp3']] },
        { ext: 'PNG / JPG', cat: 'Image', desc: 'Lossless & fast image conversion with EXIF stripping and resize controls.', pairs: [['png', 'jpg'], ['jpg', 'webp'], ['webp', 'png']] },
        { ext: 'PDF', cat: 'Document', desc: 'Turn PDF pages into PNG/JPG/TXT, merge PDFs, or convert images & DOCX to PDF.', pairs: [['pdf', 'png'], ['jpg', 'pdf'], ['docx', 'pdf']] },
        { ext: 'DOCX / MD', cat: 'Document', desc: 'Convert Word DOCX and Markdown into clean HTML, TXT, Markdown, or PDF.', pairs: [['docx', 'html'], ['docx', 'txt'], ['md', 'html']] },
        { ext: 'XLSX / CSV', cat: 'Spreadsheet', desc: 'Convert Excel spreadsheets, CSV, TSV, JSON, XML, YAML & HTML tables.', pairs: [['xlsx', 'csv'], ['csv', 'json'], ['json', 'xlsx']] },
        { ext: 'JSON / YAML', cat: 'Data', desc: 'Bidirectional developer data conversion between JSON, CSV, XML, and YAML.', pairs: [['json', 'csv'], ['json', 'yaml'], ['yaml', 'json']] },
        { ext: 'ZIP', cat: 'Archive', desc: 'Pack multiple files into a ZIP archive or extract ZIP files in-browser.', pairs: [['zip', 'extract'], ['png', 'zip'], ['pdf', 'zip']] }
    ];

    // Lazy CDN Loader Registry
    const CDN_URLS = {
        jszip: 'https://cdn.jsdelivr.net/npm/jszip@3.10.1/dist/jszip.min.js',
        xlsx: 'https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js',
        mammoth: 'https://cdn.jsdelivr.net/npm/mammoth@1.8.0/mammoth.browser.min.js',
        pdflib: 'https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.min.js',
        lamejs: 'https://cdn.jsdelivr.net/npm/lamejs@1.2.1/lame.min.js',
        pdfjs: 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js',
        pdfjsWorker: 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js',
        ffmpeg: 'https://cdn.jsdelivr.net/npm/@ffmpeg/ffmpeg@0.12.10/dist/umd/ffmpeg.js',
        ffmpegWorker: 'https://cdn.jsdelivr.net/npm/@ffmpeg/ffmpeg@0.12.10/dist/umd/814.ffmpeg.js',
        ffmpegCore: 'https://cdn.jsdelivr.net/npm/@ffmpeg/core@0.12.6/dist/esm/ffmpeg-core.js',
        ffmpegWasm: 'https://cdn.jsdelivr.net/npm/@ffmpeg/core@0.12.6/dist/esm/ffmpeg-core.wasm'
    };

    const loadedScripts = {};
    function loadScript(key) {
        if (loadedScripts[key]) return loadedScripts[key];
        loadedScripts[key] = new Promise((resolve, reject) => {
            const s = document.createElement('script');
            s.src = CDN_URLS[key];
            s.async = true;
            s.onload = () => resolve();
            s.onerror = () => {
                delete loadedScripts[key];
                reject(new Error(`Failed to load ${key} engine from CDN.`));
            };
            document.head.appendChild(s);
        });
        return loadedScripts[key];
    }

    // ------------------------------------------------------------------
    // 2. Application State
    // ------------------------------------------------------------------
    const state = {
        files: [],
        preferredFrom: 'any',
        preferredTo: 'auto',
        activeModalId: null,
        ffmpegInstance: null,
        ffmpegLoading: null,
        pickerContext: null // { mode: 'heroFrom'|'heroTo'|'row', rowId, allowedList, selected, activeCat }
    };

    const dom = {};

    function initDom() {
        dom.fileInput = document.getElementById('convFileInput');
        dom.dropzone = document.getElementById('convDropzone');
        dom.selectBtn = document.getElementById('convSelectBtn');
        dom.pasteClipBtn = document.getElementById('convPasteClipBtn');
        dom.toggleUrlBtn = document.getElementById('convToggleUrlBtn');
        dom.urlBar = document.getElementById('convUrlBar');
        dom.urlInput = document.getElementById('convUrlInput');
        dom.urlFetchBtn = document.getElementById('convUrlFetchBtn');
        dom.pairFromBtn = document.getElementById('pairFromBtn');
        dom.pairFromIcon = document.getElementById('pairFromIcon');
        dom.pairFromLabel = document.getElementById('pairFromLabel');
        dom.pairToBtn = document.getElementById('pairToBtn');
        dom.pairToIcon = document.getElementById('pairToIcon');
        dom.pairToLabel = document.getElementById('pairToLabel');
        dom.swapBtn = document.getElementById('pairSwapBtn');
        dom.pickerPopover = document.getElementById('formatPickerPopover');
        dom.pickerSearch = document.getElementById('fmtSearchInput');
        dom.pickerSidebar = document.getElementById('fmtCatSidebar');
        dom.pickerGrid = document.getElementById('fmtGridPanel');
        dom.queuePanel = document.getElementById('convQueuePanel');
        dom.queueList = document.getElementById('convQueueList');
        dom.queueCount = document.getElementById('convQueueCount');
        dom.addMoreBtn = document.getElementById('convAddMoreBtn');
        dom.clearAllBtn = document.getElementById('convClearAllBtn');
        dom.convertAllBtn = document.getElementById('convConvertAllBtn');
        dom.downloadZipBtn = document.getElementById('convDownloadZipBtn');
        dom.mergePdfBtn = document.getElementById('convMergePdfBtn');
        dom.mergeAvBtn = document.getElementById('convMergeAvBtn');
        dom.formatsGrid = document.getElementById('formatsDirectoryGrid');
        dom.settingsBackdrop = document.getElementById('convSettingsModal');
        dom.previewBackdrop = document.getElementById('convPreviewModal');
    }

    // ------------------------------------------------------------------
    // 3. Utility Helpers
    // ------------------------------------------------------------------
    function getExt(filename) {
        const clean = (filename || '').split('?')[0].split('#')[0];
        const idx = clean.lastIndexOf('.');
        if (idx === -1) return 'txt';
        const ext = clean.slice(idx + 1).toLowerCase();
        return ext === 'jpeg' ? 'jpg' : ext;
    }

    function getBaseName(filename) {
        const clean = (filename || 'file').split('?')[0].split('#')[0];
        const idx = clean.lastIndexOf('.');
        return idx > 0 ? clean.slice(0, idx) : clean;
    }

    function formatBytes(bytes) {
        if (!bytes && bytes !== 0) return '0 B';
        const units = ['B', 'KB', 'MB', 'GB'];
        let i = 0;
        let v = bytes;
        while (v >= 1024 && i < units.length - 1) {
            v /= 1024;
            i++;
        }
        return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
    }

    function escapeHtml(str) {
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }

    function getCategoryForExt(ext) {
        if (FORMAT_CATEGORIES.image.includes(ext)) return 'image';
        if (FORMAT_CATEGORIES.audio.includes(ext)) return 'audio';
        if (FORMAT_CATEGORIES.video.includes(ext)) return 'video';
        if (FORMAT_CATEGORIES.spreadsheet.includes(ext)) return 'spreadsheet';
        if (FORMAT_CATEGORIES.data.includes(ext)) return 'data';
        if (FORMAT_CATEGORIES.document.includes(ext)) return 'document';
        if (FORMAT_CATEGORIES.archive.includes(ext)) return 'archive';
        return 'document';
    }

    function getIconMeta(ext) {
        const cat = getCategoryForExt(ext);
        const map = {
            image: { cls: 'icon-img', icon: 'fa-regular fa-image' },
            video: { cls: 'icon-vid', icon: 'fa-solid fa-film' },
            audio: { cls: 'icon-aud', icon: 'fa-solid fa-music' },
            document: { cls: 'icon-doc', icon: 'fa-regular fa-file-lines' },
            spreadsheet: { cls: 'icon-dat', icon: 'fa-solid fa-table' },
            data: { cls: 'icon-dat', icon: 'fa-solid fa-code' },
            archive: { cls: 'icon-arc', icon: 'fa-regular fa-file-zipper' }
        };
        return map[cat] || map.document;
    }

    function getAvailableTargets(ext) {
        const list = TARGET_MATRIX[ext] || ['zip', 'txt'];
        const filtered = list.filter((t) => t !== ext);
        return filtered.length ? filtered : list;
    }

    function pickDefaultTarget(ext) {
        const targets = getAvailableTargets(ext);
        if (state.preferredTo && state.preferredTo !== 'auto' && state.preferredTo !== ext && targets.includes(state.preferredTo)) {
            return state.preferredTo;
        }
        return targets[0] || 'zip';
    }

    function setRowStatus(item, status, label, progress) {
        item.status = status;
        item.statusLabel = label;
        if (typeof progress === 'number') item.progress = progress;
        renderQueue();
    }

    function triggerDownload(blob, filename) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => {
            document.body.removeChild(a);
            URL.revokeObjectURL(url);
        }, 1200);
    }

    // ------------------------------------------------------------------
    // 4. Add Files & Manage Queue
    // ------------------------------------------------------------------
    function addFiles(fileList) {
        const arr = Array.from(fileList || []);
        if (!arr.length) return;
        arr.forEach((file) => {
            const ext = getExt(file.name);
            const id = 'f_' + Math.random().toString(36).slice(2, 10);
            state.files.push({
                id,
                file,
                name: file.name,
                ext,
                size: file.size,
                target: pickDefaultTarget(ext),
                status: 'ready',
                statusLabel: 'Ready',
                progress: 0,
                outputBlob: null,
                outputName: '',
                extractedFiles: null, // for ZIP extraction
                errorMsg: '',
                options: {
                    quality: 92,
                    width: '',
                    height: '',
                    keepAspect: true,
                    audioBitrate: 192,
                    pdfPageSize: 'auto'
                }
            });
        });
        renderQueue();
        dom.queuePanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function removeFile(id) {
        state.files = state.files.filter((f) => f.id !== id);
        renderQueue();
    }

    function clearAll() {
        state.files = [];
        renderQueue();
    }

    // ------------------------------------------------------------------
    // 5. Render File Queue (CloudConvert-Style Rows)
    // ------------------------------------------------------------------
    function renderQueue() {
        const count = state.files.length;
        dom.queueCount.textContent = count;
        dom.queuePanel.classList.toggle('has-files', count > 0);
        if (count === 0) {
            dom.queueList.innerHTML = '';
            dom.downloadZipBtn.classList.remove('visible');
            if (dom.mergePdfBtn) dom.mergePdfBtn.style.display = 'none';
            if (dom.mergeAvBtn) dom.mergeAvBtn.style.display = 'none';
            return;
        }

        const pdfCount = state.files.filter((f) => f.ext === 'pdf').length;
        if (dom.mergePdfBtn) {
            dom.mergePdfBtn.style.display = pdfCount >= 2 ? 'inline-flex' : 'none';
        }

        const hasVideoQueued = state.files.some((f) => FORMAT_CATEGORIES.video.includes(f.ext));
        const hasAudioQueued = state.files.some((f) => FORMAT_CATEGORIES.audio.includes(f.ext));
        if (dom.mergeAvBtn) {
            dom.mergeAvBtn.style.display = (hasVideoQueued && hasAudioQueued) ? 'inline-flex' : 'none';
        }

        const doneCount = state.files.filter((f) => f.status === 'done' && f.outputBlob).length;
        dom.downloadZipBtn.classList.toggle('visible', doneCount >= 2);

        dom.queueList.innerHTML = state.files.map((item) => {
            const iconMeta = getIconMeta(item.ext);
            const targetLabel = item.target === 'extract' ? 'EXTRACT' : item.target.toUpperCase();

            let statusCls = 'status-ready';
            let statusIcon = 'fa-circle-dot';
            if (item.status === 'working') {
                statusCls = 'status-working';
                statusIcon = 'fa-spinner fa-spin';
            } else if (item.status === 'done') {
                statusCls = 'status-done';
                statusIcon = 'fa-circle-check';
            } else if (item.status === 'error') {
                statusCls = 'status-error';
                statusIcon = 'fa-triangle-exclamation';
            }

            let actionButtons = '';
            if (item.status === 'done' && item.extractedFiles) {
                actionButtons = `
                    <button type="button" class="btn-row-download" data-action="preview" data-id="${item.id}">
                        <i class="fa-regular fa-folder-open"></i> View Files (${item.extractedFiles.length})
                    </button>
                `;
            } else if (item.status === 'done' && item.outputBlob) {
                const canPreview = isPreviewable(item.target);
                actionButtons = `
                    ${canPreview ? `<button type="button" class="btn-row-preview" data-action="preview" data-id="${item.id}" title="Preview output"><i class="fa-regular fa-eye"></i></button>` : ''}
                    <button type="button" class="btn-row-download" data-action="download" data-id="${item.id}">
                        <i class="fa-solid fa-download"></i> Download
                    </button>
                `;
            } else {
                const busy = item.status === 'working';
                actionButtons = `
                    <button type="button" class="btn-row-convert" data-action="convert" data-id="${item.id}" ${busy ? 'disabled' : ''}>
                        <i class="fa-solid ${busy ? 'fa-spinner fa-spin' : 'fa-bolt'}"></i> ${busy ? 'Converting' : 'Convert'}
                    </button>
                `;
            }

            return `
                <div class="file-row" data-row-id="${item.id}">
                    <div class="file-info-cell">
                        <div class="file-type-icon ${iconMeta.cls}">
                            <i class="${iconMeta.icon}"></i>
                        </div>
                        <div class="file-name-wrap">
                            <div class="file-name" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</div>
                            <div class="file-meta">${item.ext.toUpperCase()} &bull; ${formatBytes(item.size)}${item.outputBlob ? ' &rarr; ' + formatBytes(item.outputBlob.size) : ''}</div>
                        </div>
                    </div>

                    <div class="file-target-cell">
                        <span class="target-to-label">to</span>
                        <button type="button" class="row-format-btn" data-action="open-row-picker" data-id="${item.id}" ${item.status === 'working' ? 'disabled' : ''} aria-haspopup="true">
                            <span>${targetLabel}</span>
                            <i class="fa-solid fa-chevron-down caret"></i>
                        </button>
                        <button type="button" class="btn-gear-opts" data-action="settings" data-id="${item.id}" title="Conversion Options">
                            <i class="fa-solid fa-sliders"></i>
                        </button>
                    </div>

                    <div class="file-status-cell">
                        <span class="status-pill ${statusCls}" title="${escapeHtml(item.errorMsg || item.statusLabel)}">
                            <i class="fa-solid ${statusIcon}"></i> ${escapeHtml(item.statusLabel)}
                        </span>
                        ${item.status === 'working' ? `<div class="progress-mini-bar"><div class="progress-mini-fill" style="width:${item.progress}%"></div></div>` : ''}
                    </div>

                    <div class="file-action-cell">
                        ${actionButtons}
                        <button type="button" class="btn-row-icon" data-action="remove" data-id="${item.id}" title="Remove file">
                            <i class="fa-solid fa-xmark"></i>
                        </button>
                    </div>
                </div>
            `;
        }).join('');
    }

    function isPreviewable(ext) {
        return ['png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif', 'ico', 'mp3', 'wav', 'ogg', 'mp4', 'webm', 'txt', 'md', 'html', 'json', 'csv', 'tsv', 'xml', 'yaml'].includes(ext);
    }

    // ------------------------------------------------------------------
    // 6. Core Conversion Dispatch
    // ------------------------------------------------------------------
    async function convertSingleItem(item) {
        if (!item || item.status === 'working') return;
        item.errorMsg = '';
        item.outputBlob = null;
        item.extractedFiles = null;
        setRowStatus(item, 'working', 'Starting...', 10);

        const src = item.ext;
        const dst = item.target;

        try {
            let resultBlob = null;
            let outName = `${getBaseName(item.name)}.${dst}`;

            if (dst === 'zip') {
                resultBlob = await convertToZip([item]);
            } else if (src === 'zip' && dst === 'extract') {
                const extracted = await extractZipFile(item);
                item.extractedFiles = extracted;
                setRowStatus(item, 'done', `Extracted (${extracted.length})`, 100);
                return;
            } else if (FORMAT_CATEGORIES.image.includes(src) && FORMAT_CATEGORIES.image.includes(dst)) {
                resultBlob = await convertImageCanvas(item, dst);
            } else if (FORMAT_CATEGORIES.image.includes(src) && dst === 'pdf') {
                resultBlob = await convertImageToPdf(item);
            } else if (src === 'pdf' && ['png', 'jpg', 'webp'].includes(dst)) {
                const pages = await convertPdfToImages(item, dst);
                if (pages.length === 1) {
                    resultBlob = pages[0].blob;
                } else {
                    await loadScript('jszip');
                    const zip = new window.JSZip();
                    pages.forEach((p) => zip.file(p.name, p.blob));
                    resultBlob = await zip.generateAsync({ type: 'blob' });
                    outName = `${getBaseName(item.name)}_pages.zip`;
                }
            } else if (src === 'pdf' && dst === 'txt') {
                resultBlob = await extractPdfText(item);
            } else if (src === 'docx') {
                resultBlob = await convertDocx(item, dst);
            } else if (FORMAT_CATEGORIES.video.includes(src) && ['png', 'jpg', 'webp'].includes(dst)) {
                resultBlob = await captureVideoFrame(item, dst);
            } else if (isStructuredOrText(src, dst)) {
                resultBlob = await convertTextOrData(item, src, dst);
            } else if (FORMAT_CATEGORIES.spreadsheet.includes(src) || dst === 'xlsx') {
                resultBlob = await convertSpreadsheet(item, src, dst);
            } else if (
                (FORMAT_CATEGORIES.audio.includes(src) || FORMAT_CATEGORIES.video.includes(src) || src === 'gif') &&
                [...AUDIO_TARGETS, ...VIDEO_TARGETS].includes(dst)
            ) {
                resultBlob = await convertMedia(item, src, dst);
            } else {
                throw new Error(`Conversion ${src.toUpperCase()} to ${dst.toUpperCase()} is not supported in browser.`);
            }

            item.outputBlob = resultBlob;
            item.outputName = outName;
            setRowStatus(item, 'done', 'Finished', 100);
        } catch (err) {
            console.error('[VidSavor Converter]', err);
            item.errorMsg = err.message || 'Conversion failed';
            setRowStatus(item, 'error', err.message && err.message.length < 28 ? err.message : 'Failed', 0);
            showToast(item.errorMsg);
        }
    }

    function isStructuredOrText(src, dst) {
        const textData = ['csv', 'tsv', 'json', 'xml', 'yaml', 'yml', 'md', 'html', 'txt'];
        return textData.includes(src) && (textData.includes(dst) || dst === 'pdf');
    }

    // ------------------------------------------------------------------
    // 7. Image Converter (HTML5 Canvas + ICO Encoder + Pure/PDF-Lib PDF)
    // ------------------------------------------------------------------
    function loadImageElement(file) {
        return new Promise((resolve, reject) => {
            const url = URL.createObjectURL(file);
            const img = new Image();
            img.onload = () => {
                URL.revokeObjectURL(url);
                resolve(img);
            };
            img.onerror = () => {
                URL.revokeObjectURL(url);
                reject(new Error('Could not decode image in browser.'));
            };
            img.src = url;
        });
    }

    async function convertImageCanvas(item, dst) {
        setRowStatus(item, 'working', 'Decoding image...', 35);
        const img = await loadImageElement(item.file);
        let w = parseInt(item.options.width, 10) || img.naturalWidth || img.width || 800;
        let h = parseInt(item.options.height, 10) || img.naturalHeight || img.height || 600;
        if (item.options.width && !item.options.height && item.options.keepAspect && img.naturalWidth) {
            h = Math.round((w / img.naturalWidth) * img.naturalHeight);
        } else if (!item.options.width && item.options.height && item.options.keepAspect && img.naturalHeight) {
            w = Math.round((h / img.naturalHeight) * img.naturalWidth);
        }

        if (dst === 'ico') {
            w = Math.min(w, 256);
            h = Math.min(h, 256);
        }

        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        if (dst === 'jpg' || dst === 'bmp') {
            ctx.fillStyle = '#ffffff';
            ctx.fillRect(0, 0, w, h);
        }
        ctx.drawImage(img, 0, 0, w, h);
        setRowStatus(item, 'working', 'Encoding...', 75);

        const quality = Math.max(0.1, Math.min(1, (item.options.quality || 92) / 100));

        if (dst === 'ico') {
            const pngBlob = await new Promise((res) => canvas.toBlob(res, 'image/png'));
            return wrapPngAsIco(pngBlob, w, h);
        }
        if (dst === 'bmp') {
            return encodeCanvasToBmp(ctx.getImageData(0, 0, w, h));
        }

        const mime = dst === 'jpg' ? 'image/jpeg' : dst === 'webp' ? 'image/webp' : 'image/png';
        return new Promise((resolve, reject) => {
            canvas.toBlob((blob) => {
                if (!blob) reject(new Error(`Browser could not encode ${dst.toUpperCase()}`));
                else resolve(blob);
            }, mime, quality);
        });
    }

    async function wrapPngAsIco(pngBlob, w, h) {
        const pngBuf = new Uint8Array(await pngBlob.arrayBuffer());
        const out = new Uint8Array(22 + pngBuf.length);
        const dv = new DataView(out.buffer);
        dv.setUint16(0, 0, true); // Reserved
        dv.setUint16(2, 1, true); // Type 1 = ICO
        dv.setUint16(4, 1, true); // 1 image
        out[6] = w >= 256 ? 0 : w;
        out[7] = h >= 256 ? 0 : h;
        out[8] = 0; // Color palette
        out[9] = 0; // Reserved
        dv.setUint16(10, 1, true); // Color planes
        dv.setUint16(12, 32, true); // BPP
        dv.setUint32(14, pngBuf.length, true);
        dv.setUint32(18, 22, true); // Offset
        out.set(pngBuf, 22);
        return new Blob([out], { type: 'image/x-icon' });
    }

    function encodeCanvasToBmp(imgData) {
        const { width, height, data } = imgData;
        const rowSize = Math.floor((24 * width + 31) / 32) * 4;
        const pixelDataSize = rowSize * height;
        const fileSize = 54 + pixelDataSize;
        const buf = new ArrayBuffer(fileSize);
        const dv = new DataView(buf);
        const u8 = new Uint8Array(buf);

        u8[0] = 0x42; u8[1] = 0x4D; // 'BM'
        dv.setUint32(2, fileSize, true);
        dv.setUint32(10, 54, true);
        dv.setUint32(14, 40, true);
        dv.setInt32(18, width, true);
        dv.setInt32(22, height, true);
        dv.setUint16(26, 1, true);
        dv.setUint16(28, 24, true);
        dv.setUint32(34, pixelDataSize, true);

        for (let y = 0; y < height; y++) {
            const srcRow = (height - 1 - y) * width * 4;
            const dstRow = 54 + y * rowSize;
            for (let x = 0; x < width; x++) {
                const si = srcRow + x * 4;
                const di = dstRow + x * 3;
                u8[di] = data[si + 2];     // B
                u8[di + 1] = data[si + 1]; // G
                u8[di + 2] = data[si];     // R
            }
        }
        return new Blob([buf], { type: 'image/bmp' });
    }

    async function convertImageToPdf(item) {
        setRowStatus(item, 'working', 'Building PDF...', 45);
        await loadScript('pdflib');
        const pdfDoc = await window.PDFLib.PDFDocument.create();
        let embedded;
        try {
            if (item.ext === 'jpg' || item.ext === 'jpeg') {
                const rawBytes = await item.file.arrayBuffer();
                embedded = await pdfDoc.embedJpg(rawBytes);
            } else if (item.ext === 'png') {
                const rawBytes = await item.file.arrayBuffer();
                embedded = await pdfDoc.embedPng(rawBytes);
            } else {
                const pngBlob = await convertImageCanvas(item, 'png');
                embedded = await pdfDoc.embedPng(await pngBlob.arrayBuffer());
            }
        } catch (_) {
            // Re-encode through canvas if source file header doesn't match its extension
            const fallbackPng = await convertImageCanvas(item, 'png');
            embedded = await pdfDoc.embedPng(await fallbackPng.arrayBuffer());
        }
        const dims = embedded.scale(1);
        const page = pdfDoc.addPage([dims.width, dims.height]);
        page.drawImage(embedded, { x: 0, y: 0, width: dims.width, height: dims.height });
        const pdfBytes = await pdfDoc.save();
        return new Blob([pdfBytes], { type: 'application/pdf' });
    }

    // ------------------------------------------------------------------
    // 8. PDF Extraction & Merging
    // ------------------------------------------------------------------
    async function ensurePdfJs() {
        await loadScript('pdfjs');
        if (window.pdfjsLib && window.pdfjsLib.GlobalWorkerOptions) {
            window.pdfjsLib.GlobalWorkerOptions.workerSrc = CDN_URLS.pdfjsWorker;
        }
    }

    async function convertPdfToImages(item, dst) {
        setRowStatus(item, 'working', 'Loading PDF engine...', 25);
        await ensurePdfJs();
        const buf = await item.file.arrayBuffer();
        const pdf = await window.pdfjsLib.getDocument({ data: buf }).promise;
        const pages = [];
        const base = getBaseName(item.name);
        const mime = dst === 'jpg' ? 'image/jpeg' : dst === 'webp' ? 'image/webp' : 'image/png';

        for (let i = 1; i <= pdf.numPages; i++) {
            setRowStatus(item, 'working', `Page ${i}/${pdf.numPages}...`, Math.round((i / pdf.numPages) * 90));
            const page = await pdf.getPage(i);
            const viewport = page.getViewport({ scale: 2.0 });
            const canvas = document.createElement('canvas');
            canvas.width = viewport.width;
            canvas.height = viewport.height;
            const ctx = canvas.getContext('2d');
            if (dst === 'jpg') {
                ctx.fillStyle = '#ffffff';
                ctx.fillRect(0, 0, canvas.width, canvas.height);
            }
            await page.render({ canvasContext: ctx, viewport }).promise;
            const blob = await new Promise((res) => canvas.toBlob(res, mime, 0.92));
            pages.push({ name: `${base}_page_${i}.${dst}`, blob });
        }
        return pages;
    }

    async function extractPdfText(item) {
        setRowStatus(item, 'working', 'Reading PDF...', 35);
        await ensurePdfJs();
        const buf = await item.file.arrayBuffer();
        const pdf = await window.pdfjsLib.getDocument({ data: buf }).promise;
        const chunks = [];
        for (let i = 1; i <= pdf.numPages; i++) {
            setRowStatus(item, 'working', `Page ${i}/${pdf.numPages}...`, Math.round((i / pdf.numPages) * 90));
            const page = await pdf.getPage(i);
            const txt = await page.getTextContent();
            const line = txt.items.map((it) => it.str).join(' ');
            chunks.push(`--- Page ${i} ---\n${line}`);
        }
        return new Blob([chunks.join('\n\n')], { type: 'text/plain;charset=utf-8' });
    }

    async function mergeAllPdfs() {
        const pdfItems = state.files.filter((f) => f.ext === 'pdf');
        if (pdfItems.length < 2) return;
        try {
            showToast('Merging PDF files...');
            await loadScript('pdflib');
            const merged = await window.PDFLib.PDFDocument.create();
            for (const item of pdfItems) {
                const bytes = await item.file.arrayBuffer();
                const doc = await window.PDFLib.PDFDocument.load(bytes);
                const copied = await merged.copyPages(doc, doc.getPageIndices());
                copied.forEach((p) => merged.addPage(p));
            }
            const out = await merged.save();
            triggerDownload(new Blob([out], { type: 'application/pdf' }), 'VidSavor_Merged.pdf');
            showToast('Merged PDF downloaded!');
        } catch (err) {
            showToast('PDF merge error: ' + err.message);
        }
    }

    async function mergeVideoAndAudio() {
        const vidItem = state.files.find((f) => FORMAT_CATEGORIES.video.includes(f.ext));
        const audItem = state.files.find((f) => FORMAT_CATEGORIES.audio.includes(f.ext));
        if (!vidItem || !audItem) {
            showToast('Drop 1 Video file and 1 Audio file (M4A/MP3) to combine.');
            return;
        }
        try {
            if (dom.mergeAvBtn) {
                dom.mergeAvBtn.disabled = true;
                dom.mergeAvBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Combining...';
            }
            const ff = await ensureFfmpeg(vidItem);
            const inV = `mux_v_${Date.now()}.${vidItem.ext}`;
            const inA = `mux_a_${Date.now()}.${audItem.ext}`;
            const outF = `mux_out_${Date.now()}.mp4`;

            await ff.writeFile(inV, new Uint8Array(await vidItem.file.arrayBuffer()));
            await ff.writeFile(inA, new Uint8Array(await audItem.file.arrayBuffer()));

            const copyVideo = ['mp4', 'mov', 'm4v'].includes(vidItem.ext);
            const copyAudio = ['m4a', 'aac', 'mp4'].includes(audItem.ext);
            const args = ['-i', inV, '-i', inA];
            args.push(...(copyVideo ? ['-c:v', 'copy'] : ['-c:v', 'libx264', '-pix_fmt', 'yuv420p']));
            args.push(...(copyAudio ? ['-c:a', 'copy'] : ['-c:a', 'aac', '-b:a', '192k']));
            args.push('-movflags', '+faststart', '-shortest', outF);

            const rc = await ff.exec(args);
            if (rc !== 0) throw new Error(`FFmpeg merge exited with ${rc}`);
            const outBytes = await ff.readFile(outF);
            try { await ff.deleteFile(inV); } catch (_) {}
            try { await ff.deleteFile(inA); } catch (_) {}
            try { await ff.deleteFile(outF); } catch (_) {}

            const outBlob = new Blob([outBytes.buffer], { type: 'video/mp4' });
            const outName = `${getBaseName(vidItem.name)}_with_sound.mp4`;
            triggerDownload(outBlob, outName);
            setRowStatus(vidItem, 'done', 'Merged With Sound', 100);
            vidItem.outputBlob = outBlob;
            vidItem.outputName = outName;
            renderQueue();
            showToast('Combined Video + Audio MP4 downloaded!');
        } catch (err) {
            showToast('Video + Audio merge error: ' + (err && err.message ? err.message : 'Failed'));
        } finally {
            if (dom.mergeAvBtn) {
                dom.mergeAvBtn.disabled = false;
                dom.mergeAvBtn.innerHTML = '<i class="fa-solid fa-film"></i> Combine Video + Audio (With Sound)';
            }
        }
    }

    // ------------------------------------------------------------------
    // 9. Document, Markdown, Text & Structured Data Converters
    // ------------------------------------------------------------------
    async function convertDocx(item, dst) {
        setRowStatus(item, 'working', 'Reading DOCX...', 40);
        await loadScript('mammoth');
        const buf = await item.file.arrayBuffer();
        if (dst === 'txt') {
            const res = await window.mammoth.extractRawText({ arrayBuffer: buf });
            return new Blob([res.value || ''], { type: 'text/plain;charset=utf-8' });
        }
        const res = await window.mammoth.convertToHtml({ arrayBuffer: buf });
        const html = wrapHtmlDocument(getBaseName(item.name), res.value || '');
        if (dst === 'html') return new Blob([html], { type: 'text/html;charset=utf-8' });
        if (dst === 'md') return new Blob([htmlToMarkdown(res.value || '')], { type: 'text/markdown;charset=utf-8' });
        if (dst === 'pdf') {
            const raw = await window.mammoth.extractRawText({ arrayBuffer: buf });
            return renderTextAsPdf(raw.value || '');
        }
        throw new Error('Unsupported DOCX target');
    }

    async function convertTextOrData(item, src, dst) {
        setRowStatus(item, 'working', 'Parsing data...', 45);
        const text = await item.file.text();

        if (dst === 'pdf') {
            let plain = text;
            if (src === 'html') plain = htmlToText(text);
            return renderTextAsPdf(plain);
        }

        // Markup documents (MD / HTML / TXT)
        if (['md', 'html', 'txt'].includes(src) && ['md', 'html', 'txt'].includes(dst)) {
            if (src === 'md' && dst === 'html') {
                return new Blob([wrapHtmlDocument(getBaseName(item.name), markdownToHtml(text))], { type: 'text/html;charset=utf-8' });
            }
            if (src === 'md' && dst === 'txt') {
                return new Blob([htmlToText(markdownToHtml(text))], { type: 'text/plain;charset=utf-8' });
            }
            if (src === 'html' && dst === 'md') {
                return new Blob([htmlToMarkdown(text)], { type: 'text/markdown;charset=utf-8' });
            }
            if (src === 'html' && dst === 'txt') {
                return new Blob([htmlToText(text)], { type: 'text/plain;charset=utf-8' });
            }
            if (src === 'txt' && dst === 'html') {
                const escaped = escapeHtml(text).replace(/\n/g, '<br>\n');
                return new Blob([wrapHtmlDocument(getBaseName(item.name), `<p>${escaped}</p>`)], { type: 'text/html;charset=utf-8' });
            }
            return new Blob([text], { type: 'text/plain;charset=utf-8' });
        }

        // Structured Data (CSV, TSV, JSON, XML, YAML, HTML table, MD table)
        let rows = null;
        let objData = null;

        if (src === 'csv' || src === 'tsv') {
            rows = parseDelimited(text, src === 'tsv' ? '\t' : ',');
            objData = rowsToObjects(rows);
        } else if (src === 'json') {
            objData = JSON.parse(text);
            rows = objectsToRows(Array.isArray(objData) ? objData : [objData]);
        } else if (src === 'yaml' || src === 'yml') {
            objData = parseSimpleYaml(text);
            rows = Array.isArray(objData) ? objectsToRows(objData) : objectsToRows([objData]);
        } else if (src === 'xml') {
            objData = parseSimpleXml(text);
            rows = Array.isArray(objData) ? objectsToRows(objData) : objectsToRows([objData]);
        } else if (src === 'html') {
            rows = parseHtmlTable(text);
            objData = rowsToObjects(rows);
        }

        setRowStatus(item, 'working', 'Formatting output...', 80);

        if (dst === 'json') return new Blob([JSON.stringify(objData, null, 2)], { type: 'application/json;charset=utf-8' });
        if (dst === 'csv') return new Blob([serializeDelimited(rows, ',')], { type: 'text/csv;charset=utf-8' });
        if (dst === 'tsv') return new Blob([serializeDelimited(rows, '\t')], { type: 'text/tab-separated-values;charset=utf-8' });
        if (dst === 'yaml' || dst === 'yml') return new Blob([toSimpleYaml(objData)], { type: 'text/yaml;charset=utf-8' });
        if (dst === 'xml') return new Blob([toSimpleXml(objData)], { type: 'application/xml;charset=utf-8' });
        if (dst === 'md') return new Blob([rowsToMarkdownTable(rows)], { type: 'text/markdown;charset=utf-8' });
        if (dst === 'html') return new Blob([wrapHtmlDocument(getBaseName(item.name), rowsToHtmlTable(rows))], { type: 'text/html;charset=utf-8' });
        if (dst === 'txt') return new Blob([typeof objData === 'string' ? objData : JSON.stringify(objData, null, 2)], { type: 'text/plain;charset=utf-8' });

        throw new Error(`Cannot convert ${src.toUpperCase()} to ${dst.toUpperCase()}`);
    }

    async function convertSpreadsheet(item, src, dst) {
        setRowStatus(item, 'working', 'Loading SheetJS...', 30);
        await loadScript('xlsx');
        let workbook;
        if (src === 'json') {
            const data = JSON.parse(await item.file.text());
            const arr = Array.isArray(data) ? data : [data];
            const ws = window.XLSX.utils.json_to_sheet(arr);
            workbook = window.XLSX.utils.book_new();
            window.XLSX.utils.book_append_sheet(workbook, ws, 'Sheet1');
        } else if (src === 'csv' || src === 'tsv') {
            const text = await item.file.text();
            workbook = window.XLSX.read(text, { type: 'string' });
        } else {
            const buf = await item.file.arrayBuffer();
            workbook = window.XLSX.read(buf, { type: 'array' });
        }

        const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
        setRowStatus(item, 'working', 'Exporting...', 75);

        if (dst === 'csv') return new Blob([window.XLSX.utils.sheet_to_csv(firstSheet)], { type: 'text/csv;charset=utf-8' });
        if (dst === 'tsv') {
            const rows = window.XLSX.utils.sheet_to_json(firstSheet, { header: 1 });
            return new Blob([serializeDelimited(rows, '\t')], { type: 'text/tab-separated-values;charset=utf-8' });
        }
        if (dst === 'json') {
            const json = window.XLSX.utils.sheet_to_json(firstSheet);
            return new Blob([JSON.stringify(json, null, 2)], { type: 'application/json;charset=utf-8' });
        }
        if (dst === 'xml') {
            const json = window.XLSX.utils.sheet_to_json(firstSheet);
            return new Blob([toSimpleXml(json)], { type: 'application/xml;charset=utf-8' });
        }
        if (dst === 'yaml' || dst === 'yml') {
            const json = window.XLSX.utils.sheet_to_json(firstSheet);
            return new Blob([toSimpleYaml(json)], { type: 'text/yaml;charset=utf-8' });
        }
        if (dst === 'md') {
            const rows = window.XLSX.utils.sheet_to_json(firstSheet, { header: 1 });
            return new Blob([rowsToMarkdownTable(rows)], { type: 'text/markdown;charset=utf-8' });
        }
        if (dst === 'txt') {
            return new Blob([window.XLSX.utils.sheet_to_txt(firstSheet)], { type: 'text/plain;charset=utf-8' });
        }
        if (dst === 'pdf') {
            return renderTextAsPdf(window.XLSX.utils.sheet_to_csv(firstSheet));
        }
        if (dst === 'html') {
            return new Blob([window.XLSX.utils.sheet_to_html(firstSheet)], { type: 'text/html;charset=utf-8' });
        }
        if (dst === 'xlsx') {
            const out = window.XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
            return new Blob([out], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
        }
        throw new Error('Unsupported spreadsheet output.');
    }

    async function renderTextAsPdf(text) {
        await loadScript('pdflib');
        const pdfDoc = await window.PDFLib.PDFDocument.create();
        const font = await pdfDoc.embedFont(window.PDFLib.StandardFonts.Helvetica);
        const fontSize = 11;
        const margin = 48;
        const lineHeight = 16;
        const maxWidth = 595 - margin * 2;
        const rawLines = String(text || '').replace(/\r\n/g, '\n').split('\n');
        const wrapped = [];

        for (const rawLine of rawLines) {
            const safeLine = rawLine.replace(/[^\x20-\x7E\t]/g, '?').replace(/\t/g, '  ');
            if (!safeLine.trim()) {
                wrapped.push('');
                continue;
            }
            const words = safeLine.split(' ');
            let cur = '';
            for (const w of words) {
                const candidate = cur ? `${cur} ${w}` : w;
                if (font.widthOfTextAtSize(candidate, fontSize) <= maxWidth) {
                    cur = candidate;
                } else {
                    if (cur) wrapped.push(cur);
                    cur = w;
                }
            }
            if (cur) wrapped.push(cur);
        }

        let page = pdfDoc.addPage([595, 842]);
        let y = 842 - margin;
        for (const line of wrapped) {
            if (y < margin + lineHeight) {
                page = pdfDoc.addPage([595, 842]);
                y = 842 - margin;
            }
            if (line) page.drawText(line, { x: margin, y, size: fontSize, font });
            y -= lineHeight;
        }
        const bytes = await pdfDoc.save();
        return new Blob([bytes], { type: 'application/pdf' });
    }

    // ------------------------------------------------------------------
    // 10. Audio & Video Media Converters (Web Audio + LameJS + FFmpeg.wasm ST)
    // ------------------------------------------------------------------
    async function convertMedia(item, src, dst) {
        // Use fast Web Audio API for small audio files; use FFmpeg worker directly for video containers so decodeAudioData never stalls
        const isVideoSrc = FORMAT_CATEGORIES.video.includes(src);
        const canWebAudio = (dst === 'wav' || dst === 'mp3') && !item.options.forceFfmpeg && !isVideoSrc && item.file.size <= 15 * 1024 * 1024;
        if (canWebAudio) {
            try {
                return await convertAudioWebApi(item, dst);
            } catch (e) {
                console.warn('WebAudio fallback -> trying FFmpeg worker:', e.message);
            }
        }
        return convertWithFfmpeg(item, src, dst);
    }

    async function convertAudioWebApi(item, dst) {
        setRowStatus(item, 'working', 'Decoding audio...', 25);
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) throw new Error('Web Audio API unavailable');
        const ctx = new AudioCtx();
        const arrayBuf = await item.file.arrayBuffer();
        const audioBuf = await Promise.race([
            ctx.decodeAudioData(arrayBuf.slice(0)),
            new Promise((_, rej) => setTimeout(() => rej(new Error('Audio decode timed out')), 4000))
        ]);
        if (ctx.close) await ctx.close().catch(() => {});

        if (dst === 'wav') {
            setRowStatus(item, 'working', 'Encoding WAV...', 75);
            return encodeAudioBufferToWav(audioBuf);
        }

        if (dst === 'mp3') {
            setRowStatus(item, 'working', 'Loading MP3 encoder...', 45);
            await loadScript('lamejs');
            setRowStatus(item, 'working', 'Encoding MP3...', 65);
            const kbps = parseInt(item.options.audioBitrate, 10) || 192;
            const channels = Math.min(2, audioBuf.numberOfChannels);
            const sampleRate = audioBuf.sampleRate;
            const mp3Encoder = new window.lamejs.Mp3Encoder(channels, sampleRate, kbps);
            const left = floatTo16BitPCM(audioBuf.getChannelData(0));
            const right = channels > 1 ? floatTo16BitPCM(audioBuf.getChannelData(1)) : left;
            const chunkSize = 1152;
            const mp3Chunks = [];
            for (let i = 0; i < left.length; i += chunkSize) {
                const lChunk = left.subarray(i, i + chunkSize);
                const rChunk = right.subarray(i, i + chunkSize);
                const encoded = channels > 1
                    ? mp3Encoder.encodeBuffer(lChunk, rChunk)
                    : mp3Encoder.encodeBuffer(lChunk);
                if (encoded.length > 0) mp3Chunks.push(new Int8Array(encoded));
            }
            const endBuf = mp3Encoder.flush();
            if (endBuf.length > 0) mp3Chunks.push(new Int8Array(endBuf));
            return new Blob(mp3Chunks, { type: 'audio/mpeg' });
        }
        throw new Error('Unsupported WebAudio target');
    }

    function floatTo16BitPCM(input) {
        const out = new Int16Array(input.length);
        for (let i = 0; i < input.length; i++) {
            const s = Math.max(-1, Math.min(1, input[i]));
            out[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
        }
        return out;
    }

    function encodeAudioBufferToWav(audioBuffer) {
        const numCh = Math.min(2, audioBuffer.numberOfChannels);
        const sampleRate = audioBuffer.sampleRate;
        const length = audioBuffer.length * numCh * 2 + 44;
        const buffer = new ArrayBuffer(length);
        const view = new DataView(buffer);
        const writeStr = (off, str) => {
            for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i));
        };
        writeStr(0, 'RIFF');
        view.setUint32(4, length - 8, true);
        writeStr(8, 'WAVE');
        writeStr(12, 'fmt ');
        view.setUint32(16, 16, true);
        view.setUint16(20, 1, true);
        view.setUint16(22, numCh, true);
        view.setUint32(24, sampleRate, true);
        view.setUint32(28, sampleRate * numCh * 2, true);
        view.setUint16(32, numCh * 2, true);
        view.setUint16(34, 16, true);
        writeStr(36, 'data');
        view.setUint32(40, audioBuffer.length * numCh * 2, true);

        const chans = [];
        for (let c = 0; c < numCh; c++) chans.push(audioBuffer.getChannelData(c));
        let offset = 44;
        for (let i = 0; i < audioBuffer.length; i++) {
            for (let c = 0; c < numCh; c++) {
                const s = Math.max(-1, Math.min(1, chans[c][i]));
                view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
                offset += 2;
            }
        }
        return new Blob([buffer], { type: 'audio/wav' });
    }

    async function toBlobURL(url, mimeType) {
        const resp = await fetch(url);
        if (!resp.ok) throw new Error(`Failed to download engine asset (${resp.status})`);
        const buf = await resp.arrayBuffer();
        return URL.createObjectURL(new Blob([buf], { type: mimeType }));
    }

    async function ensureFfmpeg(item) {
        if (state.ffmpegInstance) return state.ffmpegInstance;
        if (state.ffmpegLoading) return state.ffmpegLoading;

        state.ffmpegLoading = (async () => {
            try {
                setRowStatus(item, 'working', 'Loading FFmpeg engine...', 15);
                await loadScript('ffmpeg');
                const { FFmpeg } = window.FFmpegWASM || {};
                if (!FFmpeg) throw new Error('FFmpeg engine failed to initialize.');
                const ff = new FFmpeg();
                state.ffmpegLogTail = [];
                ff.on('log', ({ message }) => {
                    if (message) {
                        state.ffmpegLogTail.push(message);
                        if (state.ffmpegLogTail.length > 30) state.ffmpegLogTail.shift();
                    }
                });
                const [classWorkerURL, coreURL, wasmURL] = await Promise.all([
                    toBlobURL(CDN_URLS.ffmpegWorker, 'text/javascript'),
                    toBlobURL(CDN_URLS.ffmpegCore, 'text/javascript'),
                    toBlobURL(CDN_URLS.ffmpegWasm, 'application/wasm')
                ]);
                await ff.load({ classWorkerURL, coreURL, wasmURL });
                state.ffmpegInstance = ff;
                return ff;
            } catch (err) {
                state.ffmpegLoading = null;
                state.ffmpegInstance = null;
                throw err;
            }
        })();
        return state.ffmpegLoading;
    }

    async function convertWithFfmpeg(item, src, dst) {
        const ff = await ensureFfmpeg(item);
        const inFile = `input_${item.id}.${src}`;
        const outFile = `output_${item.id}.${dst}`;
        setRowStatus(item, 'working', 'Transcoding media...', 35);
        state.ffmpegLogTail = [];

        const onProgress = ({ progress }) => {
            if (typeof progress === 'number' && !isNaN(progress)) {
                const pct = Math.max(35, Math.min(95, Math.round(35 + progress * 60)));
                item.progress = pct;
                item.statusLabel = `Converting ${pct}%`;
                const bar = document.querySelector(`[data-row-id="${item.id}"] .progress-mini-fill`);
                const pill = document.querySelector(`[data-row-id="${item.id}"] .status-pill`);
                if (bar) bar.style.width = `${pct}%`;
                if (pill) pill.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Converting ${pct}%`;
            }
        };
        ff.on('progress', onProgress);

        try {
            const bytes = new Uint8Array(await item.file.arrayBuffer());
            await ff.writeFile(inFile, bytes);

            const isAudioInput = FORMAT_CATEGORIES.audio.includes(src);
            const isVideoTarget = VIDEO_TARGETS.includes(dst) && dst !== 'gif';
            const bps = `${item.options.audioBitrate || 192}k`;

            let args = [];
            if (isAudioInput && isVideoTarget) {
                args = ['-f', 'lavfi', '-i', 'color=c=0x121317:s=1280x720:r=1', '-i', inFile, '-shortest'];
                if (dst === 'webm') {
                    args.push('-c:v', 'libvpx', '-b:v', '400k', '-c:a', 'libvorbis', outFile);
                } else {
                    args.push('-c:v', 'libx264', '-tune', 'stillimage', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', bps, outFile);
                }
            } else {
                args = ['-i', inFile];
                if (dst === 'mp3') {
                    args.push('-vn', '-c:a', 'libmp3lame', '-b:a', bps, outFile);
                } else if (dst === 'wav') {
                    args.push('-vn', '-c:a', 'pcm_s16le', outFile);
                } else if (dst === 'aac') {
                    args.push('-vn', '-c:a', 'aac', '-b:a', bps, '-f', 'adts', outFile);
                } else if (dst === 'm4a') {
                    args.push('-vn', '-c:a', 'aac', '-b:a', bps, '-f', 'ipod', outFile);
                } else if (dst === 'flac') {
                    args.push('-vn', '-c:a', 'flac', outFile);
                } else if (dst === 'aiff') {
                    args.push('-vn', '-c:a', 'pcm_s16be', '-f', 'aiff', outFile);
                } else if (dst === 'ogg') {
                    args.push('-vn', '-c:a', 'libvorbis', '-q:a', '5', outFile);
                } else if (dst === 'opus') {
                    args.push('-vn', '-c:a', 'libopus', '-b:a', bps, outFile);
                } else if (dst === 'wma') {
                    args.push('-vn', '-c:a', 'wmav2', '-b:a', bps, '-f', 'asf', outFile);
                } else if (dst === 'gif') {
                    args.push('-vf', 'fps=12,scale=480:-1:flags=lanczos', outFile);
                } else if (dst === 'webm') {
                    args.push('-c:v', 'libvpx', '-crf', '30', '-b:v', '1M', '-c:a', 'libvorbis', outFile);
                } else if (dst === 'mp4' || dst === 'mov' || dst === 'mkv') {
                    args.push('-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', bps, outFile);
                } else if (dst === 'avi') {
                    args.push('-c:v', 'mpeg4', '-q:v', '5', '-c:a', 'libmp3lame', '-b:a', bps, outFile);
                } else if (dst === 'flv') {
                    args.push('-c:v', 'flv1', '-ar', '44100', '-c:a', 'libmp3lame', '-b:a', bps, outFile);
                } else {
                    args.push(outFile);
                }
            }

            const exitCode = await ff.exec(args);
            if (exitCode !== 0) {
                const logStr = (state.ffmpegLogTail || []).join('\n');
                if (/does not contain any stream|Output file #0 does not contain/i.test(logStr)) {
                    throw new Error('This video file has no audio track to extract.');
                }
                throw new Error(`FFmpeg conversion error (code ${exitCode})`);
            }

            const data = await ff.readFile(outFile);
            const mimeMap = {
                mp4: 'video/mp4',
                webm: 'video/webm',
                mov: 'video/quicktime',
                mkv: 'video/x-matroska',
                avi: 'video/x-msvideo',
                flv: 'video/x-flv',
                gif: 'image/gif',
                mp3: 'audio/mpeg',
                wav: 'audio/wav',
                aac: 'audio/aac',
                m4a: 'audio/mp4',
                flac: 'audio/flac',
                aiff: 'audio/aiff',
                ogg: 'audio/ogg',
                opus: 'audio/opus',
                wma: 'audio/x-ms-wma'
            };
            return new Blob([data.buffer], { type: mimeMap[dst] || 'application/octet-stream' });
        } finally {
            ff.off('progress', onProgress);
            try { await ff.deleteFile(inFile); } catch (_) {}
            try { await ff.deleteFile(outFile); } catch (_) {}
        }
    }

    async function captureVideoFrame(item, dst) {
        setRowStatus(item, 'working', 'Capturing video frame...', 45);
        return new Promise((resolve, reject) => {
            const url = URL.createObjectURL(item.file);
            const video = document.createElement('video');
            video.muted = true;
            video.playsInline = true;
            video.preload = 'metadata';

            const cleanup = () => URL.revokeObjectURL(url);

            video.onloadeddata = () => {
                const seekTo = video.duration && video.duration > 1 ? 0.5 : 0;
                video.currentTime = seekTo;
            };
            video.onseeked = () => {
                const canvas = document.createElement('canvas');
                canvas.width = video.videoWidth || 1280;
                canvas.height = video.videoHeight || 720;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
                const mime = dst === 'jpg' ? 'image/jpeg' : dst === 'webp' ? 'image/webp' : 'image/png';
                canvas.toBlob((blob) => {
                    cleanup();
                    if (blob) resolve(blob);
                    else reject(new Error('Could not export video frame.'));
                }, mime, (item.options.quality || 92) / 100);
            };
            video.onerror = () => {
                cleanup();
                reject(new Error('Browser could not decode this video format for frame capture.'));
            };
            video.src = url;
        });
    }

    // ------------------------------------------------------------------
    // 11. Archive (ZIP Pack / Extract)
    // ------------------------------------------------------------------
    async function convertToZip(items) {
        await loadScript('jszip');
        const zip = new window.JSZip();
        for (const it of items) {
            if (it.outputBlob) {
                zip.file(it.outputName, it.outputBlob);
            } else {
                zip.file(it.name, it.file);
            }
        }
        return zip.generateAsync({ type: 'blob' });
    }

    async function extractZipFile(item) {
        setRowStatus(item, 'working', 'Unzipping...', 45);
        await loadScript('jszip');
        const zip = await window.JSZip.loadAsync(await item.file.arrayBuffer());
        const out = [];
        const entries = Object.values(zip.files).filter((e) => !e.dir);
        for (const entry of entries) {
            const blob = await entry.async('blob');
            out.push({ name: entry.name, blob, size: blob.size });
        }
        return out;
    }

    async function downloadAllAsZip() {
        const doneItems = state.files.filter((f) => f.status === 'done' && f.outputBlob);
        if (!doneItems.length) return;
        showToast('Creating ZIP archive...');
        const blob = await convertToZip(doneItems);
        triggerDownload(blob, 'VidSavor_Converted_Files.zip');
    }

    // ------------------------------------------------------------------
    // 12. Pure-JS Text / Data Parsers & Serializers
    // ------------------------------------------------------------------
    function parseDelimited(text, sep) {
        const rows = [];
        let row = [];
        let cell = '';
        let inQuotes = false;
        for (let i = 0; i < text.length; i++) {
            const c = text[i];
            const next = text[i + 1];
            if (c === '"') {
                if (inQuotes && next === '"') {
                    cell += '"';
                    i++;
                } else {
                    inQuotes = !inQuotes;
                }
            } else if (c === sep && !inQuotes) {
                row.push(cell);
                cell = '';
            } else if ((c === '\n' || c === '\r') && !inQuotes) {
                if (c === '\r' && next === '\n') i++;
                row.push(cell);
                if (row.some((x) => x !== '')) rows.push(row);
                row = [];
                cell = '';
            } else {
                cell += c;
            }
        }
        row.push(cell);
        if (row.some((x) => x !== '')) rows.push(row);
        return rows;
    }

    function serializeDelimited(rows, sep) {
        return (rows || []).map((r) => r.map((cell) => {
            const s = cell == null ? '' : String(cell);
            return (s.includes(sep) || s.includes('"') || s.includes('\n'))
                ? `"${s.replace(/"/g, '""')}"`
                : s;
        }).join(sep)).join('\n');
    }

    function rowsToObjects(rows) {
        if (!rows || !rows.length) return [];
        const headers = rows[0];
        return rows.slice(1).map((r) => {
            const obj = {};
            headers.forEach((h, i) => { obj[h || `col_${i + 1}`] = r[i] ?? ''; });
            return obj;
        });
    }

    function objectsToRows(arr) {
        if (!Array.isArray(arr) || !arr.length) return [];
        const keys = Array.from(new Set(arr.flatMap((item) => (item && typeof item === 'object') ? Object.keys(item) : ['value'])));
        const rows = [keys];
        arr.forEach((item) => {
            rows.push(keys.map((k) => {
                const v = (item && typeof item === 'object') ? item[k] : item;
                return (v && typeof v === 'object') ? JSON.stringify(v) : (v ?? '');
            }));
        });
        return rows;
    }

    function rowsToMarkdownTable(rows) {
        if (!rows || !rows.length) return '';
        const h = rows[0].map((c) => String(c || '').replace(/\|/g, '\\|'));
        const sep = h.map(() => '---');
        const body = rows.slice(1).map((r) => '| ' + r.map((c) => String(c ?? '').replace(/\|/g, '\\|')).join(' | ') + ' |');
        return ['| ' + h.join(' | ') + ' |', '| ' + sep.join(' | ') + ' |', ...body].join('\n');
    }

    function rowsToHtmlTable(rows) {
        if (!rows || !rows.length) return '<table></table>';
        const ths = rows[0].map((c) => `<th>${escapeHtml(c)}</th>`).join('');
        const trs = rows.slice(1).map((r) => `<tr>${r.map((c) => `<td>${escapeHtml(c)}</td>`).join('')}</tr>`).join('\n');
        return `<table><thead><tr>${ths}</tr></thead><tbody>\n${trs}\n</tbody></table>`;
    }

    function parseHtmlTable(html) {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        const trs = Array.from(doc.querySelectorAll('tr'));
        if (!trs.length) return [['text'], [htmlToText(html)]];
        return trs.map((tr) => Array.from(tr.querySelectorAll('th,td')).map((c) => c.textContent.trim()));
    }

    function toSimpleXml(data) {
        const items = Array.isArray(data) ? data : [data];
        const body = items.map((item) => {
            if (!item || typeof item !== 'object') return `  <item>${escapeHtml(item)}</item>`;
            const fields = Object.entries(item).map(([k, v]) => {
                const tag = k.replace(/[^a-zA-Z0-9_-]/g, '_') || 'field';
                return `    <${tag}>${escapeHtml(typeof v === 'object' ? JSON.stringify(v) : v)}</${tag}>`;
            }).join('\n');
            return `  <item>\n${fields}\n  </item>`;
        }).join('\n');
        return `<?xml version="1.0" encoding="UTF-8"?>\n<root>\n${body}\n</root>`;
    }

    function parseSimpleXml(xmlText) {
        const doc = new DOMParser().parseFromString(xmlText, 'application/xml');
        const root = doc.documentElement;
        if (!root) return {};
        const children = Array.from(root.children);
        if (!children.length) return { [root.tagName]: root.textContent.trim() };
        return children.map((el) => {
            if (!el.children.length) return { [el.tagName]: el.textContent.trim() };
            const obj = {};
            Array.from(el.children).forEach((sub) => { obj[sub.tagName] = sub.textContent.trim(); });
            return obj;
        });
    }

    function toSimpleYaml(data, indent = 0) {
        const pad = ' '.repeat(indent);
        if (Array.isArray(data)) {
            return data.map((item) => {
                if (item && typeof item === 'object') {
                    const lines = Object.entries(item).map(([k, v], idx) =>
                        `${idx === 0 ? pad + '- ' : pad + '  '}${k}: ${typeof v === 'object' ? JSON.stringify(v) : v}`
                    );
                    return lines.join('\n');
                }
                return `${pad}- ${item}`;
            }).join('\n');
        }
        if (data && typeof data === 'object') {
            return Object.entries(data).map(([k, v]) => {
                if (v && typeof v === 'object') return `${pad}${k}:\n${toSimpleYaml(v, indent + 2)}`;
                return `${pad}${k}: ${v}`;
            }).join('\n');
        }
        return `${pad}${data}`;
    }

    function parseSimpleYaml(text) {
        const lines = text.replace(/\r\n/g, '\n').split('\n').filter((l) => l.trim() && !l.trim().startsWith('#'));
        const list = [];
        let cur = null;
        let isArray = false;
        const rootObj = {};

        for (const line of lines) {
            if (line.trim().startsWith('- ')) {
                isArray = true;
                if (cur) list.push(cur);
                const rest = line.trim().slice(2);
                const colon = rest.indexOf(':');
                if (colon > -1) {
                    cur = { [rest.slice(0, colon).trim()]: rest.slice(colon + 1).trim() };
                } else {
                    cur = { value: rest.trim() };
                }
            } else {
                const colon = line.indexOf(':');
                if (colon > -1) {
                    const k = line.slice(0, colon).trim();
                    const v = line.slice(colon + 1).trim();
                    if (isArray && cur) cur[k] = v;
                    else rootObj[k] = v;
                }
            }
        }
        if (cur) list.push(cur);
        return isArray ? list : rootObj;
    }

    function markdownToHtml(md) {
        let html = escapeHtml(md)
            .replace(/^### (.*)$/gm, '<h3>$1</h3>')
            .replace(/^## (.*)$/gm, '<h2>$1</h2>')
            .replace(/^# (.*)$/gm, '<h1>$1</h1>')
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`([^`]+)`/g, '<code>$1</code>')
            .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2">$1</a>');
        html = html.split(/\n{2,}/).map((blk) => {
            if (/^<h[1-3]>/.test(blk)) return blk;
            return `<p>${blk.replace(/\n/g, '<br>')}</p>`;
        }).join('\n');
        return html;
    }

    function htmlToMarkdown(html) {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        doc.querySelectorAll('script,style').forEach((n) => n.remove());
        let text = doc.body.innerHTML;
        text = text
            .replace(/<h1[^>]*>(.*?)<\/h1>/gi, '# $1\n\n')
            .replace(/<h2[^>]*>(.*?)<\/h2>/gi, '## $1\n\n')
            .replace(/<h3[^>]*>(.*?)<\/h3>/gi, '### $1\n\n')
            .replace(/<(strong|b)[^>]*>(.*?)<\/\1>/gi, '**$2**')
            .replace(/<(em|i)[^>]*>(.*?)<\/\1>/gi, '*$2*')
            .replace(/<li[^>]*>(.*?)<\/li>/gi, '- $1\n')
            .replace(/<p[^>]*>(.*?)<\/p>/gi, '$1\n\n')
            .replace(/<br\s*\/?>/gi, '\n')
            .replace(/<[^>]+>/g, '');
        const txt = document.createElement('textarea');
        txt.innerHTML = text;
        return txt.value.replace(/\n{3,}/g, '\n\n').trim();
    }

    function htmlToText(html) {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        return (doc.body && doc.body.textContent) ? doc.body.textContent.trim() : '';
    }

    function wrapHtmlDocument(title, body) {
        return `<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<title>${escapeHtml(title)}</title>\n<style>body{font-family:system-ui,sans-serif;max-width:860px;margin:40px auto;padding:0 20px;line-height:1.6;color:#111}table{border-collapse:collapse;width:100%}th,td{border:1px solid #ddd;padding:8px 10px;text-align:left}th{background:#f5f5f5}</style>\n</head>\n<body>\n${body}\n</body>\n</html>`;
    }

    // ------------------------------------------------------------------
    // 13. Modals (Settings & Preview) + URL Import + Clipboard Paste
    // ------------------------------------------------------------------
    function openSettingsModal(id) {
        const item = state.files.find((f) => f.id === id);
        if (!item) return;
        state.activeModalId = id;
        document.getElementById('optTitle').textContent = `Options: ${item.name}`;
        document.getElementById('optQuality').value = item.options.quality;
        document.getElementById('optQualityVal').textContent = `${item.options.quality}%`;
        document.getElementById('optWidth').value = item.options.width || '';
        document.getElementById('optHeight').value = item.options.height || '';
        document.getElementById('optAudioBitrate').value = item.options.audioBitrate || 192;
        dom.settingsBackdrop.classList.add('open');
    }

    function saveSettingsModal() {
        const item = state.files.find((f) => f.id === state.activeModalId);
        if (item) {
            item.options.quality = parseInt(document.getElementById('optQuality').value, 10) || 92;
            item.options.width = document.getElementById('optWidth').value.trim();
            item.options.height = document.getElementById('optHeight').value.trim();
            item.options.audioBitrate = parseInt(document.getElementById('optAudioBitrate').value, 10) || 192;
            if (item.status === 'done') setRowStatus(item, 'ready', 'Ready', 0);
        }
        dom.settingsBackdrop.classList.remove('open');
    }

    async function openPreviewModal(id) {
        const item = state.files.find((f) => f.id === id);
        if (!item) return;
        const body = document.getElementById('previewModalBody');
        document.getElementById('previewModalTitle').textContent = item.outputName || item.name;

        if (item.extractedFiles) {
            body.innerHTML = `
                <div style="text-align:left;">
                    <p style="margin-bottom:12px;color:#5f6368;font-size:13px;">Extracted ${item.extractedFiles.length} file(s) from archive:</p>
                    <div style="max-height:50vh;overflow:auto;border:1px solid #e8eaed;border-radius:12px;">
                        ${item.extractedFiles.map((ef, idx) => `
                            <div style="display:flex;align-items:center;justify-content:space-between;padding:10px 14px;border-bottom:1px solid #f1f3f4;">
                                <span style="font-size:13px;font-weight:600;word-break:break-all;">${escapeHtml(ef.name)} <small style="color:#80868b;">(${formatBytes(ef.size)})</small></span>
                                <button type="button" class="btn-row-download" data-extract-idx="${idx}" data-item-id="${item.id}" style="padding:5px 12px;font-size:12px;">Download</button>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
            body.querySelectorAll('[data-extract-idx]').forEach((btn) => {
                btn.addEventListener('click', () => {
                    const ef = item.extractedFiles[parseInt(btn.dataset.extractIdx, 10)];
                    if (ef) triggerDownload(ef.blob, ef.name.split('/').pop());
                });
            });
            dom.previewBackdrop.classList.add('open');
            return;
        }

        if (!item.outputBlob) return;
        const ext = item.target;
        const url = URL.createObjectURL(item.outputBlob);
        if (['png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif', 'ico'].includes(ext)) {
            body.innerHTML = `<img src="${url}" alt="Converted preview">`;
        } else if (['mp3', 'wav', 'ogg'].includes(ext)) {
            body.innerHTML = `<audio controls src="${url}" style="width:100%;"></audio>`;
        } else if (['mp4', 'webm'].includes(ext)) {
            body.innerHTML = `<video controls src="${url}"></video>`;
        } else {
            const text = await item.outputBlob.text();
            body.innerHTML = `<pre>${escapeHtml(text.slice(0, 12000))}</pre>`;
        }
        dom.previewBackdrop.classList.add('open');
    }

    async function importFromUrl() {
        const raw = (dom.urlInput.value || '').trim();
        if (!raw) return;
        try {
            dom.urlFetchBtn.disabled = true;
            dom.urlFetchBtn.textContent = 'Fetching...';
            const res = await fetch(raw);
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const blob = await res.blob();
            const urlName = raw.split('?')[0].split('/').pop() || 'imported_file';
            const file = new File([blob], urlName, { type: blob.type });
            addFiles([file]);
            dom.urlInput.value = '';
            dom.urlBar.classList.remove('open');
            showToast(`Loaded ${file.name}`);
        } catch (err) {
            showToast('Could not fetch URL directly (CORS or network restriction). Download the file first and drop it above.');
        } finally {
            dom.urlFetchBtn.disabled = false;
            dom.urlFetchBtn.textContent = 'Import';
        }
    }

    async function pasteFromClipboard() {
        try {
            if (navigator.clipboard && navigator.clipboard.read) {
                const items = await navigator.clipboard.read();
                const files = [];
                for (const ci of items) {
                    const imgType = ci.types.find((t) => t.startsWith('image/'));
                    if (imgType) {
                        const blob = await ci.getType(imgType);
                        const ext = imgType.split('/')[1] || 'png';
                        files.push(new File([blob], `pasted_image_${Date.now()}.${ext}`, { type: imgType }));
                    }
                }
                if (files.length) {
                    addFiles(files);
                    return;
                }
            }
            const txt = await navigator.clipboard.readText();
            if (txt) {
                const isJson = txt.trim().startsWith('{') || txt.trim().startsWith('[');
                const ext = isJson ? 'json' : 'txt';
                addFiles([new File([txt], `pasted_note_${Date.now()}.${ext}`, { type: 'text/plain' })]);
                return;
            }
        } catch (_) {
            showToast('Press Ctrl+V (or Cmd+V) directly on the page to paste an image or text.');
        }
    }

    function showToast(msg) {
        let el = document.getElementById('convToast');
        if (!el) {
            el = document.createElement('div');
            el.id = 'convToast';
            el.style.cssText = 'position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:#121317;color:#fff;padding:11px 20px;border-radius:999px;font-size:13.5px;font-weight:600;z-index:10000;box-shadow:0 12px 30px rgba(0,0,0,0.25);opacity:0;transition:opacity 0.2s;';
            document.body.appendChild(el);
        }
        el.textContent = msg;
        el.style.opacity = '1';
        clearTimeout(el._timer);
        el._timer = setTimeout(() => { el.style.opacity = '0'; }, 3500);
    }

    // ------------------------------------------------------------------
    // 14. Directory Grid & Query/Hash Pair Pre-Selection
    // ------------------------------------------------------------------
    function renderDirectory(filterCat = 'all') {
        if (!dom.formatsGrid) return;
        const items = filterCat === 'all'
            ? POPULAR_CATALOG
            : POPULAR_CATALOG.filter((c) => c.cat.toLowerCase() === filterCat.toLowerCase());

        dom.formatsGrid.innerHTML = items.map((c) => `
            <div class="format-card">
                <div class="format-card-top">
                    <span class="format-ext-badge">${c.ext}</span>
                    <span class="format-cat-tag">${c.cat}</span>
                </div>
                <h3>${c.ext} Converter</h3>
                <p>${c.desc}</p>
                <div class="format-pair-links">
                    ${c.pairs.map(([a, b]) => `
                        <button type="button" class="format-pair-btn" data-pair-from="${a}" data-pair-to="${b}">
                            ${a.toUpperCase()} &rarr; ${b.toUpperCase()}
                        </button>
                    `).join('')}
                </div>
            </div>
        `).join('');
    }

    function updateHeroCards() {
        if (!dom.pairFromLabel || !dom.pairToLabel) return;
        const f = state.preferredFrom;
        const t = state.preferredTo;
        dom.pairFromLabel.textContent = f === 'any' ? 'ANY FILE' : f.toUpperCase();
        dom.pairToLabel.textContent = t === 'auto' ? 'AUTO' : (t === 'extract' ? 'EXTRACT' : t.toUpperCase());

        if (dom.pairFromIcon) {
            dom.pairFromIcon.className = (f === 'any' ? 'fa-solid fa-file' : getIconMeta(f).icon) + ' fmt-card-icon';
        }
        if (dom.pairToIcon) {
            dom.pairToIcon.className = (t === 'auto' ? 'fa-solid fa-wand-magic-sparkles' : getIconMeta(t).icon) + ' fmt-card-icon';
        }
    }

    function applyPairSelection(fromFmt, toFmt) {
        if (fromFmt) state.preferredFrom = fromFmt.toLowerCase();
        if (toFmt) state.preferredTo = toFmt.toLowerCase();
        updateHeroCards();

        // Apply to queued ready files where compatible
        state.files.forEach((f) => {
            if (f.status === 'ready') {
                const avail = getAvailableTargets(f.ext);
                if (avail.includes(state.preferredTo)) f.target = state.preferredTo;
            }
        });
        renderQueue();
    }

    // ------------------------------------------------------------------
    // 15. Searchable Categorized Format Picker Popover
    // ------------------------------------------------------------------
    function getFilteredPickerGroups(allowedList) {
        if (!allowedList) return PICKER_CATEGORIES;
        const allowedSet = new Set(allowedList);
        return PICKER_CATEGORIES
            .map((grp) => ({
                id: grp.id,
                label: grp.label,
                formats: grp.formats.filter((fmt) => allowedSet.has(fmt))
            }))
            .filter((grp) => grp.formats.length > 0);
    }

    function openFormatPicker(triggerEl, context) {
        if (!dom.pickerPopover || !triggerEl) return;
        const groups = getFilteredPickerGroups(context.allowedList);
        let defaultCat = groups[0] ? groups[0].id : 'Audio';
        if (context.selected) {
            const matchGrp = groups.find((g) => g.formats.includes(context.selected));
            if (matchGrp) defaultCat = matchGrp.id;
        }
        state.pickerContext = { ...context, groups, activeCat: defaultCat };
        dom.pickerSearch.value = '';
        renderPickerPopover();

        // Position near trigger safely inside viewport
        const rect = triggerEl.getBoundingClientRect();
        const popW = Math.min(440, window.innerWidth * 0.94);
        let left = rect.left;
        if (left + popW > window.innerWidth - 12) {
            left = Math.max(12, window.innerWidth - popW - 12);
        }
        let top = rect.bottom + 8;
        if (top + 350 > window.innerHeight && rect.top > 360) {
            top = Math.max(12, rect.top - 355);
        }
        dom.pickerPopover.style.left = `${left}px`;
        dom.pickerPopover.style.top = `${top}px`;
        dom.pickerPopover.classList.add('open');
        setTimeout(() => dom.pickerSearch.focus(), 30);
    }

    function closeFormatPicker() {
        if (dom.pickerPopover) dom.pickerPopover.classList.remove('open');
        state.pickerContext = null;
    }

    function renderPickerPopover() {
        const ctx = state.pickerContext;
        if (!ctx) return;
        const query = (dom.pickerSearch.value || '').trim().toLowerCase();

        // Render left categories
        dom.pickerSidebar.innerHTML = ctx.groups.map((grp) => `
            <button type="button" class="fmt-cat-item ${!query && ctx.activeCat === grp.id ? 'active' : ''}" data-pick-cat="${grp.id}">
                <span>${grp.label}</span>
                <i class="fa-solid fa-chevron-right" style="font-size:10px;opacity:0.6;"></i>
            </button>
        `).join('');

        // Gather visible formats (search across all categories when typing!)
        let formats = [];
        if (query) {
            formats = Array.from(new Set(ctx.groups.flatMap((g) => g.formats))).filter((f) => f.includes(query));
        } else {
            const activeGrp = ctx.groups.find((g) => g.id === ctx.activeCat) || ctx.groups[0];
            formats = activeGrp ? activeGrp.formats : [];
        }

        if (!formats.length) {
            dom.pickerGrid.innerHTML = `<div class="fmt-empty-msg">No matching format for "${escapeHtml(query)}"</div>`;
            return;
        }

        dom.pickerGrid.innerHTML = formats.map((fmt) => {
            const label = fmt === 'extract' ? 'EXTRACT' : fmt.toUpperCase();
            const isSel = ctx.selected === fmt;
            return `<button type="button" class="fmt-tile-btn ${isSel ? 'selected' : ''}" data-pick-fmt="${fmt}">${label}</button>`;
        }).join('');
    }

    // ------------------------------------------------------------------
    // 16. Bind Events & Boot
    // ------------------------------------------------------------------
    function bindEvents() {
        dom.selectBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            dom.fileInput.click();
        });
        dom.dropzone.addEventListener('click', (e) => {
            if (e.target.closest('button')) return;
            dom.fileInput.click();
        });
        dom.fileInput.addEventListener('change', () => {
            addFiles(dom.fileInput.files);
            dom.fileInput.value = '';
        });

        ['dragenter', 'dragover'].forEach((evt) => {
            dom.dropzone.addEventListener(evt, (e) => {
                e.preventDefault();
                dom.dropzone.classList.add('drag-over');
            });
        });
        ['dragleave', 'drop'].forEach((evt) => {
            dom.dropzone.addEventListener(evt, (e) => {
                e.preventDefault();
                dom.dropzone.classList.remove('drag-over');
            });
        });
        dom.dropzone.addEventListener('drop', (e) => {
            if (e.dataTransfer && e.dataTransfer.files) addFiles(e.dataTransfer.files);
        });

        dom.addMoreBtn.addEventListener('click', () => dom.fileInput.click());
        dom.clearAllBtn.addEventListener('click', clearAll);
        dom.convertAllBtn.addEventListener('click', async () => {
            const pending = state.files.filter((f) => f.status === 'ready' || f.status === 'error');
            for (const item of pending) {
                await convertSingleItem(item);
            }
        });
        dom.downloadZipBtn.addEventListener('click', downloadAllAsZip);
        if (dom.mergePdfBtn) dom.mergePdfBtn.addEventListener('click', mergeAllPdfs);
        if (dom.mergeAvBtn) dom.mergeAvBtn.addEventListener('click', mergeVideoAndAudio);

        dom.pasteClipBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            pasteFromClipboard();
        });
        dom.toggleUrlBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            dom.urlBar.classList.toggle('open');
            if (dom.urlBar.classList.contains('open')) dom.urlInput.focus();
        });
        dom.urlFetchBtn.addEventListener('click', importFromUrl);
        dom.urlInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') importFromUrl();
        });

        document.addEventListener('paste', (e) => {
            if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
            if (e.clipboardData && e.clipboardData.files && e.clipboardData.files.length) {
                addFiles(e.clipboardData.files);
            }
        });

        // Delegate queue row events
        dom.queueList.addEventListener('click', (e) => {
            const btn = e.target.closest('[data-action]');
            if (!btn) return;
            const id = btn.dataset.id;
            const item = state.files.find((f) => f.id === id);
            if (!item) return;

            if (btn.dataset.action === 'convert') {
                convertSingleItem(item);
            } else if (btn.dataset.action === 'download' && item.outputBlob) {
                triggerDownload(item.outputBlob, item.outputName);
            } else if (btn.dataset.action === 'remove') {
                removeFile(id);
            } else if (btn.dataset.action === 'settings') {
                openSettingsModal(id);
            } else if (btn.dataset.action === 'preview') {
                openPreviewModal(id);
            } else if (btn.dataset.action === 'open-row-picker') {
                e.stopPropagation();
                openFormatPicker(btn, {
                    mode: 'row',
                    rowId: item.id,
                    allowedList: getAvailableTargets(item.ext),
                    selected: item.target
                });
            }
        });

        // Hero pair picker buttons
        dom.pairFromBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            openFormatPicker(dom.pairFromBtn, {
                mode: 'heroFrom',
                allowedList: Object.keys(TARGET_MATRIX),
                selected: state.preferredFrom
            });
        });
        dom.pairToBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            const allowed = state.preferredFrom !== 'any'
                ? getAvailableTargets(state.preferredFrom)
                : null;
            openFormatPicker(dom.pairToBtn, {
                mode: 'heroTo',
                allowedList: allowed,
                selected: state.preferredTo
            });
        });
        dom.swapBtn.addEventListener('click', () => {
            const f = state.preferredFrom;
            const t = state.preferredTo;
            if (f !== 'any' && t !== 'auto' && t !== 'extract') applyPairSelection(t, f);
        });

        // Popover interactions
        if (dom.pickerPopover) {
            dom.pickerPopover.addEventListener('click', (e) => {
                // Prevent clicks inside the popover (including re-rendered category buttons) from bubbling to document and closing it
                e.stopPropagation();
            });
        }
        dom.pickerSearch.addEventListener('input', renderPickerPopover);
        dom.pickerSidebar.addEventListener('click', (e) => {
            e.stopPropagation();
            const catBtn = e.target.closest('[data-pick-cat]');
            if (catBtn && state.pickerContext) {
                state.pickerContext.activeCat = catBtn.dataset.pickCat;
                dom.pickerSearch.value = '';
                renderPickerPopover();
            }
        });
        dom.pickerGrid.addEventListener('click', (e) => {
            e.stopPropagation();
            const fmtBtn = e.target.closest('[data-pick-fmt]');
            if (!fmtBtn || !state.pickerContext) return;
            const chosen = fmtBtn.dataset.pickFmt;
            const ctx = state.pickerContext;

            if (ctx.mode === 'row') {
                const item = state.files.find((f) => f.id === ctx.rowId);
                if (item) {
                    item.target = chosen;
                    item.outputBlob = null;
                    setRowStatus(item, 'ready', 'Ready', 0);
                }
            } else if (ctx.mode === 'heroFrom') {
                const avail = getAvailableTargets(chosen);
                const nextTo = avail.includes(state.preferredTo) ? state.preferredTo : (avail[0] || 'auto');
                applyPairSelection(chosen, nextTo);
            } else if (ctx.mode === 'heroTo') {
                applyPairSelection(null, chosen);
            }
            closeFormatPicker();
        });

        document.addEventListener('click', (e) => {
            if (dom.pickerPopover && dom.pickerPopover.classList.contains('open')) {
                if (!e.target.closest('#formatPickerPopover') && !e.target.closest('#pairFromBtn') && !e.target.closest('#pairToBtn') && !e.target.closest('[data-action="open-row-picker"]')) {
                    closeFormatPicker();
                }
            }
            const chip = e.target.closest('[data-pair-from]');
            if (chip) {
                applyPairSelection(chip.dataset.pairFrom, chip.dataset.pairTo);
                window.scrollTo({ top: 0, behavior: 'smooth' });
                showToast(`Selected ${chip.dataset.pairFrom.toUpperCase()} -> ${chip.dataset.pairTo.toUpperCase()}. Drop your file above!`);
            }
            const tab = e.target.closest('.cat-tab-btn');
            if (tab) {
                document.querySelectorAll('.cat-tab-btn').forEach((b) => b.classList.remove('active'));
                tab.classList.add('active');
                renderDirectory(tab.dataset.cat);
            }
        });

        // Modals
        document.getElementById('optQuality').addEventListener('input', (e) => {
            document.getElementById('optQualityVal').textContent = `${e.target.value}%`;
        });
        document.getElementById('optSaveBtn').addEventListener('click', saveSettingsModal);
        document.querySelectorAll('[data-close-modal]').forEach((b) => {
            b.addEventListener('click', () => {
                dom.settingsBackdrop.classList.remove('open');
                dom.previewBackdrop.classList.remove('open');
            });
        });
    }

    document.addEventListener('DOMContentLoaded', () => {
        initDom();
        updateHeroCards();
        renderDirectory('all');
        bindEvents();

        // Support ?from=png&to=jpg or #mp4-to-mp3
        const params = new URLSearchParams(window.location.search);
        if (params.get('from') || params.get('to')) {
            applyPairSelection(params.get('from'), params.get('to'));
        } else if (window.location.hash === '#merge-av') {
            applyPairSelection('mp4', 'mp4');
            showToast('Drop your downloaded Video + Original Audio (M4A/MP3) above, then click Combine Video + Audio!');
        } else if (window.location.hash && window.location.hash.includes('-to-')) {
            const parts = window.location.hash.slice(1).split('-to-');
            if (parts.length === 2) applyPairSelection(parts[0], parts[1]);
        }
    });
})();
