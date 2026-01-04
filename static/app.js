const appState = {
    sessionId: null,
    messages: [],
    files: {},
    ws: null,
};

function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    appState.ws = new WebSocket(`${protocol}//${window.location.host}:8000/ws/chat`);

    appState.ws.onopen = () => {
        console.log('WebSocket connected');
        setStatus('connected', true);
        addSystemMessage('System', 'Connected to Multi-Agent Orchestrator', 'system');
    };

    appState.ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        handleMessage(data);
    };

    appState.ws.onclose = () => {
        console.log('WebSocket disconnected');
        setStatus('disconnected', false);
        addSystemMessage('System', 'Disconnected from server', 'system');
    };

    appState.ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        setStatus('error', false);
        addSystemMessage('System', 'Connection error', 'error');
    };
}

function handleMessage(data) {
    switch (data.type) {
        case 'agent_action':
            addAgentMessage(data.data);
            if (data.data.action === 'complete') {
                setStatus('complete', true);
            }
            break;
        case 'state_update':
            updateState(data.data);
            break;
        case 'file_update':
            updateFiles(data.data);
            break;
        case 'error':
            addSystemMessage('System', data.data.error, 'error');
            setStatus('error', false);
            break;
    }
}

function addAgentMessage(agentData) {
    const conversationEl = document.getElementById('conversation');
    const messages = appState.messages;
    const agentColors = {
        'pm': '#3B82F6',
        'manager': '#10B981',
        'engineer': '#F59E0B',
        'tester': '#8B5CF6',
        'user': '#666666',
        'system': '#999',
    };

    const agentNames = {
        'pm': '🔵 Product Manager',
        'manager': '🟢 Technical Manager',
        'engineer': '🟠 Software Engineer',
        'tester': '🟣 QA Tester',
        'user': '👤 User',
        'system': '⚙️ System',
    };

    const agentColor = agentColors[agentData.agent] || '#66666';

    const agentName = agentNames[agentData.agent] || 'Unknown';

    const messageEl = document.createElement('div');
    messageEl.className = `message ${agentData.agent}`;

    messageEl.innerHTML = `
        <div class="message-sender">${agentName}</div>
        <div class="message-content">${agentData.content}</div>
        <div class="message-time">${new Date().toLocaleTimeString()}</div>
    `;

    conversationEl.appendChild(messageEl);
    messages.push(agentData);

    conversationEl.scrollTop = conversationEl.scrollHeight;
}

function updateState(state) {
    appState.currentState = state;
}

function updateFiles(data) {
    appState.files = data.files || {};
    renderFiles();
}

function renderFiles() {
    const filesEl = document.getElementById('files');
    filesEl.innerHTML = '';

    if (Object.keys(appState.files).length === 0) {
        filesEl.innerHTML = '<p>No files generated yet</p>';
        return;
    }

    const sortedFiles = Object.entries(appState.files).sort((a, b) => a[0].localeCompare(b[0]));

    sortedFiles.forEach(([filename, content], index) => {
        const fileEl = document.createElement('div');
        fileEl.className = 'file-item';

        fileEl.innerHTML = `
            <div class="file-name">📄 ${filename}</div>
            <div class="file-actions">
                <button class="download-btn" onclick="downloadFile('${filename}')">Download</button>
                <button class="preview-btn" onclick="previewFile('${filename}')">Preview</button>
            </div>
        `;

        filesEl.appendChild(fileEl);
    });

    filesEl.innerHTML = sortedFiles.map(([filename, _]) => {
        return `
            <div class="file-item">
                <div class="file-name">📄 ${filename}</div>
                <div class="file-actions">
                    <button class="download-btn" onclick="downloadFile('${filename}')">Download</button>
                    <button class="preview-btn" onclick="previewFile('${filename}')">Preview</button>
                </div>
            </div>
        `;
    }).join('');
}

function setStatus(status, isConnected) {
    const statusEl = document.getElementById('status');
    const statusText = {
        'connected': '🟢 Connected',
        'disconnected': '🔴 Disconnected',
        'error': '❌ Error',
        'working': '🔄 Working...',
        'complete': '✅ Complete',
    };

    statusEl.textContent = statusText[status];
    statusEl.className = `status-indicator status-${status}`;

    if (status === 'connected') {
        statusEl.style.background = '#4caf50';
    }
}

