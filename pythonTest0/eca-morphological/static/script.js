// Debug helpers — flags set server-side via env vars, surfaced via window.ECA_DEBUG
const _DBG        = window.ECA_DEBUG || {};
const dbgLines     = (...a) => _DBG.lines     && console.debug('[lines]',     ...a);
const dbgTriangles = (...a) => _DBG.triangles && console.debug('[triangles]', ...a);
const dbgDraw      = (...a) => _DBG.draw      && console.debug('[draw]',      ...a);

console.log('🔍 script.js loaded', _DBG);

// ===========================
// ACTIVITY STATUS HELPER
// ===========================
function setStatus(id, state, label, msg) {
    const el = document.getElementById(id);
    if (!el) return;
    el.setAttribute('data-state', state);
    const labelEl = el.querySelector('.activity-status__label');
    const msgEl   = el.querySelector('.activity-status__msg');
    if (labelEl) labelEl.textContent = label;
    if (msgEl)   msgEl.textContent   = msg;
}

// ===========================
// CANVAS ZOOM/PAN STATE — Simulation tab
// ===========================
let canvasImage = null;
let zoom = 1;
let pan = { x: 0, y: 0 };
let isDragging = false;
let dragStart = { x: 0, y: 0 };

// ===========================
// CANVAS ZOOM/PAN STATE — Morphological tab
// ===========================
let morphCanvasImage = null;
let morphZoom = 1;
let morphPan = { x: 0, y: 0 };
let morphIsDragging = false;
let morphDragStart = { x: 0, y: 0 };

// ===========================
// CANVAS ZOOM/PAN STATE — Filters tab
// ===========================
let filtersCanvasImage = null;
let filtersZoom = 1;
let filtersPan = { x: 0, y: 0 };
let filtersIsDragging = false;
let filtersDragStart = { x: 0, y: 0 };

// Check if backendData is available
console.log('Checking backendData:', typeof backendData);
if (typeof backendData !== 'undefined') {
    console.log('✓ backendData found:', backendData);
} else {
    console.error('❌ backendData not found - Jinja2 template not rendered?');
}

