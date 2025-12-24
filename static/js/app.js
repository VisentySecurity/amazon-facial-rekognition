// Global state
let currentFaceIndex = null;
let currentFaceId = null;

// DOM Elements
const videoFeed = document.getElementById('videoFeed');
const facesList = document.getElementById('facesList');
const registeredFaces = document.getElementById('registeredFaces');
const statusIndicator = document.getElementById('status');
const statusText = document.getElementById('statusText');
const nameModal = document.getElementById('nameModal');
const confirmModal = document.getElementById('confirmModal');
const nameInput = document.getElementById('nameInput');
const cameraStatus = document.getElementById('cameraStatus');
const personModal = document.getElementById('personModal');
const personModalBody = document.getElementById('personModalBody');

// Camera controls
const webcamRadio = document.getElementById('webcamRadio');
const rtspRadio = document.getElementById('rtspRadio');
const webcamControls = document.getElementById('webcamControls');
const rtspControls = document.getElementById('rtspControls');
const connectWebcamBtn = document.getElementById('connectWebcamBtn');
const connectRTSPBtn = document.getElementById('connectRTSPBtn');
const webcamIndexInput = document.getElementById('webcamIndexInput');
const rtspUrlInput = document.getElementById('rtspUrlInput');

// Delete all button
const deleteAllBtn = document.getElementById('deleteAllBtn');

// Stats elements
const totalCallsEl = document.getElementById('totalCalls');
const searchCallsEl = document.getElementById('searchCalls');
const indexCallsEl = document.getElementById('indexCalls');
const callRateEl = document.getElementById('callRate');
const detectedCountEl = document.getElementById('detectedCount');
const registeredCountEl = document.getElementById('registeredCount');

// Camera type toggle
webcamRadio.addEventListener('change', () => {
    webcamControls.style.display = 'block';
    rtspControls.style.display = 'none';
});

rtspRadio.addEventListener('change', () => {
    webcamControls.style.display = 'none';
    rtspControls.style.display = 'block';
});

// Connect buttons
connectWebcamBtn.addEventListener('click', () => connectCamera(true));
connectRTSPBtn.addEventListener('click', () => connectCamera(false));

// Delete all button
deleteAllBtn.addEventListener('click', () => {
    confirmModal.classList.add('show');
});

document.getElementById('confirmDeleteBtn').addEventListener('click', async () => {
    confirmModal.classList.remove('show');
    try {
        const response = await fetch('/api/delete-all-faces', { method: 'DELETE' });
        const data = await response.json();
        if (data.success) {
            showCameraStatus(`Deleted ${data.aws_deleted} from AWS, ${data.db_deleted} from DB`, 'success');
            loadRegisteredFaces();
        } else {
            showCameraStatus('Error deleting faces', 'error');
        }
    } catch (error) {
        showCameraStatus('Error: ' + error.message, 'error');
    }
});

document.getElementById('cancelDeleteBtn').addEventListener('click', () => {
    confirmModal.classList.remove('show');
});

