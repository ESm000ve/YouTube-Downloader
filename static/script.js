document.addEventListener('DOMContentLoaded', () => {
    // Elements
    const urlInput = document.getElementById('url-input');
    const fetchBtn = document.getElementById('fetch-btn');
    const loadingDiv = document.getElementById('loading');
    const previewSection = document.getElementById('preview-section');
    const errorMsg = document.getElementById('error-message');

    // Playlist Elements
    const playlistSection = document.getElementById('playlist-section');
    const playlistItemsContainer = document.getElementById('playlist-items-container');
    const playlistCountBadge = document.getElementById('playlist-count-badge');
    const selectedCountEl = document.getElementById('selected-count');
    const btnSelectAll = document.getElementById('btn-select-all');
    const btnSelectNone = document.getElementById('btn-select-none');

    // Video Details
    const thumbImg = document.getElementById('video-thumbnail');
    const titleEl = document.getElementById('video-title');
    const authorEl = document.getElementById('video-author');
    const viewsEl = document.getElementById('video-views');
    const dateEl = document.getElementById('video-date');
    const durationEl = document.getElementById('video-duration');
    const emptyState = document.getElementById('empty-state');

    // M3 Floating Label Value Trigger
    function updateInputState(input) {
        if (input.value.trim() !== '') input.classList.add('has-value');
        else input.classList.remove('has-value');
    }
    document.querySelectorAll('.m-text-field input').forEach(input => {
        input.addEventListener('input', () => updateInputState(input));
        updateInputState(input);
        
        // Handle programmatic changes
        const observer = new MutationObserver(() => updateInputState(input));
        observer.observe(input, { attributes: true, attributeFilter: ['value'] });
    });

    // Options
    const fmtVideo = document.getElementById('fmt-video');
    const fmtAudio = document.getElementById('fmt-audio');
    const qualityRow = document.getElementById('quality-row');
    const audioFmtRow = document.getElementById('audio-fmt-row');
    const downloadBtn = document.getElementById('download-btn');

    // Downloads
    const downloadsList = document.getElementById('downloads-list');
    const downloadsSection = document.getElementById('downloads-section');

    // History Elements
    const historySection = document.getElementById('history-section');
    const historyList = document.getElementById('history-list');
    const clearHistoryBtn = document.getElementById('clear-history-btn');

    // Preset Elements
    const presetSelect = document.getElementById('preset-select');
    const btnSavePreset = document.getElementById('btn-save-preset');
    let loadedConfig = null;

    // Destination Elements (Missing)
    const destInput = document.getElementById('dest-input');
    const btnBrowse = document.getElementById('btn-browse');

    let currentUrl = '';
    let isPlaylist = false;
    let totalPlaylistItems = 0;

    // AI Elements
    const aiDescribeContainer = document.getElementById('ai-describe-container');
    const aiDescribeText = document.getElementById('ai-describe-text');
    const chkAiInsights = document.getElementById('chk-ai-insights');

    // Event Listeners
    fetchBtn.addEventListener('click', fetchInfo);
    urlInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') fetchInfo();
    });

    // Smart URL Validation
    function isValidYouTubeUrl(url) {
        return /^(https?:\/\/)?(www\.)?(youtube\.com|youtu\.?be)\/.+$/.test(url);
    }

    urlInput.addEventListener('input', (e) => {
        const url = e.target.value.trim();
        if (!url) {
            hideError();
            return;
        }
        if (isValidYouTubeUrl(url)) {
            hideError();
        } else {
            showError("Please enter a valid YouTube or Playlist URL");
        }
    });

    urlInput.addEventListener('paste', () => {
        setTimeout(() => {
            const url = urlInput.value.trim();
            if (isValidYouTubeUrl(url)) {
                fetchInfo();
            }
        }, 50);
    });

    fmtVideo.addEventListener('change', () => {
        qualityRow.classList.remove('hidden');
        audioFmtRow.classList.add('hidden');
    });

    fmtAudio.addEventListener('change', () => {
        qualityRow.classList.add('hidden');
        audioFmtRow.classList.remove('hidden');
    });

    const chkSubs = document.getElementById('chk-subs');
    const chkTranscript = document.getElementById('chk-transcript');
    const subsLangContainer = document.getElementById('subs-lang-container');
    
    function updateLangDropdownVisibility() {
        const showLang = (chkSubs && chkSubs.checked) || (chkTranscript && chkTranscript.checked);
        if (subsLangContainer) {
            if (showLang) subsLangContainer.classList.remove('hidden');
            else subsLangContainer.classList.add('hidden');
        }
    }
    
    if (chkSubs) chkSubs.addEventListener('change', updateLangDropdownVisibility);
    if (chkTranscript) chkTranscript.addEventListener('change', updateLangDropdownVisibility);
    updateLangDropdownVisibility();

    downloadBtn.addEventListener('click', startDownload);

    // Browse Listener
    if (btnBrowse) {
        btnBrowse.addEventListener('click', pickDirectory);
    }

    btnSelectAll.addEventListener('click', () => setAllPlaylistSelection(true));
    btnSelectNone.addEventListener('click', () => setAllPlaylistSelection(false));

    function fetchInfo() {
        const url = urlInput.value.trim();
        if (!url) return showError("Please enter a URL");

        showLoading(true);
        hideError();
        previewSection.classList.add('hidden');
        playlistSection.classList.add('hidden');

        fetch('/api/info', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url: url })
        })
            .then(response => {
                if (!response.ok) throw new Error("Failed to fetch info");
                return response.json();
            })
            .then(data => {
                currentUrl = url;
                updatePreview(data.info);

                // Handle Playlist
                if (data.info.entries) {
                    isPlaylist = true;
                    renderPlaylist(data.info.entries);
                    // Hide single-video AI description for playlists
                    if (aiDescribeContainer) aiDescribeContainer.classList.add('hidden');
                } else {
                    isPlaylist = false;
                    // Auto-generate AI description for single videos
                    if (chkAiInsights && chkAiInsights.checked) {
                        fetchAiDescription(data.info.title, data.info.uploader || '');
                    }
                    const btnArticle = document.getElementById('btn-generate-article');
                    if (btnArticle) btnArticle.classList.remove('hidden');
                }

                showLoading(false);
                if (emptyState) emptyState.classList.add('hidden');
                previewSection.classList.remove('hidden');
                previewSection.classList.add('m-reveal');
            })
            .catch(err => {
                showLoading(false);
                showError(err.message);
            });
    }

    function updatePreview(info) {
        titleEl.textContent = info.title;
        authorEl.textContent = info.uploader || 'Unknown Channel';

        // Use playlist thumbnail or fallback to first video's thumbnail
        let thumbUrl = info.thumbnail;
        if (!thumbUrl && info.entries && info.entries.length > 0) {
            const firstEntry = info.entries[0];
            thumbUrl = firstEntry.thumbnail || firstEntry.thumbnails?.[0]?.url;
        }

        thumbImg.src = thumbUrl || ''; // Handle missing thumbnail

        // Format view count
        const views = info.view_count;
        viewsEl.textContent = views ? `${new Intl.NumberFormat().format(views)} views` : '';

        dateEl.textContent = info.upload_date ? formatDate(info.upload_date) : '';

        // Duration
        if (info.duration) {
            const mins = Math.floor(info.duration / 60);
            const secs = info.duration % 60;
            durationEl.textContent = `${mins}:${secs.toString().padStart(2, '0')}`;
        } else {
            durationEl.textContent = '';
        }
    }

    function renderPlaylist(entries) {
        playlistItemsContainer.innerHTML = '';
        playlistSection.classList.remove('hidden');
        totalPlaylistItems = entries.length;
        playlistCountBadge.textContent = `${totalPlaylistItems} items`;

        entries.forEach((entry, index) => {
            const i = index + 1; // 1-based index
            const title = entry.title || `Video ${i}`;
            const duration = entry.duration ? formatSeconds(entry.duration) : '--:--';
            // yt-dlp flat playlist extraction usually provides 'thumbnail'
            // or sometimes we might need to fallback
            const thumbUrl = entry.thumbnail || entry.thumbnails?.[0]?.url || '';

            const row = document.createElement('div');
            row.className = 'playlist-item-row';
            row.innerHTML = `
                <div class="item-index">${i}</div>
                <input type="checkbox" id="pl-item-${i}" value="${i}" checked class="pl-checkbox">

                ${thumbUrl ? `<img src="${thumbUrl}" class="playlist-item-thumb" alt="thumb">` : ''}

                <label for="pl-item-${i}" title="${title}">
                    <span class="item-title">${title}</span>
                </label>
                <div class="item-duration">${duration}</div>
            `;
            playlistItemsContainer.appendChild(row);
        });

        // Add listeners to checkboxes to update count
        const checkboxes = playlistItemsContainer.querySelectorAll('.pl-checkbox');
        checkboxes.forEach(cb => {
            cb.addEventListener('change', updateSelectedCount);
        });
        updateSelectedCount();
    }

    function setAllPlaylistSelection(selected) {
        const checkboxes = playlistItemsContainer.querySelectorAll('.pl-checkbox');
        checkboxes.forEach(cb => cb.checked = selected);
        updateSelectedCount();
    }

    function updateSelectedCount() {
        const checkboxes = playlistItemsContainer.querySelectorAll('.pl-checkbox:checked');
        selectedCountEl.textContent = checkboxes.length;
    }

    function getPlaylistSelectionString() {
        if (!isPlaylist) return null;

        const checkboxes = Array.from(playlistItemsContainer.querySelectorAll('.pl-checkbox'));
        const total = checkboxes.length;
        const checked = checkboxes.filter(cb => cb.checked);

        if (checked.length === 0) return null; // None selected
        if (checked.length === total) return null; // All selected (default behavior)

        // Map 1-based indices
        const indices = checked.map(cb => parseInt(cb.value));
        return indices.join(',');
    }

    function getPlaylistSelectedEntries() {
        if (!isPlaylist) return [];
        const rows = Array.from(playlistItemsContainer.querySelectorAll('.playlist-item-row'));
        return rows
            .filter(row => row.querySelector('.pl-checkbox').checked)
            .map(row => ({
                index: parseInt(row.querySelector('.pl-checkbox').value),
                title: row.querySelector('.item-title').textContent.trim(),
                thumbnail: row.querySelector('.playlist-item-thumb')?.src || '',
                duration: row.querySelector('.item-duration')?.textContent.trim() || ''
            }));
    }

    function pickDirectory() {
        btnBrowse.disabled = true;
        btnBrowse.style.opacity = '0.5';

        fetch('/api/pick-directory', { method: 'POST' })
            .then(res => res.json())
            .then(data => {
                btnBrowse.disabled = false;
                btnBrowse.style.opacity = '1';

                if (data.path) {
                    destInput.value = data.path;
                } else if (data.error) {
                    showError("Start UI Error: " + data.error);
                }
            })
            .catch(err => {
                btnBrowse.disabled = false;
                btnBrowse.style.opacity = '1';
                console.error(err);
            });
    }

    function startDownload() {
        if (!currentUrl) {
            return showError("Please enter a URL and click 'Fetch' before downloading.");
        }

        const formatType = fmtVideo.checked ? 'video' : 'audio';

        // Playlist Selection
        let playlistItems = null;
        let playlist_entries = [];
        if (isPlaylist) {
            playlistItems = getPlaylistSelectionString();
            playlist_entries = getPlaylistSelectedEntries();
            if (playlist_entries.length === 0) {
                return showError("Please select at least one video from the playlist.");
            }
        }

        downloadBtn.disabled = true;
        downloadBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Starting...';
        document.querySelector('.m-input-action-row').classList.remove('error');
        hideError();

        // Handle Smart Rename
        const chkRename = document.getElementById('chk-ai-rename');
        if (chkRename && chkRename.checked && !isPlaylist) {
            fetch('/api/smart-rename', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: titleEl.textContent?.trim(), channel: authorEl.textContent?.trim() })
            })
            .then(res => res.json())
            .then(data => {
                if (data.clean_name) {
                    executeDownload(formatType, playlistItems, playlist_entries, data.clean_name);
                } else {
                    executeDownload(formatType, playlistItems, playlist_entries, null);
                }
            })
            .catch(() => executeDownload(formatType, playlistItems, playlist_entries, null));
        } else {
            executeDownload(formatType, playlistItems, playlist_entries, null);
        }
    }

    function executeDownload(formatType, playlistItems, playlist_entries, customFilename) {
        const payload = {
            url: currentUrl,
            title: isPlaylist ? `Playlist (${playlist_entries.length} items)` : (customFilename || titleEl.textContent?.trim() || 'Video'),
            playlist_entries: playlist_entries,
            options: {
                format_type: formatType,
                quality: document.getElementById('quality-select').value,
                audio_format: document.getElementById('audio-fmt-select').value,
                output_dir: destInput.value,
                playlist_items: playlistItems,
                is_single_video: !isPlaylist,
                custom_filename: customFilename,
                advanced: {
                    write_thumbnail: document.getElementById('chk-thumb').checked,
                    write_metadata: document.getElementById('chk-meta').checked,
                    embed_thumbnail: document.getElementById('chk-embed-thumb').checked,
                    use_playlist_subfolder: document.getElementById('chk-playlist-folder') ? document.getElementById('chk-playlist-folder').checked : false,
                    download_transcript: document.getElementById('chk-transcript') ? document.getElementById('chk-transcript').checked : false
                },
                subtitles: {
                    enabled: document.getElementById('chk-subs').checked,
                    type: 'auto',
                    format: 'vtt',
                    langs: document.getElementById('subs-lang-input') ? document.getElementById('subs-lang-input').value : 'en'
                }
            }
        };

        fetch('/api/download', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
            .then(res => res.json())
            .then(data => {
                if (data.status === 'started') {
                    const title = isPlaylist ? `Playlist (${totalPlaylistItems} items)` : payload.title;
                    createDownloadItem(data.task_id, title);
                    downloadBtn.disabled = false;
                    downloadBtn.innerHTML = '<i class="fa-solid fa-download"></i> Start Download';
                }
            })
            .catch(err => {
                showError("Failed to start download");
                downloadBtn.disabled = false;
                downloadBtn.innerHTML = '<i class="fa-solid fa-download"></i> Start Download';
            });
    }

    function createDownloadItem(taskId, title) {
        downloadsSection.classList.remove('hidden');

        const item = document.createElement('div');
        item.className = 'download-item m-surface-card m-elevation-2';
        item.style.marginBottom = '12px';
        item.style.padding = '16px';
        item.id = `task-${taskId}`;
        item.innerHTML = `
            <div class="download-header">
                <span class="file-title">${title}</span>
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span class="status-badge">Starting...</span>
                    <button class="btn-cancel-download m-icon-btn" title="Cancel Download" style="width:28px;height:28px;font-size:12px;color:var(--m3-error);background:transparent;border:1px solid var(--m3-error);border-radius:50%;opacity:0.8;">
                        <i class="fa-solid fa-xmark"></i>
                    </button>
                </div>
            </div>
            <div class="progress-bar-container">
                <div class="progress-bar" style="width: 0%"></div>
            </div>
            <div class="download-meta">
                <span class="speed">-- MB/s</span>
                <span class="eta">ETA: --</span>
                <span class="percent">0%</span>
            </div>
            <div class="current-file-info hidden">
                <small>Current File: <span class="current-filename">...</span></small>
            </div>
            <div class="queue-section hidden" style="margin-top: 12px; border-top: 1px solid var(--m3-outline-variant); padding-top: 12px;">
                <button class="btn-toggle-queue m-btn m-btn-text m-label-medium" style="padding: 0; min-height: 32px;">
                    <i class="fa-solid fa-chevron-up"></i> Hide Queue
                </button>
                <div class="download-queue-container" style="margin-top: 8px; max-height: 200px; overflow-y: auto;">
                    <!-- Queue items injected here -->
                </div>
            </div>
        `;
        downloadsList.prepend(item);

        // Wire up queue toggle
        const toggleBtn = item.querySelector('.btn-toggle-queue');
        const queueContainer = item.querySelector('.download-queue-container');
        if (toggleBtn && queueContainer) {
            toggleBtn.addEventListener('click', () => {
                const isHidden = queueContainer.classList.contains('hidden');
                if (isHidden) {
                    queueContainer.classList.remove('hidden');
                    toggleBtn.innerHTML = '<i class="fa-solid fa-chevron-up"></i> Hide Queue';
                } else {
                    queueContainer.classList.add('hidden');
                    toggleBtn.innerHTML = '<i class="fa-solid fa-list-check"></i> View Queue';
                }
            });
        }

        // Wire up cancel button
        const cancelBtn = item.querySelector('.btn-cancel-download');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => {
                cancelBtn.disabled = true;
                cancelBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
                fetch(`/api/cancel/${taskId}`, { method: 'POST' })
                    .then(() => {
                        const statusEl = item.querySelector('.status-badge');
                        if (statusEl) statusEl.textContent = 'Cancelling...';
                    })
                    .catch(() => { cancelBtn.disabled = false; });
            });
        }

        // Start SSE
        const eventSource = new EventSource(`/api/progress/${taskId}`);

        eventSource.onmessage = (e) => {
            const data = JSON.parse(e.data);
            if (data.status === 'keepalive') return;

            updateDownloadItem(taskId, data);

            if (data.status === 'completed' || data.status === 'error' || data.status === 'cancelled') {
                eventSource.close();
            }
        };

        eventSource.onerror = () => {
            eventSource.close();
        };
    }

    function updateDownloadItem(taskId, data) {
        const item = document.getElementById(`task-${taskId}`);
        if (!item) return;

        const bar = item.querySelector('.progress-bar');
        const percentEl = item.querySelector('.percent');
        const speedEl = item.querySelector('.speed');
        const etaEl = item.querySelector('.eta');
        const statusEl = item.querySelector('.status-badge');
        const fileInfoDiv = item.querySelector('.current-file-info');
        const currentFileSpan = item.querySelector('.current-filename');

        // Handle Playlist Queue
        if (data.is_playlist && data.queue) {
            const queueSection = item.querySelector('.queue-section');
            const queueContainer = item.querySelector('.download-queue-container');
            if (queueSection) queueSection.classList.remove('hidden');
            
            if (queueContainer) {
                // Determine if we need to full-render or just update
                // For simplicity, we'll re-render if count changed or empty
                const existingItems = queueContainer.querySelectorAll('.queue-item').length;
                const entries = Object.entries(data.queue).sort((a, b) => parseInt(a[0]) - parseInt(b[0]));
                
                if (existingItems !== entries.length && entries.length > 0) {
                    queueContainer.innerHTML = entries.map(([index, info]) => {
                        const status = info.status || 'pending';
                        let label = 'Waiting';
                        let icon = '<i class="fa-regular fa-clock" style="opacity: 0.5;"></i>';
                        if (status === 'downloading') {
                            label = 'Active';
                            icon = '<i class="fa-solid fa-circle-notch fa-spin"></i>';
                        } else if (status === 'completed') {
                            label = 'Done';
                            icon = '<i class="fa-solid fa-check-double" style="color: var(--m3-success);"></i>';
                        } else if (status === 'error') {
                            label = 'Error';
                            icon = '<i class="fa-solid fa-triangle-exclamation" style="color: var(--m3-error);"></i>';
                        } else if (status === 'cancelled') {
                            label = 'Stopped';
                            icon = '<i class="fa-solid fa-ban" style="color: var(--m3-outline);"></i>';
                        }

                        return `
                            <div class="queue-item status-${status}" data-index="${index}">
                                <div class="queue-index m-label-small">${index}</div>
                                <div class="queue-status-indicator">${icon}</div>
                                <div class="queue-thumb">
                                    <img src="${info.thumbnail}" alt="" loading="lazy">
                                </div>
                                <div class="queue-item-details">
                                    <div style="display: flex; justify-content: space-between; align-items: center; width: 100%;">
                                        <div class="queue-status-label">${label}</div>
                                        <div class="queue-item-meta m-label-small m-text-secondary">${info.duration}</div>
                                    </div>
                                    <div class="queue-item-title m-body-medium">${info.title}</div>
                                </div>
                            </div>
                        `;
                    }).join('');
                } else if (entries.length > 0) {
                    // Update existing items status classes, icons and labels
                    entries.forEach(([index, info]) => {
                        const qItem = queueContainer.querySelector(`.queue-item[data-index="${index}"]`);
                        if (qItem) {
                            const newStatus = info.status || 'pending';
                            if (qItem.className !== `queue-item status-${newStatus}`) {
                                qItem.className = `queue-item status-${newStatus}`;
                            }
                            
                            const labelEl = qItem.querySelector('.queue-status-label');
                            const iconSpan = qItem.querySelector('.queue-status-indicator');
                            
                            let label = 'Waiting';
                            let icon = '<i class="fa-regular fa-clock" style="opacity: 0.5;"></i>';
                            if (newStatus === 'downloading') {
                                label = 'Active';
                                icon = '<i class="fa-solid fa-circle-notch fa-spin"></i>';
                                // Show global progress on the active queue item if we're on the right video
                                if (data.percent) {
                                     label = `Downloading (${Math.round(data.percent)}%)`;
                                }
                            } else if (newStatus === 'completed') {
                                label = 'Done';
                                icon = '<i class="fa-solid fa-check-double" style="color: var(--m3-success);"></i>';
                            } else if (newStatus === 'error') {
                                label = 'Error';
                                icon = '<i class="fa-solid fa-triangle-exclamation" style="color: var(--m3-error);"></i>';
                            } else if (newStatus === 'cancelled') {
                                label = 'Stopped';
                                icon = '<i class="fa-solid fa-ban" style="color: var(--m3-outline);"></i>';
                            }

                            if (labelEl && labelEl.textContent !== label) labelEl.textContent = label;
                            if (iconSpan && iconSpan.innerHTML !== icon) iconSpan.innerHTML = icon;
                        }
                    });
                }
            }
        }

        // Handle Playlist Counter
        if (data.playlist_index && data.playlist_total) {
            statusEl.textContent = `Video ${data.playlist_index} of ${data.playlist_total}`;
            fileInfoDiv.classList.remove('hidden');
            currentFileSpan.textContent = data.filename;
        }

        if (data.percent) {
            bar.style.width = `${data.percent}%`;
            percentEl.textContent = `${data.percent.toFixed(1)}%`;
        }

        if (data.speed) {
            speedEl.textContent = formatBytes(data.speed) + '/s';
        }

        if (data.eta) {
            etaEl.textContent = `ETA: ${formatSeconds(data.eta)}`;
        }

        if (data.status === 'completed') {
            statusEl.innerHTML = '<i class="fa-solid fa-circle-check"></i> Completed';
            statusEl.style.color = 'var(--m3-success)';
            bar.style.backgroundColor = 'var(--m3-success)';
            bar.style.width = '100%';
            fileInfoDiv.classList.add('hidden');
            // Hide cancel button on completion
            const cancelBtn = item.querySelector('.btn-cancel-download');
            if (cancelBtn) cancelBtn.style.display = 'none';
            
            // Add Open Folder button if path is provided
            if (data.output_dir) {
                let btnOpen = item.querySelector('.btn-open-folder');
                if (!btnOpen) {
                    btnOpen = document.createElement('button');
                    btnOpen.className = 'm-btn m-btn-text btn-open-folder';
                    btnOpen.style.marginTop = '8px';
                    btnOpen.innerHTML = '<i class="fa-solid fa-folder-open"></i> Open Folder';
                    btnOpen.onclick = () => {
                        fetch('/api/open-directory', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ path: data.output_dir })
                        });
                    };
                    item.appendChild(btnOpen);
                }
            }
            
            setTimeout(loadHistory, 1500);
        } else if (data.status === 'finished_file') {
            bar.style.width = '100%';
        } else if (data.status === 'cancelled') {
            statusEl.innerHTML = '<i class="fa-solid fa-ban"></i> Cancelled';
            statusEl.style.color = 'var(--m3-warning, #f59e0b)';
            bar.style.backgroundColor = 'var(--m3-warning, #f59e0b)';
            fileInfoDiv.classList.add('hidden');
            const cancelBtn = item.querySelector('.btn-cancel-download');
            if (cancelBtn) cancelBtn.style.display = 'none';
            downloadBtn.disabled = false;
            downloadBtn.innerHTML = '<i class="fa-solid fa-download"></i> Start Download';
            setTimeout(loadHistory, 1500);
        } else if (data.status === 'error') {
            statusEl.innerHTML = '<i class="fa-solid fa-circle-xmark"></i> Error';
            statusEl.style.color = 'var(--m3-error)';
            bar.style.backgroundColor = 'var(--m3-error)';
            const cancelBtn = item.querySelector('.btn-cancel-download');
            if (cancelBtn) cancelBtn.style.display = 'none';
            setTimeout(loadHistory, 1500);
        } else {
            // Downloading
            downloadBtn.disabled = true;
            downloadBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Downloading...';
            if (!data.playlist_index) {
                statusEl.textContent = 'Downloading...';
            }
        }
        
        if (data.status === 'completed' || data.status === 'error' || data.status === 'cancelled') {
            downloadBtn.disabled = false;
            downloadBtn.innerHTML = '<i class="fa-solid fa-download"></i> Start Download';
        }
    }

    // Helper Functions
    function showLoading(show) {
        if (show) loadingDiv.classList.remove('hidden');
        else loadingDiv.classList.add('hidden');
    }

    function showError(msg) {
        errorMsg.innerHTML = '<i class="fa-solid fa-circle-exclamation"></i> ' + msg;
        errorMsg.classList.remove('hidden');
        document.querySelector('.m-input-action-row').classList.add('error');
    }

    function hideError() {
        errorMsg.classList.add('hidden');
        document.querySelector('.m-input-action-row').classList.remove('error');
    }

    function formatDate(dateStr) {
        // Simple formatter, assumes YYYYMMDD
        if (!dateStr || dateStr.length !== 8) return dateStr;
        return `${dateStr.substring(0, 4)}-${dateStr.substring(4, 6)}-${dateStr.substring(6, 8)}`;
    }

    function formatBytes(bytes, decimals = 2) {
        if (!+bytes) return '0 Bytes';
        const k = 1024;
        const dm = decimals < 0 ? 0 : decimals;
        const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
    }

    function formatSeconds(seconds) {
        if (!seconds || seconds === Infinity) return '--';
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}m ${s}s`;
    }

    // History Functions
    function loadHistory() {
        if (!historySection) return;
        fetch('/api/history')
            .then(res => res.json())
            .then(data => {
                if (data.length > 0) {
                    historySection.classList.remove('hidden');
                    renderHistory(data);
                } else {
                    historySection.classList.add('hidden');
                }
            })
            .catch(err => console.error("Error loading history:", err));
    }

    function renderHistory(items) {
        historyList.innerHTML = '';
        items.forEach(item => {
            const row = document.createElement('div');
            row.className = 'history-item-row';
            
            const d = new Date(item.date * 1000).toLocaleString();
            const isDone = item.status.toLowerCase() === 'completed';
            const icon = isDone ? 'check' : 'xmark';
            const color = isDone ? 'var(--m3-success)' : 'var(--m3-error)';
            
            row.innerHTML = `
                <div class="download-header" style="margin-bottom: 4px;">
                    <span class="file-title m-title-small" style="flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-right: 12px; font-weight: 500;" title="${item.title}">${item.title}</span>
                </div>
                <div class="m-body-small" style="display: flex; justify-content: space-between; align-items: center;">
                    <span style="color: var(--m3-on-surface-variant); opacity: 0.8;">${d}</span>
                    <span style="color: ${color}; font-weight: 600; font-size: 11px; display: flex; align-items: center; gap: 4px;"><i class="fa-solid fa-circle-${icon}" style="font-size: 8px;"></i> ${item.status.toUpperCase()}</span>
                </div>
            `;
            historyList.appendChild(row);
        });
    }

    if (clearHistoryBtn) {
        clearHistoryBtn.addEventListener('click', () => {
             fetch('/api/history', { method: 'DELETE' })
                .then(() => loadHistory());
        });
    }

    // Initial calls
    loadHistory();
    loadConfig();

    // Config & Presets Functions
    function loadConfig() {
        fetch('/api/config')
            .then(res => res.json())
            .then(config => {
                loadedConfig = config;
                
                // Theme Logic
                const themeRadios = document.querySelectorAll('input[name="theme"]');
                if (config.theme) {
                    const themeObj = Array.from(themeRadios).find(r => r.value === config.theme);
                    if (themeObj) themeObj.checked = true;
                    if (config.theme === 'system') document.documentElement.removeAttribute('data-theme');
                    else document.documentElement.setAttribute('data-theme', config.theme);
                } else {
                    document.documentElement.removeAttribute('data-theme');
                    const sysObj = Array.from(themeRadios).find(r => r.value === 'system');
                    if (sysObj) sysObj.checked = true;
                }

                if (presetSelect && config.presets) {
                    const currentVal = presetSelect.value;
                    presetSelect.innerHTML = '';
                    Object.keys(config.presets).forEach(p => {
                        const opt = document.createElement('option');
                        opt.value = p;
                        opt.textContent = p;
                        presetSelect.appendChild(opt);
                    });
                    if (config.presets[currentVal]) {
                        presetSelect.value = currentVal;
                    } else if (config.presets["Default"]) {
                        presetSelect.value = "Default";
                    }
                }
            })
            .catch(err => console.error("Error loading config:", err));
    }

    if (presetSelect) {
        presetSelect.addEventListener('change', (e) => {
             const presetName = e.target.value;
             if (loadedConfig && loadedConfig.presets && loadedConfig.presets[presetName]) {
                 applyPreset(loadedConfig.presets[presetName]);
             }
        });
    }

    function applyPreset(preset) {
        if (preset.format_type) {
            if (preset.format_type === 'video') fmtVideo.checked = true;
            else fmtAudio.checked = true;
            
            // Trigger UI update
            const event = new Event('change');
            if (preset.format_type === 'video') fmtVideo.dispatchEvent(event);
            else fmtAudio.dispatchEvent(event);
        }
        
        if (preset.quality) document.getElementById('quality-select').value = preset.quality;
        if (preset.audio_format) document.getElementById('audio-fmt-select').value = preset.audio_format;
        
        const checks = {
            'write_thumbnail': 'chk-thumb',
            'write_metadata': 'chk-meta',
            'embed_thumbnail': 'chk-embed-thumb',
            'subs_enabled': 'chk-subs'
        };
        for (const [key, id] of Object.entries(checks)) {
            if (preset[key] !== undefined) document.getElementById(id).checked = preset[key];
        }
    }

    if (btnSavePreset) {
        btnSavePreset.addEventListener('click', () => {
             if (!loadedConfig) return;
             const name = prompt("Enter a name for this preset (e.g., 'Music', 'Podcast'):");
             if (!name) return;
             
             if (!loadedConfig.presets) loadedConfig.presets = {};
             
             loadedConfig.presets[name] = {
                 format_type: fmtVideo.checked ? 'video' : 'audio',
                 quality: document.getElementById('quality-select').value,
                 audio_format: document.getElementById('audio-fmt-select').value,
                 write_thumbnail: document.getElementById('chk-thumb').checked,
                 write_metadata: document.getElementById('chk-meta').checked,
                 embed_thumbnail: document.getElementById('chk-embed-thumb').checked,
                 subs_enabled: document.getElementById('chk-subs').checked
             };
             
             fetch('/api/config', {
                 method: 'POST',
                 headers: { 'Content-Type': 'application/json' },
                 body: JSON.stringify(loadedConfig)
             })
             .then(res => res.json())
             .then(() => {
                 loadConfig();
                 setTimeout(() => { presetSelect.value = name; }, 100);
             });
        });
    }

    const settingsBtn = document.getElementById('settings-btn');
    const settingsModal = document.getElementById('settings-modal');
    const closeBtns = document.querySelectorAll('.close-btn');
    const saveSettingsBtn = document.getElementById('save-settings-btn');
    const settingOutputDir = document.getElementById('setting-output-dir');
    const settingGeminiKey = document.getElementById('setting-gemini-key');

    if (settingsBtn && settingsModal) {
        settingsBtn.addEventListener('click', () => {
            if (loadedConfig) {
                if (settingOutputDir) settingOutputDir.value = loadedConfig.output_dir || '';
                if (settingGeminiKey) settingGeminiKey.value = loadedConfig.gemini_api_key || '';
            }
            settingsModal.classList.remove('hidden');
        });
        
        closeBtns.forEach(btn => {
            btn.addEventListener('click', () => {
                settingsModal.classList.add('hidden');
            });
        });
        
        settingsModal.addEventListener('click', (e) => {
            if (e.target === settingsModal) {
                settingsModal.classList.add('hidden');
            }
        });

        if (saveSettingsBtn) {
            saveSettingsBtn.addEventListener('click', () => {
                if (!loadedConfig) return;
                const newConfig = { ...loadedConfig };
                // Keep preset integrity
                if (newConfig.presets) newConfig.presets = loadedConfig.presets;
                
                if (settingOutputDir) newConfig.output_dir = settingOutputDir.value.trim();
                if (settingGeminiKey) newConfig.gemini_api_key = settingGeminiKey.value.trim();
                // Ensure destInput matches updated output dir
                if (destInput && settingOutputDir && settingOutputDir.value.trim() !== '') {
                    destInput.value = settingOutputDir.value.trim();
                }
                
                const themeChecked = document.querySelector('input[name="theme"]:checked');
                if (themeChecked) {
                    newConfig.theme = themeChecked.value;
                    if (newConfig.theme === 'system') document.documentElement.removeAttribute('data-theme');
                    else document.documentElement.setAttribute('data-theme', newConfig.theme);
                }

                fetch('/api/config', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(newConfig)
                }).then(() => {
                    loadConfig();
                    settingsModal.classList.add('hidden');
                });
            });
        }
    }

    // Theme Toggle (Syncing with data-theme)
    const themeToggle = document.getElementById('theme-toggle');
    if (themeToggle) {
        themeToggle.addEventListener('change', (e) => {
            if (e.target.name === 'theme') {
                const theme = e.target.value;
                if (theme === 'system') document.documentElement.removeAttribute('data-theme');
                else document.documentElement.setAttribute('data-theme', theme);
                
                // Save theme preference immediately
                if (loadedConfig) {
                    const newConfig = { ...loadedConfig, theme: theme };
                    fetch('/api/config', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(newConfig)
                    });
                }
            }
        });
    }

    // AI Summarizer Hooks
    const btnSummarize = document.getElementById('btn-summarize');
    const summaryContainer = document.getElementById('summary-container');
    const summaryContent = document.getElementById('summary-content');

    if (btnSummarize) {
        btnSummarize.addEventListener('click', () => {
            if (!isPlaylist) {
                alert("Summarizer is only available for playlists.");
                return;
            }
            
            // Extract titles directly from the parsed playlist items in the DOM
            const titleNodes = document.querySelectorAll('#playlist-items-container .item-title');
            if (titleNodes.length === 0) {
                alert("Wait for playlist items to load.");
                return;
            }
            const titles = Array.from(titleNodes).map(el => el.textContent.trim());
            
            // Update UI State
            btnSummarize.disabled = true;
            btnSummarize.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generating...';
            summaryContainer.classList.remove('hidden');
            summaryContent.innerHTML = 'Analyzing playlist contents natively...';
            
            // Invoke Gemini Core
            fetch('/api/summarize', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ titles: titles })
            })
            .then(res => res.json())
            .then(data => {
                btnSummarize.disabled = false;
                btnSummarize.innerHTML = '<i class="fa-solid fa-wand-magic-sparkles"></i> AI Summary';
                if (data.error) {
                    summaryContent.innerHTML = `<span style="color:var(--m3-error);"><i class="fa-solid fa-triangle-exclamation"></i> ${data.error}</span>`;
                } else if (data.summary) {
                    // Safe injection handling newlines
                    let ptagString = data.summary.split('\\n').map(line => `<p style="margin-top:0; margin-bottom:8px;">${line}</p>`).join('');
                    summaryContent.innerHTML = ptagString;
                }
            })
            .catch(err => {
                btnSummarize.disabled = false;
                btnSummarize.innerHTML = '<i class="fa-solid fa-wand-magic-sparkles"></i> AI Summary';
                summaryContent.innerHTML = `<span style="color:var(--m3-error);"><i class="fa-solid fa-triangle-exclamation"></i> Network Error: ${err.message}</span>`;
            });
        });
    }

    // --- AI Auto-Describe for Single Videos ---
    function fetchAiDescription(title, channel) {
        if (!aiDescribeContainer || !aiDescribeText) return;
        
        aiDescribeContainer.classList.remove('hidden');
        aiDescribeText.innerHTML = '<i class="fa-solid fa-spinner fa-spin" style="margin-right: 6px;"></i>Analyzing...';
        aiDescribeText.style.opacity = '0.6';
        
        fetch('/api/describe', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title: title, channel: channel })
        })
        .then(res => res.json())
        .then(data => {
            aiDescribeText.style.opacity = '1';
            if (data.description) {
                aiDescribeText.textContent = data.description;
            } else if (data.error) {
                aiDescribeContainer.classList.add('hidden');
            }
        })
        .catch(() => {
            aiDescribeContainer.classList.add('hidden');
        });
    }

    // --- Generate Article / Study Guide ---
    const btnGenerateArticle = document.getElementById('btn-generate-article');
    const articleContainer = document.getElementById('article-container');
    const articleContent = document.getElementById('article-content');
    const btnCloseArticle = document.getElementById('btn-close-article');

    if (btnGenerateArticle) {
        btnGenerateArticle.addEventListener('click', () => {
            if (!currentUrl) return;
            btnGenerateArticle.disabled = true;
            btnGenerateArticle.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generating...';
            
            fetch('/api/article', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: currentUrl })
            })
            .then(res => res.json())
            .then(data => {
                btnGenerateArticle.disabled = false;
                btnGenerateArticle.innerHTML = '<i class="fa-solid fa-file-lines"></i> Generate Study Guide';
                
                articleContainer.classList.remove('hidden');
                if (data.error) {
                    articleContent.innerHTML = `<span style="color:var(--m3-error);"><i class="fa-solid fa-circle-xmark"></i> ${data.error}</span>`;
                } else if (data.article) {
                    let html = data.article.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
                    html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');
                    html = html.replace(/#(.*?)\n/g, '<h3 style="margin-top: 12px; margin-bottom: 8px;">$1</h3>\n');
                    articleContent.innerHTML = html;
                }
            })
            .catch(err => {
                btnGenerateArticle.disabled = false;
                btnGenerateArticle.innerHTML = '<i class="fa-solid fa-file-lines"></i> Generate Study Guide';
                articleContainer.classList.remove('hidden');
                articleContent.innerHTML = `<span style="color:var(--m3-error);">Network Error: ${err.message}</span>`;
            });
        });
    }

    if (btnCloseArticle) {
        btnCloseArticle.addEventListener('click', () => {
            articleContainer.classList.add('hidden');
        });
    }
});