// Wait for DOM to be ready
document.addEventListener('DOMContentLoaded', function() {
    console.log('🟢 DOMContentLoaded event fired');
    
    // ===========================
    // GET DOM ELEMENTS
    // ===========================
    const simForm = document.getElementById('param-form');
    const initMethodSelect = document.getElementById('init-method-select');
    const densityContainer = document.getElementById('density-container');
    const seedContainer    = document.getElementById('seed-container');
    const seedInput        = document.getElementById('seed-input');
    const densityInput     = document.getElementById('density-input');
    const fromFileContainer = document.getElementById('from-file-container');
    const initFileInput    = document.getElementById('init-file-input');
    const initFileStatus   = document.getElementById('init-file-status');
    const canvas = document.getElementById('image-canvas');
    const saveBtn = document.getElementById('save-image-btn');
    const infoPopup = document.getElementById('info-popup');
    const themeToggle = document.getElementById('theme-toggle');
    
    // Canvas zoom/pan controls
    const zoomInBtn = document.getElementById('zoomInBtn');
    const zoomOutBtn = document.getElementById('zoomOutBtn');
    const resetBtn = document.getElementById('resetBtn');
    const zoomDisplay = document.getElementById('zoomDisplay');
    
    console.log('Elements found:');
    console.log('  param-form:', simForm ? '✓' : '❌ NOT FOUND');
    console.log('  init-method-select:', initMethodSelect ? '✓' : '❌ NOT FOUND');
    console.log('  image-canvas:', canvas ? '✓' : '❌ NOT FOUND');
    console.log('  zoom buttons:', (zoomInBtn && zoomOutBtn && resetBtn) ? '✓' : '❌ NOT FOUND');
    
    // Get canvas context only if canvas exists
    let ctx = null;
    if (canvas) {
        ctx = canvas.getContext('2d');
        console.log('✓ Canvas context obtained');
    } else {
        console.error('❌ Canvas element not found! Cannot get 2D context');
    }
    
    // ===========================
    // POPULATE DROPDOWNS
    // ===========================
    function populateSelect(selectId, options) {
        const select = document.getElementById(selectId);
        if (!select) {
            console.error(`Element not found: ${selectId}`);
            return;
        }
        if (!options || !Array.isArray(options)) {
            console.warn(`No valid options for ${selectId}`);
            return;
        }
        
        options.forEach(optionValue => {
            const option = document.createElement('option');
            option.value = optionValue;
            option.textContent = optionValue;
            if (selectId === 'init-method-select' && optionValue === 'random') {
                option.selected = true;
            }
            select.appendChild(option);
        });
        console.log(`✓ Populated ${selectId} with ${options.length} options`);
    }
    
    // Populate dropdowns if backendData exists
    if (typeof backendData !== 'undefined') {
        console.log('Populating dropdowns from backendData...');
        // Simulation tab dropdowns — populated via JS from backendData
        populateSelect('rule-select', backendData.rules);
        populateSelect('init-method-select', backendData.init_methods);
        populateSelect('print-method-select', backendData.print_methods);
        // Morphological tab dropdowns — rendered server-side by Jinja2 (see index.html)
    } else {
        console.error('Cannot populate dropdowns - backendData not defined');
    }
    
    // ===========================
    // CANVAS ZOOM/PAN DRAWING
    // ===========================
    function drawCanvasWithZoom() {
        if (!canvasImage || !ctx) return;
        
        // Clear canvas
        ctx.fillStyle = '#fdfdfd';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        
        // Save context state
        ctx.save();
        
        // Translate to center, apply zoom and pan
        ctx.translate(canvas.width / 2, canvas.height / 2);
        ctx.scale(zoom, zoom);
        ctx.translate(pan.x / zoom, pan.y / zoom);
        ctx.translate(-canvasImage.width / 2, -canvasImage.height / 2);
        
        // Draw image
        ctx.drawImage(canvasImage, 0, 0);
        
        // Restore context state
        ctx.restore();
    }
    
    // ===========================
    // ZOOM FUNCTIONS
    // ===========================
    function handleZoom(direction) {
        const zoomStep = 0.2;
        if (direction === 'in') {
            zoom = Math.min(zoom + zoomStep, 5);
        } else {
            zoom = Math.max(zoom - zoomStep, 0.1);
        }
        updateZoomButtons();
        drawCanvasWithZoom();
    }
    
    function updateZoomButtons() {
        if (zoomInBtn) zoomInBtn.disabled = !canvasImage || zoom >= 5;
        if (zoomOutBtn) zoomOutBtn.disabled = !canvasImage || zoom <= 0.1;
        if (resetBtn) resetBtn.disabled = !canvasImage;
        if (zoomDisplay) zoomDisplay.textContent = `Zoom: ${(zoom * 100).toFixed(0)}%`;
    }
    
    // Zoom button listeners
    if (zoomInBtn) zoomInBtn.addEventListener('click', () => handleZoom('in'));
    if (zoomOutBtn) zoomOutBtn.addEventListener('click', () => handleZoom('out'));
    
    // Reset button
    if (resetBtn) {
        resetBtn.addEventListener('click', function() {
            zoom = 1;
            pan = { x: 0, y: 0 };
            updateZoomButtons();
            drawCanvasWithZoom();
        });
    }
    
    // Wheel zoom
    if (canvas) {
        canvas.addEventListener('wheel', function(e) {
            e.preventDefault();
            const direction = e.deltaY < 0 ? 'in' : 'out';
            handleZoom(direction);
        }, { passive: false });
    }
    
    // Pan with mouse
    if (canvas) {
        canvas.addEventListener('mousedown', function(e) {
            if (!canvasImage) return;
            isDragging = true;
            dragStart = { x: e.clientX, y: e.clientY };
        });
        
        canvas.addEventListener('mousemove', function(e) {
            if (!isDragging || !canvasImage) return;
            
            const dx = e.clientX - dragStart.x;
            const dy = e.clientY - dragStart.y;
            
            pan.x += dx;
            pan.y += dy;
            
            dragStart = { x: e.clientX, y: e.clientY };
            drawCanvasWithZoom();
        });
        
        canvas.addEventListener('mouseup', function() {
            isDragging = false;
        });
        
        canvas.addEventListener('mouseleave', function() {
            isDragging = false;
        });
    }
    
    // ===========================
    // DENSITY FIELD TOGGLE
    // ===========================
    function toggleInitFields() {
        const method = initMethodSelect ? initMethodSelect.value : '';
        if (densityContainer)
            densityContainer.style.display = (method === 'random') ? 'block' : 'none';
        if (seedContainer)
            seedContainer.style.display = (method === 'seed' || method === 'seed_zero') ? 'block' : 'none';
        if (fromFileContainer)
            fromFileContainer.style.display = (method === 'from_file') ? 'block' : 'none';
        // Clear file status when switching away
        if (method !== 'from_file' && initFileStatus) {
            initFileStatus.textContent = '';
            initFileStatus.className = 'file-validation-msg';
        }
    }

    // ── Binary .bin file validation ──────────────────────────────────────
    // Reads the selected file and checks the 4-byte header + packed content.
    function setSimFields(rule, cellSpace, evolutions) {
        const ruleSel = document.getElementById('rule-select');
        if (ruleSel && rule != null) ruleSel.value = String(rule);
        const cellInput = document.getElementById('cell-space-input');
        if (cellInput && cellSpace != null) cellInput.value = cellSpace;
        const evoInput = document.getElementById('num-evolutions-input');
        if (evoInput && evolutions != null) evoInput.value = evolutions;
    }

    function validateInitFile(file) {
        if (!file) return;
        const reader = new FileReader();
        reader.onload = function(e) {
            const buf = e.target.result;
            const bytes = new Uint8Array(buf);

            // Must have at least 4-byte header
            if (bytes.length < 4) {
                setFileStatus('invalid', 'File too short — not a valid init-state binary.');
                return;
            }
            // Read little-endian uint32 cell count
            const cellCount = bytes[0] | (bytes[1] << 8) | (bytes[2] << 16) | (bytes[3] << 24);
            if (cellCount === 0) {
                setFileStatus('invalid', 'Cell count in header is 0 — file may be corrupted.');
                return;
            }
            const requiredBytes = Math.ceil(cellCount / 8);
            const packedBytes = bytes.length - 4;
            if (packedBytes < requiredBytes) {
                setFileStatus('invalid',
                    `Too few data bytes: need ${requiredBytes} for ${cellCount} cells, got ${packedBytes}.`);
                return;
            }
            // Cell space must match the file: fill it in from the header.
            // Rule: from the file's config if present, else "ruleNN" in the filename.
            const nameRule = (file.name.match(/rule(\d+)/) || [])[1];
            setSimFields(nameRule, cellCount, null);

            // Optional config trailer: [JSON][4-byte LE length]["ECAMETA1"]
            let configMsg = '';
            const magic = 'ECAMETA1';
            const tail = new TextDecoder().decode(bytes.slice(bytes.length - 8));
            if (bytes.length >= 4 + requiredBytes + 12 && tail === magic) {
                const lenPos = bytes.length - 12;
                const metaLen = bytes[lenPos] | (bytes[lenPos + 1] << 8) | (bytes[lenPos + 2] << 16) | (bytes[lenPos + 3] << 24);
                try {
                    const meta = JSON.parse(new TextDecoder().decode(bytes.slice(lenPos - metaLen, lenPos)));
                    setSimFields(meta.rule_number, cellCount, meta.evolutions);
                    configMsg = ` Loaded config: rule ${meta.rule_number}, ${meta.evolutions} evolutions.`;
                } catch (err) {
                    configMsg = ' (config block unreadable, using form values)';
                }
            }
            setFileStatus('valid', `✓ Valid — ${cellCount} cells packed in ${packedBytes} bytes.${configMsg}`);
        };
        reader.onerror = function() {
            setFileStatus('invalid', 'Could not read file.');
        };
        reader.readAsArrayBuffer(file);
    }

    function setFileStatus(state, msg) {
        if (!initFileStatus) return;
        initFileStatus.textContent = msg;
        initFileStatus.className = 'file-validation-msg ' + state;
    }

    if (initFileInput) {
        initFileInput.addEventListener('change', function() {
            validateInitFile(this.files[0] || null);
        });
    }

    if (initMethodSelect) {
        initMethodSelect.addEventListener('change', toggleInitFields);
        toggleInitFields();
    }

    // Seed input: allow only 0 and 1 characters
    if (seedInput) {
        seedInput.addEventListener('input', function () {
            const pos = this.selectionStart;
            const cleaned = this.value.replace(/[^01]/g, '');
            if (cleaned !== this.value) {
                this.value = cleaned;
                this.setSelectionRange(Math.min(pos, cleaned.length), Math.min(pos, cleaned.length));
            }
        });
        seedInput.addEventListener('keypress', function (e) {
            if (!/[01]/.test(e.key) && !e.ctrlKey && !e.metaKey) e.preventDefault();
        });
    }
    
    if (densityInput) {
        densityInput.addEventListener('change', function() {
            let value = this.value.trim();
            let numValue = parseFloat(value);
            if (value === '' || isNaN(numValue)) {
                this.value = '0.5';
            } else {
                numValue = Math.max(0, Math.min(1, numValue));
                this.value = numValue;
            }
        });
        
        densityInput.addEventListener('blur', function() {
            let value = this.value.trim();
            let numValue = parseFloat(value);
            if (value === '' || isNaN(numValue)) {
                this.value = '0.5';
            } else {
                numValue = Math.max(0, Math.min(1, numValue));
                this.value = numValue;
            }
        });
    }
    
    // ===========================
    // SAVE IMAGE BUTTON
    // ===========================
    if (saveBtn && canvas) {
        saveBtn.addEventListener('click', function() {
            const filename = 'simulacion.png';
            const link = document.createElement('a');
            link.download = filename;
            link.href = canvas.toDataURL('image/png');
            link.click();
            alert(`Imagen guardada como: ${filename}\nRuta: Descargas o carpeta configurada en tu navegador.`);
        });
    }

    // ===========================
    // SAVE INIT STATE BUTTON
    // ===========================
    const saveInitBtn = document.getElementById('save-init-state-btn');
    if (saveInitBtn) {
        saveInitBtn.addEventListener('click', async function() {
            saveInitBtn.disabled = true;
            try {
                const response = await fetch('/get_init_state');
                if (!response.ok) {
                    const err = await response.json().catch(() => ({ error: 'Unknown error' }));
                    alert('Error: ' + (err.error || response.statusText));
                    return;
                }
                // Extract suggested filename from Content-Disposition header
                const disposition = response.headers.get('Content-Disposition') || '';
                const match = disposition.match(/filename="?([^"]+)"?/);
                const filename = match ? match[1] : 'init_state.bin';

                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = url;
                link.download = filename;
                link.click();
                URL.revokeObjectURL(url);
            } catch (err) {
                console.error('Save init state error:', err);
                alert('Error downloading init state: ' + err.message);
            } finally {
                saveInitBtn.disabled = false;
            }
        });
    }
    
    // ===========================
    // FORM SUBMISSION
    // ===========================
    if (simForm && canvas && ctx) {
        simForm.addEventListener('submit', (event) => {
            event.preventDefault();
            console.log('📤 Form submitted');
            
            const formData = new FormData(simForm);
            const payload = Object.fromEntries(formData.entries());
            // Use the shared global value so both sections are always in sync
            payload.pixel_size = window.globalPixelSize || 1;
            payload.seed = (seedInput && seedInput.value.trim()) ? seedInput.value.trim() : '0001000';
            console.log('Sending payload:', payload);
            setStatus('sim-status', 'busy', 'In progress', 'Simulation rule ' + (payload.rule || '') + '…');

            // Route: from_file → multipart endpoint; everything else → JSON endpoint
            const isFromFile = payload.init_method === 'from_file';
            let fetchPromise;
            if (isFromFile) {
                const file = initFileInput && initFileInput.files[0];
                if (!file) {
                    setStatus('sim-status', 'error', 'Error', 'No init-state file selected.');
                    return;
                }
                const fd = new FormData();
                fd.append('rule',           payload.rule);
                fd.append('cell_space',     payload.cell_space);
                fd.append('num_evolutions', payload.num_evolutions);
                fd.append('print_method',   payload.print_method);
                fd.append('pixel_size',     payload.pixel_size);
                fd.append('init_file',      file);
                fetchPromise = fetch('/generate_image_from_file', { method: 'POST', body: fd });
            } else {
                fetchPromise = fetch('/generate_image', {
                    method: 'POST',
                    body: JSON.stringify(payload),
                    headers: { 'Content-Type': 'application/json' },
                });
            }

            fetchPromise
            .then(async response => {
                console.log('Response status:', response.status);
                if (!response.ok) {
                    // Show the server's reason (FastAPI puts it in "detail")
                    let detail = '';
                    try {
                        const body = await response.json();
                        detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail || body);
                    } catch (e) {}
                    throw new Error(`HTTP ${response.status}${detail ? ': ' + detail : ''}`);
                }
                return response.json();
            })
            .then(data => {
                console.log('✓ Image data received from backend');
                // After a file run, show the values the server actually used
                if (isFromFile) setSimFields(data.rule, data.cell_space, data.num_evolutions);
                if (saveBtn) saveBtn.style.display = 'inline-flex';
                if (saveInitBtn) saveInitBtn.style.display = 'inline-flex';

                // Store raw (unscaled) image for morphological operations
                window.rawSimImage   = data.raw_image_data;
                window.morphRawImage = data.raw_image_data;

                const img = new window.Image();
                img.onload = function() {
                    console.log('✓ Image loaded, drawing to canvas');
                    canvasImage = img;
                    zoom = 1;
                    pan = { x: 0, y: 0 };
                    updateZoomButtons();
                    drawCanvasWithZoom();
                };
                img.onerror = function() {
                    console.error('Failed to load image data');
                };
                img.src = data.image_data;
                setStatus('sim-status', 'done', 'Last simulation', 'Rule ' + (payload.rule || ''));
            })
            .catch(error => {
                console.error('Error:', error);
                setStatus('sim-status', 'error', 'Error', error.message);
                alert('Error generando imagen: ' + error);
            });
        });
    } else {
        console.error('Cannot attach form submission listener - missing elements');
        if (!simForm) console.error('  Missing: param-form');
        if (!canvas) console.error('  Missing: image-canvas');
        if (!ctx) console.error('  Missing: canvas 2D context');
    }
    
    // ===========================
    // DARK MODE
    // ===========================
    if (themeToggle) {
        themeToggle.addEventListener('change', () => {
            const nowDark = document.body.getAttribute('data-at-theme') !== 'dark';
            if (nowDark) { document.body.setAttribute('data-at-theme', 'dark'); } else { document.body.removeAttribute('data-at-theme'); }
            const isDark = document.body.getAttribute('data-at-theme') === 'dark';
            // localStorage can throw (private mode / blocked site data) — must not
            // abort the rest of initialization
            try { localStorage.setItem('theme', isDark ? 'dark' : 'light'); } catch (e) {}
        });

        try {
            if (localStorage.getItem('theme') === 'dark') {
                document.body.setAttribute('data-at-theme', 'dark');
                themeToggle.checked = true;
            }
        } catch (e) {
            console.warn('localStorage unavailable, skipping theme restore');
        }
    }
    
    // ===========================
    // INFO POPUPS
    // ===========================
    if (infoPopup) {
        document.addEventListener('mouseover', (event) => {
            if (event.target.classList.contains('info-icon')) {
                const infoText = event.target.dataset.info;
                const iconRect = event.target.getBoundingClientRect();
                
                infoPopup.textContent = infoText;
                infoPopup.style.display = 'block';
                
                let top = iconRect.top - infoPopup.offsetHeight - 5;
                let left = iconRect.left + (iconRect.width / 2) - (infoPopup.offsetWidth / 2);
                
                if (top < 0) { top = iconRect.bottom + 5; }
                if (left < 0) { left = 5; }
                
                infoPopup.style.top = `${top}px`;
                infoPopup.style.left = `${left}px`;
            }
        });
        
        document.addEventListener('mouseout', (event) => {
            if (event.target.classList.contains('info-icon')) {
                infoPopup.style.display = 'none';
            }
        });
    }
    
    // Initialize zoom buttons state
    updateZoomButtons();

    // ===========================
    // GLOBAL PIXEL SIZE SYNC
    // ===========================
    // Wire every pixel-size input listed by the template (sim / morph / filters)
    const pixelInputIds = window.PIXEL_SIZE_INPUTS ||
        ['pixel-size-input', 'morph-pixel-size-input', 'filters-pixel-size-input'];

    pixelInputIds.forEach(function (id) {
        const el = document.getElementById(id);
        if (!el) return;
        el.addEventListener('input', function () {
            if (typeof syncPixelSize === 'function') syncPixelSize(id);
        });
    });

    // ===========================
    // MORPH CANVAS ZOOM/PAN
    // ===========================
    const morphCanvas = document.getElementById('morph-canvas');
    const morphCtx = morphCanvas ? morphCanvas.getContext('2d') : null;
    const zoomInBtnMorph  = document.getElementById('zoomInBtnMorph');
    const zoomOutBtnMorph = document.getElementById('zoomOutBtnMorph');
    const resetBtnMorph   = document.getElementById('resetBtnMorph');
    const zoomDisplayMorph = document.getElementById('zoomDisplayMorph');

    function drawMorphCanvasWithZoom() {
        if (!morphCanvasImage || !morphCtx) return;
        morphCtx.fillStyle = '#fdfdfd';
        morphCtx.fillRect(0, 0, morphCanvas.width, morphCanvas.height);
        morphCtx.save();
        morphCtx.translate(morphCanvas.width / 2, morphCanvas.height / 2);
        morphCtx.scale(morphZoom, morphZoom);
        morphCtx.translate(morphPan.x / morphZoom, morphPan.y / morphZoom);
        morphCtx.translate(-morphCanvasImage.width / 2, -morphCanvasImage.height / 2);
        morphCtx.drawImage(morphCanvasImage, 0, 0);
        morphCtx.restore();
    }

    function updateMorphZoomButtons() {
        if (zoomInBtnMorph)  zoomInBtnMorph.disabled  = !morphCanvasImage || morphZoom >= 5;
        if (zoomOutBtnMorph) zoomOutBtnMorph.disabled = !morphCanvasImage || morphZoom <= 0.1;
        if (resetBtnMorph)   resetBtnMorph.disabled   = !morphCanvasImage;
        if (zoomDisplayMorph) zoomDisplayMorph.textContent = `Zoom: ${(morphZoom * 100).toFixed(0)}%`;
    }

    function handleMorphZoom(direction) {
        if (direction === 'in') morphZoom = Math.min(morphZoom + 0.2, 5);
        else                    morphZoom = Math.max(morphZoom - 0.2, 0.1);
        updateMorphZoomButtons();
        drawMorphCanvasWithZoom();
    }

    // Expose so inline/external code can push images into each canvas's zoom/pan system
    // Sim canvas keeps its fixed size; the image is centred/zoomed inside it
    window.simSetImage = function(img) {
        canvasImage = img;
        updateZoomButtons();
        drawCanvasWithZoom();
    };

    window.morphSetImage = function(img) {
        morphCanvasImage = img;
        morphZoom = 1;
        morphPan  = { x: 0, y: 0 };
        if (morphCanvas) {
            morphCanvas.width  = img.width;
            morphCanvas.height = img.height;
        }
        updateMorphZoomButtons();
        drawMorphCanvasWithZoom();
    };

    // Re-scale a raw data URL by pixel_size using a temp canvas (nearest-neighbour)
    function scaleRawImage(dataUrl, pixelSize, callback) {
        const src = new window.Image();
        src.onload = function() {
            const tmp = document.createElement('canvas');
            tmp.width  = src.width  * pixelSize;
            tmp.height = src.height * pixelSize;
            const tmpCtx = tmp.getContext('2d');
            tmpCtx.imageSmoothingEnabled = false;
            tmpCtx.drawImage(src, 0, 0, tmp.width, tmp.height);
            const out = new window.Image();
            out.onload = function() { callback(out); };
            out.src = tmp.toDataURL('image/png');
        };
        src.src = dataUrl;
    }

    // Called by syncPixelSize / stepPixelSize to refresh every canvas immediately
    window.applyPixelSizeToCanvases = function() {
        const ps = window.globalPixelSize || 1;
        if (!window.rawSimImage && !window.morphRawImage && !window.filtersRawImage) {
            console.warn('Pixel size changed but no image generated yet — press Send first.');
            return;
        }
        if (window.rawSimImage)     scaleRawImage(window.rawSimImage,     ps, window.simSetImage);
        if (window.morphRawImage)   scaleRawImage(window.morphRawImage,   ps, window.morphSetImage);
        // filtersSetImage is defined later in this handler; resolved at call time
        if (window.filtersRawImage) scaleRawImage(window.filtersRawImage, ps, window.filtersSetImage);
    };

    console.log('✓ Pixel-size canvas handlers registered');

    if (zoomInBtnMorph)  zoomInBtnMorph.addEventListener('click',  () => handleMorphZoom('in'));
    if (zoomOutBtnMorph) zoomOutBtnMorph.addEventListener('click', () => handleMorphZoom('out'));
    if (resetBtnMorph) {
        resetBtnMorph.addEventListener('click', function () {
            morphZoom = 1;
            morphPan  = { x: 0, y: 0 };
            updateMorphZoomButtons();
            drawMorphCanvasWithZoom();
        });
    }

    if (morphCanvas) {
        morphCanvas.addEventListener('wheel', function (e) {
            e.preventDefault();
            handleMorphZoom(e.deltaY < 0 ? 'in' : 'out');
        }, { passive: false });

        morphCanvas.addEventListener('mousedown', function (e) {
            if (!morphCanvasImage) return;
            morphIsDragging = true;
            morphDragStart  = { x: e.clientX, y: e.clientY };
        });
        morphCanvas.addEventListener('mousemove', function (e) {
            if (!morphIsDragging || !morphCanvasImage) return;
            morphPan.x += e.clientX - morphDragStart.x;
            morphPan.y += e.clientY - morphDragStart.y;
            morphDragStart = { x: e.clientX, y: e.clientY };
            drawMorphCanvasWithZoom();
        });
        morphCanvas.addEventListener('mouseup',    () => { morphIsDragging = false; });
        morphCanvas.addEventListener('mouseleave', () => { morphIsDragging = false; });
    }

    updateMorphZoomButtons();

    // Morphological form submit is handled inline in index.html (handleMorphSubmit / generateMorphologicalTransformation)

    // ===========================
    // FILTERS CANVAS ZOOM/PAN
    // ===========================
    const filtersCanvas = document.getElementById('filters-canvas');
    const filtersCtx = filtersCanvas ? filtersCanvas.getContext('2d') : null;
    const zoomInBtnFilters   = document.getElementById('zoomInBtnFilters');
    const zoomOutBtnFilters  = document.getElementById('zoomOutBtnFilters');
    const resetBtnFilters    = document.getElementById('resetBtnFilters');
    const zoomDisplayFilters = document.getElementById('zoomDisplayFilters');

    function drawFiltersCanvasWithZoom() {
        if (!filtersCanvasImage || !filtersCtx) return;
        filtersCtx.fillStyle = '#fdfdfd';
        filtersCtx.fillRect(0, 0, filtersCanvas.width, filtersCanvas.height);
        filtersCtx.save();
        filtersCtx.translate(filtersCanvas.width / 2, filtersCanvas.height / 2);
        filtersCtx.scale(filtersZoom, filtersZoom);
        filtersCtx.translate(filtersPan.x / filtersZoom, filtersPan.y / filtersZoom);
        filtersCtx.translate(-filtersCanvasImage.width / 2, -filtersCanvasImage.height / 2);
        filtersCtx.drawImage(filtersCanvasImage, 0, 0);
        filtersCtx.restore();
    }

    function updateFiltersZoomButtons() {
        if (zoomInBtnFilters)   zoomInBtnFilters.disabled  = !filtersCanvasImage || filtersZoom >= 5;
        if (zoomOutBtnFilters)  zoomOutBtnFilters.disabled = !filtersCanvasImage || filtersZoom <= 0.1;
        if (resetBtnFilters)    resetBtnFilters.disabled   = !filtersCanvasImage;
        if (zoomDisplayFilters) zoomDisplayFilters.textContent = `Zoom: ${(filtersZoom * 100).toFixed(0)}%`;
    }

    function handleFiltersZoom(direction) {
        if (direction === 'in') filtersZoom = Math.min(filtersZoom + 0.2, 5);
        else                    filtersZoom = Math.max(filtersZoom - 0.2, 0.1);
        updateFiltersZoomButtons();
        drawFiltersCanvasWithZoom();
    }

    window.filtersSetImage = function(img) {
        filtersCanvasImage = img;
        filtersZoom = 1;
        filtersPan  = { x: 0, y: 0 };
        if (filtersCanvas) {
            filtersCanvas.width  = img.width;
            filtersCanvas.height = img.height;
        }
        updateFiltersZoomButtons();
        drawFiltersCanvasWithZoom();
    };

    if (zoomInBtnFilters)  zoomInBtnFilters.addEventListener('click',  () => handleFiltersZoom('in'));
    if (zoomOutBtnFilters) zoomOutBtnFilters.addEventListener('click', () => handleFiltersZoom('out'));
    if (resetBtnFilters) {
        resetBtnFilters.addEventListener('click', function () {
            filtersZoom = 1;
            filtersPan  = { x: 0, y: 0 };
            updateFiltersZoomButtons();
            drawFiltersCanvasWithZoom();
        });
    }

    if (filtersCanvas) {
        filtersCanvas.addEventListener('wheel', function (e) {
            e.preventDefault();
            handleFiltersZoom(e.deltaY < 0 ? 'in' : 'out');
        }, { passive: false });

        filtersCanvas.addEventListener('mousedown', function (e) {
            if (!filtersCanvasImage) return;
            filtersIsDragging = true;
            filtersDragStart  = { x: e.clientX, y: e.clientY };
        });
        filtersCanvas.addEventListener('mousemove', function (e) {
            if (!filtersIsDragging || !filtersCanvasImage) return;
            filtersPan.x += e.clientX - filtersDragStart.x;
            filtersPan.y += e.clientY - filtersDragStart.y;
            filtersDragStart = { x: e.clientX, y: e.clientY };
            drawFiltersCanvasWithZoom();
        });
        filtersCanvas.addEventListener('mouseup',    () => { filtersIsDragging = false; });
        filtersCanvas.addEventListener('mouseleave', () => { filtersIsDragging = false; });
    }

    updateFiltersZoomButtons();

    console.log('✅ App initialization complete');
});

// TAB MANAGEMENT is defined inline in index.html

console.log('✅ script.js fully loaded');