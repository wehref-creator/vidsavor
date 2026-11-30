/**
 * VidSavor Creator Hub - Infinite Media & Sound Engine
 * Powers /sound-effects, /meme-sounds, and /meme-clips
 * Provides true endless infinite scrolling, live server & client search,
 * real audio & video playback, and 1-click downloads with 7-word naming.
 */

(function() {
    'use strict';

    // State management
    let currentAudio = null;
    let currentlyPlayingId = null;
    let activeCardElement = null;

    // Infinite scroll & search states
    let clipsPage = 1;
    let clipsLoading = false;
    let clipsHasMore = true;
    let clipsQuery = '';
    let clipsCategory = 'all';

    let soundsPage = 1;
    let soundsLoading = false;
    let soundsHasMore = true;
    let soundsQuery = '';
    let soundsCategory = 'all';

    // Helper: format clean 7-word download filename
    function formatFilename(title, ext) {
        if (!title) return `vidsavor_media.${ext}`;
        const clean = title.replace(/[^a-zA-Z0-9\s]/g, ' ').trim();
        const words = clean.split(/\s+/).filter(Boolean);
        const first7 = words.slice(0, 7).join('_');
        return `${first7 || 'vidsavor'}_vidsavor.com.${ext}`;
    }

    // =========================================================================
    // 1. REAL AUDIO PLAYBACK ENGINE (MEME SOUNDS & SFX)
    // =========================================================================
    function playSound(soundId, audioSrc) {
        if (!soundId) return;

        // Toggle pause if clicked again
        if (currentlyPlayingId === soundId && currentAudio && !currentAudio.paused) {
            currentAudio.pause();
            currentAudio.currentTime = 0;
            resetPlayingState();
            return;
        }

        // Stop previously playing audio
        if (currentAudio) {
            currentAudio.pause();
            currentAudio.currentTime = 0;
            resetPlayingState();
        }

        let src = audioSrc;
        if (!src) {
            const card = document.querySelector(`[data-sound-id="${soundId}"]`);
            src = card ? card.getAttribute('data-src') : `/static/audio/memes/${soundId}.mp3`;
        }

        const audio = new Audio(src);
        currentAudio = audio;
        currentlyPlayingId = soundId;

        const triggerBtn = document.querySelector(`[data-sound-id="${soundId}"] button`) ||
                           document.querySelector(`[onclick*="playSound('${soundId}'"]`);
        const card = document.querySelector(`[data-sound-id="${soundId}"]`) ||
                     (triggerBtn ? triggerBtn.closest('.sound-card, .soundboard-card') : null);

        activeCardElement = card;

        if (triggerBtn) {
            triggerBtn.classList.add('active');
            const icon = triggerBtn.querySelector('i');
            if (icon && (icon.classList.contains('fa-play') || icon.classList.contains('fa-volume-high'))) {
                icon.className = 'fa-solid fa-pause';
            }
        }
        if (card) {
            card.classList.add('playing');
        }

        audio.play().catch(err => {
            console.warn(`Audio play failed: ${src}`, err);
            resetPlayingState();
        });

        audio.onended = resetPlayingState;
        audio.onerror = () => {
            console.warn(`Audio source error: ${src}`);
            resetPlayingState();
        };
    }

    function resetPlayingState() {
        if (currentlyPlayingId) {
            const triggerBtn = document.querySelector(`[data-sound-id="${currentlyPlayingId}"] button`) ||
                               document.querySelector(`[onclick*="playSound('${currentlyPlayingId}'"]`);
            if (triggerBtn) {
                triggerBtn.classList.remove('active');
                const icon = triggerBtn.querySelector('i');
                if (icon && icon.classList.contains('fa-pause')) {
                    icon.className = 'fa-solid fa-play';
                }
            }
            if (activeCardElement) {
                activeCardElement.classList.remove('playing');
            }
            currentlyPlayingId = null;
            activeCardElement = null;
        }
    }

    // =========================================================================
    // 2. 1-CLICK DOWNLOAD HANDLERS
    // =========================================================================
    function downloadAudio(title, audioSrc) {
        const filename = formatFilename(title, 'mp3');
        const downloadUrl = `/api/proxy-download?url=${encodeURIComponent(audioSrc)}&filename=${encodeURIComponent(filename)}`;
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    }

    function downloadMemeVideo(title, videoUrl) {
        const filename = formatFilename(title, 'mp4');
        const downloadUrl = `/api/proxy-download?url=${encodeURIComponent(videoUrl)}&filename=${encodeURIComponent(filename)}`;
        const a = document.createElement('a');
        a.href = downloadUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    }

    // =========================================================================
    // 3. VIDEO PREVIEWS (HOVER & TAP)
    // =========================================================================
    function bindVideoEvents(card) {
        const video = card.querySelector('video');
        if (!video) return;

        card.addEventListener('mouseenter', () => {
            video.muted = true;
            const p = video.play();
            if (p !== undefined) p.catch(() => {});
        });

        card.addEventListener('mouseleave', () => {
            video.pause();
            video.currentTime = 0;
        });

        const thumbWrap = card.querySelector('.clip-thumb-wrap');
        if (thumbWrap) {
            thumbWrap.addEventListener('click', (e) => {
                if (e.target.closest('button')) return;
                if (video.paused) {
                    video.muted = false;
                    video.play().catch(() => {
                        video.muted = true;
                        video.play().catch(() => {});
                    });
                } else {
                    video.pause();
                }
            });
        }
    }

    // =========================================================================
    // 4. INFINITE SCROLL & LIVE SEARCH: MEME CLIPS
    // =========================================================================
    function createClipCardHTML(c) {
        const cid = c.id || Math.random().toString(36).substring(7);
        const title = c.title || 'Meme Clip';
        const dur = floatToDur(c.duration || 3);
        const mp4 = c.mp4_url || '';
        const thumb = c.thumb_url || '/static/assets/og-image.png';
        const tags = (c.tags || []).join(' ').toLowerCase();
        const tagPills = (c.tags || ['Viral']).slice(0, 2).map(t => `<span class="clip-tag-pill">${t}</span>`).join('');
        const dlTitle = title.replace(/'/g, "\\'");

        return `
        <div class="clip-card" data-category="${c.category || 'all'}" data-title="${title}" data-tags="${tags}">
            <div class="clip-thumb-wrap">
                <video class="clip-video" poster="${thumb}" muted loop playsinline preload="none">
                    <source src="${mp4}" type="video/mp4">
                </video>
                <span class="clip-duration-badge">${dur} • HD</span>
            </div>
            <div class="clip-content">
                <div class="clip-title">${title}</div>
                <div class="clip-tags">${tagPills}</div>
                <button type="button" class="clip-dl-btn" onclick="downloadMemeVideo('${dlTitle}', '${mp4}')"><i class="fa-solid fa-download"></i> Download MP4</button>
            </div>
        </div>`;
    }

    function floatToDur(sec) {
        const m = Math.floor(sec / 60);
        const s = Math.floor(sec % 60);
        return `${m}:${s < 10 ? '0' : ''}${s}`;
    }

    async function fetchClips(isNewSearch = false) {
        const grid = document.getElementById('memeClipsGrid');
        if (!grid || clipsLoading || (!clipsHasMore && !isNewSearch)) return;

        clipsLoading = true;
        if (isNewSearch) {
            clipsPage = 1;
            clipsHasMore = true;
            grid.innerHTML = '<div class="hub-loading-spinner" style="grid-column: 1/-1; text-align: center; padding: 40px; color: #7c3aed;"><i class="fa-solid fa-circle-notch fa-spin fa-2x"></i><p style="margin-top:10px; font-weight:600;">Searching endless meme clips...</p></div>';
        }

        try {
            const url = `/api/clips/search?q=${encodeURIComponent(clipsQuery)}&category=${encodeURIComponent(clipsCategory)}&page=${clipsPage}&limit=24`;
            const resp = await fetch(url);
            const data = await resp.json();

            if (isNewSearch) {
                grid.innerHTML = '';
            }

            if (data.status === 'ok' && data.clips && data.clips.length > 0) {
                data.clips.forEach(c => {
                    const temp = document.createElement('div');
                    temp.innerHTML = createClipCardHTML(c).trim();
                    const card = temp.firstElementChild;
                    grid.appendChild(card);
                    bindVideoEvents(card);
                });

                clipsPage++;
                clipsHasMore = data.has_more !== false;

                const countBadge = document.getElementById('resultsCount');
                if (countBadge) {
                    countBadge.textContent = `${data.total || grid.children.length} Meme Video Clips (Endless Scroll Active)`;
                }
            } else {
                if (isNewSearch) {
                    grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 60px 20px; color: #64748b;"><h3>No clips found for this query</h3><p>Try searching for words like "laugh", "cry", "cat", "pedro", "rage", or browse All Clips.</p></div>';
                }
                clipsHasMore = false;
            }
        } catch (err) {
            console.error('Error loading clips:', err);
        } finally {
            clipsLoading = false;
        }
    }

    // =========================================================================
    // 5. INFINITE SCROLL & LIVE SEARCH: MEME SOUNDS
    // =========================================================================
    const COLOR_PALETTES = [
        'linear-gradient(135deg, #ef4444, #b91c1c)',
        'linear-gradient(135deg, #3b82f6, #1d4ed8)',
        'linear-gradient(135deg, #10b981, #047857)',
        'linear-gradient(135deg, #f59e0b, #d97706)',
        'linear-gradient(135deg, #8b5cf6, #6d28d9)',
        'linear-gradient(135deg, #ec4899, #be185d)',
        'linear-gradient(135deg, #06b6d4, #0e7490)',
        'linear-gradient(135deg, #6366f1, #4338ca)'
    ];

    function createSoundCardHTML(s, index) {
        const sid = s.id || `snd_${index}_${Math.random().toString(36).substring(7)}`;
        const title = s.title || 'Meme Sound';
        const mp3 = s.mp3_url || `/static/audio/memes/${sid}.mp3`;
        const color = COLOR_PALETTES[index % COLOR_PALETTES.length];
        const dlTitle = title.replace(/'/g, "\\'");

        return `
        <div class="soundboard-card" data-sound-id="${sid}" data-title="${title}" data-src="${mp3}">
            <button type="button" class="soundboard-btn" style="background: ${color};" onclick="playSound('${sid}', '${mp3}')" aria-label="Play ${title}">
                <i class="fa-solid fa-play"></i>
            </button>
            <div class="soundboard-title">${title}</div>
            <div class="soundboard-tag">${s.is_local ? 'HD Local' : 'Viral Trend'}</div>
            <button type="button" class="soundboard-dl-btn" onclick="downloadAudio('${dlTitle}', '${mp3}')"><i class="fa-solid fa-download"></i> MP3</button>
        </div>`;
    }

    async function fetchSounds(isNewSearch = false) {
        const grid = document.getElementById('memeSoundboardGrid');
        if (!grid || soundsLoading || (!soundsHasMore && !isNewSearch)) return;

        soundsLoading = true;
        if (isNewSearch) {
            soundsPage = 1;
            soundsHasMore = true;
            grid.innerHTML = '<div class="hub-loading-spinner" style="grid-column: 1/-1; text-align: center; padding: 40px; color: #7c3aed;"><i class="fa-solid fa-circle-notch fa-spin fa-2x"></i><p style="margin-top:10px; font-weight:600;">Searching infinite soundboard...</p></div>';
        }

        try {
            const url = `/api/meme-sounds/search?q=${encodeURIComponent(soundsQuery)}&category=${encodeURIComponent(soundsCategory)}&page=${soundsPage}&limit=36`;
            const resp = await fetch(url);
            const data = await resp.json();

            if (isNewSearch) {
                grid.innerHTML = '';
            }

            if (data.status === 'ok' && data.sounds && data.sounds.length > 0) {
                const startIndex = grid.children.length;
                data.sounds.forEach((s, i) => {
                    const temp = document.createElement('div');
                    temp.innerHTML = createSoundCardHTML(s, startIndex + i).trim();
                    grid.appendChild(temp.firstElementChild);
                });

                soundsPage++;
                soundsHasMore = true; // Endless stream

                const countBadge = document.getElementById('resultsCount');
                if (countBadge) {
                    countBadge.textContent = `${data.total || grid.children.length} Viral Meme Sounds (Infinite Feed Active)`;
                }
            } else {
                if (isNewSearch) {
                    grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 60px 20px; color: #64748b;"><h3>No meme sounds found</h3><p>Try searching for "aayein", "vine", "fart", "laugh", "anime", or "game".</p></div>';
                }
                soundsHasMore = false;
            }
        } catch (err) {
            console.error('Error loading sounds:', err);
        } finally {
            soundsLoading = false;
        }
    }

    // =========================================================================
    // 6. VIDEO EDITING SOUND EFFECTS LOCAL FILTERING
    // =========================================================================
    function filterSfxCards(category, query) {
        const q = (query || '').toLowerCase().trim();
        const cat = (category || 'all').toLowerCase();

        const cards = document.querySelectorAll('#soundEffectsGrid .sound-card');
        let visibleCount = 0;

        cards.forEach(card => {
            const cardCat = (card.getAttribute('data-category') || '').toLowerCase();
            const cardTitle = (card.getAttribute('data-title') || '').toLowerCase();
            const cardTags = (card.getAttribute('data-tags') || '').toLowerCase();

            const matchesCategory = (cat === 'all' || cardCat.includes(cat));
            const matchesQuery = (!q || cardTitle.includes(q) || cardTags.includes(q));

            if (matchesCategory && matchesQuery) {
                card.style.display = '';
                visibleCount++;
            } else {
                card.style.display = 'none';
            }
        });

        const countBadge = document.getElementById('resultsCount');
        if (countBadge) {
            countBadge.textContent = `${visibleCount} Video Editing Sound Effects Available`;
        }
    }

    // =========================================================================
    // 7. WINDOW SCROLL & EVENT BINDINGS
    // =========================================================================
    let searchDebounceTimer = null;

    function initHub() {
        const searchInput = document.getElementById('hubSearchInput');
        const categoryTabs = document.querySelectorAll('.category-pill');

        const isClipsPage = !!document.getElementById('memeClipsGrid');
        const isSoundsPage = !!document.getElementById('memeSoundboardGrid');
        const isSfxPage = !!document.getElementById('soundEffectsGrid');

        // Infinite scroll listener
        window.addEventListener('scroll', () => {
            if ((window.innerHeight + window.scrollY) >= document.body.offsetHeight - 500) {
                if (isClipsPage && !clipsLoading && clipsHasMore) {
                    fetchClips(false);
                } else if (isSoundsPage && !soundsLoading && soundsHasMore) {
                    fetchSounds(false);
                }
            }
        }, { passive: true });

        // Category Tab clicks
        categoryTabs.forEach(tab => {
            tab.addEventListener('click', () => {
                categoryTabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                const cat = tab.getAttribute('data-cat') || 'all';

                if (isClipsPage) {
                    clipsCategory = cat;
                    fetchClips(true);
                } else if (isSoundsPage) {
                    soundsCategory = cat;
                    fetchSounds(true);
                } else if (isSfxPage) {
                    filterSfxCards(cat, searchInput ? searchInput.value : '');
                }
            });
        });

        // Live Search Input with debounce
        if (searchInput) {
            searchInput.addEventListener('input', (e) => {
                const val = e.target.value.trim();
                clearTimeout(searchDebounceTimer);
                searchDebounceTimer = setTimeout(() => {
                    if (isClipsPage) {
                        clipsQuery = val;
                        fetchClips(true);
                    } else if (isSoundsPage) {
                        soundsQuery = val;
                        fetchSounds(true);
                    } else if (isSfxPage) {
                        const activeTab = document.querySelector('.category-pill.active');
                        const cat = activeTab ? activeTab.getAttribute('data-cat') : 'all';
                        filterSfxCards(cat, val);
                    }
                }, 300);
            });
        }

        // Initialize video event handlers on server-rendered cards
        if (isClipsPage) {
            document.querySelectorAll('.clip-card').forEach(bindVideoEvents);
        }
    }

    // Global exports
    window.playSound = playSound;
    window.downloadAudio = downloadAudio;
    window.downloadMemeVideo = downloadMemeVideo;
    window.VidSavorHub = {
        playSound: playSound,
        downloadAudio: downloadAudio,
        downloadMemeVideo: downloadMemeVideo
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initHub);
    } else {
        initHub();
    }

})();