function addSystemMessage(agent, message, type = 'user') {
    const conversationEl = document.getElementById('conversation');
    const agentColors = {
        'pm': '#3B82F6',
        'manager': '#10B981',
        'engineer': '#F59E0B',
        'tester': '#8B5CF6',
        'user': '#666666',
        'system': '#999',
    };

    const agentColor = agentColors[type] || '#66666';

    const messageEl = document.createElement('div');
    messageEl.className = `message system`;
    messageEl.style.borderLeftColor = agentColor;

    messageEl.innerHTML = `<div class="message-content">${message}</div>`;

    conversationEl.appendChild(messageEl);
    conversationEl.scrollTop = conversationEl.scrollHeight;
}

async function sendMessage() {
    const inputEl = document.getElementById('userInput');
    const message = inputEl.value.trim();

    if (!message || !appState.sessionId) {
        return;
    }

    inputEl.value = '';
    setStatus('working', true);

    try {
        const response = await fetch('/api/message', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                session_id: appState.sessionId,
                message: message,
                sender: 'user',
            }),
        });

        const data = await response.json();

        if (data.thought && data.action) {
            addAgentMessage(data);
        }

        setStatus('working', false);
    } catch (error) {
        console.error('Failed to send message:', error);
        addSystemMessage('System', 'Failed to send message', 'error');
        setStatus('error', false);
    }
}

async function startSession() {
    const inputEl = document.getElementById('userInput');
    const message = inputEl.value.trim();

    if (!message) {
        addSystemMessage('System', 'Please describe what you want to build', 'system');
        return;
    }

    setStatus('working', true);

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                requirement: message,
            }),
        });

        const data = await response.json();

        if (data.session_id) {
            appState.sessionId = data.session_id;
            appState.currentState = data.state;

            inputEl.value = '';
            document.title = `Session: ${data.session_id}`;

            addAgentMessage(data.first_message);

            setStatus('connected', true);
        }
    } catch (error) {
        console.error('Failed to start session:', error);
        addSystemMessage('System', 'Failed to start session', 'error');
        setStatus('error', false);
    }
}

async function downloadFile(filename) {
    setStatus('working', true);

    try {
        const response = await fetch(`/api/files/${appState.sessionId}/download`);

        if (!response.ok) {
            throw new Error('Download failed');
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);

        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);

        setStatus('connected', true);
    } catch (error) {
        console.error('Failed to download file:', error);
        addSystemMessage('System', 'Failed to download file', 'error');
        setStatus('error', false);
    }
}

async function previewFile(filename) {
    const files = appState.files;
    const content = files[filename];

    if (!content) {
        addSystemMessage('System', `No preview for ${filename}`, 'system');
        return;
    }

    setStatus('working', true);

    const previewModal = document.createElement('div');
    previewModal.style.cssText = `
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        background: rgba(0, 0, 0, 0.9);
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.5);
        z-index: 1000;
    `;

    const titleEl = document.createElement('h3');
    titleEl.textContent = `Preview: ${filename}`;
    titleEl.style.marginTop = "0 0 10px";

    const closeBtn = document.createElement('button');
    closeBtn.textContent = 'Close';
    closeBtn.style.marginTop = "10px";
    closeBtn.onclick = () => document.body.removeChild(previewModal);

    const contentEl = document.createElement('pre');
    contentEl.textContent = content;
    contentEl.style.background = "#f5f5";
    contentEl.style.padding = "10px";
    contentEl.style.overflow = "auto";
    contentEl.style.borderRadius = "4px";

    previewModal.appendChild(titleEl);
    previewModal.appendChild(contentEl);
    previewModal.appendChild(closeBtn);

    document.body.appendChild(previewModal);

    closeBtn.focus();
    setStatus('connected', true);
}

document.addEventListener('DOMContentLoaded', () => {
    console.log('App loaded');
    
    const sendBtn = document.getElementById('sendBtn');
    const inputEl = document.getElementById('userInput');

    sendBtn.addEventListener('click', () => {
        if (appState.sessionId) {
            sendMessage();
        } else {
            startSession();
        }
    });

    inputEl.addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (appState.sessionId) {
                sendMessage();
            } else {
                startSession();
            }
        }
    });
});