async function connectCamera(isWebcam) {
    const data = isWebcam 
        ? { use_webcam: true, webcam_index: parseInt(webcamIndexInput.value) }
        : { rtsp_url: rtspUrlInput.value };
    
    try {
        showCameraStatus('Connecting...', 'info');
        const response = await fetch('/api/camera/connect', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        const result = await response.json();
        
        if (result.success) {
            showCameraStatus('✓ Connected', 'success');
            videoFeed.src = `/video_feed?t=${Date.now()}`;
        } else {
            showCameraStatus('✗ ' + (result.error || 'Failed'), 'error');
        }
    } catch (error) {
        showCameraStatus('✗ ' + error.message, 'error');
    }
}

function showCameraStatus(message, type) {
    cameraStatus.textContent = message;
    cameraStatus.className = 'camera-status ' + type;
    if (type === 'success') {
        setTimeout(() => { cameraStatus.textContent = ''; cameraStatus.className = 'camera-status'; }, 3000);
    }
}

// Update detected faces
async function updateFaces() {
    try {
        const response = await fetch('/api/faces');
        const data = await response.json();
        
        detectedCountEl.textContent = data.faces.length;
        
        if (data.faces.length === 0) {
            facesList.innerHTML = '';
            return;
        }
        
        facesList.innerHTML = data.faces.map((face, index) => {
            const displayName = face.name || face.display_id || `Person ${face.person_id}`;
            const statusClass = face.is_recognized ? 'recognized' : 'unknown';
            const confidence = face.recognition_confidence ? ` (${Math.round(face.recognition_confidence)}%)` : '';
            const quality = face.quality_score ? `Q: ${Math.round(face.quality_score * 100)}%` : '';
            
            return `
                <div class="face-item ${statusClass}" onclick="openNameModal(${index}, '${face.face_id || ''}', '${displayName}')">
                    <div class="face-name">${displayName}${confidence}</div>
                    <div class="face-info">${quality}</div>
                </div>
            `;
        }).join('');
        
        // Update connection status
        statusIndicator.classList.add('connected');
        statusText.textContent = '● Connected';
    } catch (error) {
        statusIndicator.classList.remove('connected');
        statusText.textContent = '○ Disconnected';
    }
}

// Load registered faces
async function loadRegisteredFaces() {
    try {
        const response = await fetch('/api/registered-faces');
        const data = await response.json();
        
        registeredCountEl.textContent = data.faces.length;
        
        if (data.faces.length === 0) {
            registeredFaces.innerHTML = '';
            return;
        }
        
        registeredFaces.innerHTML = data.faces.map(face => `
            <div class="registered-face-item" onclick="openPersonDetails('${face.face_id}')">
                ${face.face_image_path ? `<img src="/api/face-image/${face.face_id}" class="face-thumbnail" alt="${face.name}" onerror="this.style.display='none'">` : ''}
                <span class="registered-face-name">${face.name}</span>
                <div class="registered-face-actions">
                    <button class="btn btn-small btn-primary" onclick="event.stopPropagation(); editRegisteredFace('${face.face_id}', '${face.name}')">✎</button>
                    <button class="btn btn-small btn-danger" onclick="event.stopPropagation(); deleteRegisteredFace('${face.face_id}')">✗</button>
                </div>
            </div>
        `).join('');
    } catch (error) {
        registeredFaces.innerHTML = '';
    }
}

function escapeHtml(str) {
    return (str || '').replace(/[&<>"']/g, (c) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[c]));
}

function fmtConfidence(x) {
    if (x === null || x === undefined) return '';
    return `${Math.round(Number(x))}%`;
}

function fmtQuality(q) {
    if (q === null || q === undefined) return '';
    return `${Math.round(Number(q) * 100)}%`;
}

async function openPersonDetails(faceId) {
    if (!faceId) return;
    try {
        personModalBody.innerHTML = '<div class="person-meta">Loading…</div>';
        personModal.classList.add('show');
        const resp = await fetch(`/api/person/${encodeURIComponent(faceId)}`);
        const data = await resp.json();
        if (!resp.ok) {
            personModalBody.innerHTML = `<div class="person-meta">Error: ${escapeHtml(data.error || 'Failed')}</div>`;
            return;
        }

        const p = data.person || {};
        const history = data.history || [];
        const vectors = data.aws_face_vectors || [];
        const logs = data.recognition_log || [];

        const thumbUrl = p.thumbnail_url || (p.face_id ? `/api/face-image/${p.face_id}` : '');

        personModalBody.innerHTML = `
            <div class="person-header">
                <img class="person-thumb" src="${thumbUrl}" alt="${escapeHtml(p.name)}" onerror="this.style.display='none'">
                <div class="person-title">
                    <h3>${escapeHtml(p.name || 'Unknown')}</h3>
                    <div class="person-meta">
                        <div><span class="pill">face_id</span> ${escapeHtml(p.face_id || '')}</div>
                        <div><span class="pill">aws_user_id</span> ${escapeHtml(p.aws_user_id || '')}</div>
                        <div>Created: ${escapeHtml(p.created_at || '')} · Updated: ${escapeHtml(p.updated_at || '')}</div>
                    </div>
                </div>
            </div>

            <div class="person-section">
                <div class="person-section-title">Face images used over time (history)</div>
                ${history.length ? `
                    <div class="gallery">
                        ${history.map(h => `
                            <div class="gallery-item">
                                <img src="${h.image_url || ''}" alt="" onerror="this.style.opacity=0.25">
                                <div class="gallery-caption">
                                    <div>Quality: <span class="pill ${h.is_current ? 'current' : ''}">${fmtQuality(h.quality_score)}</span></div>
                                    <div>${h.created_at || ''}</div>
                                    ${h.aws_face_id ? `<div>aws_face_id: ${escapeHtml(h.aws_face_id)}</div>` : ''}
                                </div>
                            </div>
                        `).join('')}
                    </div>
                ` : '<div class="person-meta">No history images yet.</div>'}
            </div>

            <div class="person-section">
                <div class="person-section-title">AWS face vectors associated to this user</div>
                ${vectors.length ? `
                    <table class="table">
                        <thead><tr><th>aws_face_id</th><th>quality</th><th>created</th></tr></thead>
                        <tbody>
                            ${vectors.map(v => `
                                <tr>
                                    <td>${escapeHtml(v.aws_face_id || '')}</td>
                                    <td><span class="pill good">${fmtQuality(v.quality_score)}</span></td>
                                    <td>${escapeHtml(v.created_at || '')}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                ` : '<div class="person-meta">No AWS face vectors recorded yet.</div>'}
            </div>

            <div class="person-section">
                <div class="person-section-title">Recent recognition events</div>
                ${logs.length ? `
                    <table class="table">
                        <thead><tr><th>time</th><th>confidence</th></tr></thead>
                        <tbody>
                            ${logs.map(l => `
                                <tr>
                                    <td>${escapeHtml(l.recognized_at || '')}</td>
                                    <td><span class="pill">${fmtConfidence(l.confidence)}</span></td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                ` : '<div class="person-meta">No recognition logs yet.</div>'}
            </div>
        `;
    } catch (e) {
        personModalBody.innerHTML = `<div class="person-meta">Error: ${escapeHtml(e.message || String(e))}</div>`;
    }
}

// Update API stats
async function updateStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        totalCallsEl.textContent = data.calls.total;
        searchCallsEl.textContent = data.calls.search_faces;
        indexCallsEl.textContent = data.calls.index_faces;
        callRateEl.textContent = data.calls_per_minute + '/min';
    } catch (error) {
        // Ignore stats errors
    }
}

// Open name modal
function openNameModal(index, faceId, currentName) {
    currentFaceIndex = index;
    currentFaceId = faceId;
    nameInput.value = currentName.startsWith('Person') ? '' : currentName;
    nameModal.classList.add('show');
    nameInput.focus();
}

// Edit registered face
function editRegisteredFace(faceId, currentName) {
    currentFaceIndex = null;
    currentFaceId = faceId;
    nameInput.value = currentName;
    nameModal.classList.add('show');
    nameInput.focus();
}

// Delete registered face
async function deleteRegisteredFace(faceId) {
    try {
        const response = await fetch(`/api/registered-faces/${faceId}`, { method: 'DELETE' });
        const data = await response.json();
        if (data.success) {
            loadRegisteredFaces();
        }
    } catch (error) {
        console.error('Error deleting face:', error);
    }
}

// Save name
async function saveName() {
    const name = nameInput.value.trim();
    if (!name) return;
    
    try {
        let response;
        if (currentFaceId) {
            // Update registered face
            response = await fetch(`/api/registered-faces/${currentFaceId}/name`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name })
            });
        } else if (currentFaceIndex !== null) {
            // Update detected face
            response = await fetch(`/api/faces/${currentFaceIndex}/name`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name })
            });
        }
        
        if (response && response.ok) {
            nameModal.classList.remove('show');
            loadRegisteredFaces();
        }
    } catch (error) {
        console.error('Error saving name:', error);
    }
}

// Modal event listeners
document.getElementById('saveNameBtn').addEventListener('click', saveName);
document.getElementById('cancelNameBtn').addEventListener('click', () => nameModal.classList.remove('show'));

document.querySelectorAll('.close').forEach(el => {
    el.addEventListener('click', () => {
        nameModal.classList.remove('show');
        confirmModal.classList.remove('show');
        if (personModal) personModal.classList.remove('show');
    });
});

nameInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') saveName();
});

// Close modals on outside click
window.addEventListener('click', (e) => {
    if (e.target === nameModal) nameModal.classList.remove('show');
    if (e.target === confirmModal) confirmModal.classList.remove('show');
    if (personModal && e.target === personModal) personModal.classList.remove('show');
});

// Check camera status
async function checkCameraStatus() {
    try {
        const response = await fetch('/api/camera/status');
        const data = await response.json();
        
        if (data.connected) {
            statusIndicator.classList.add('connected');
            statusText.textContent = '● Connected';
        }
    } catch (error) {
        // Ignore
    }
}

// Initialize
checkCameraStatus();
loadRegisteredFaces();
updateStats();

// Update intervals
setInterval(updateFaces, 500);
setInterval(loadRegisteredFaces, 5000);
setInterval(updateStats, 2000);
