// Torrent Downloader Web Client
// Real-time WebSocket communication

const socket = io();

// State
let selectedTorrents = new Set();
let currentFolder = '.';

// DOM Elements
const themeToggle = document.getElementById('themeToggle');
const folderPath = document.getElementById('folderPath');
const filePicker = document.getElementById('filePicker');
const browseButton = document.getElementById('browseButton');
const scanButton = document.getElementById('scanButton');
const folderStatus = document.getElementById('folderStatus');
const torrentsList = document.getElementById('torrentsList');
const torrentCount = document.getElementById('torrentCount');
const downloadSelectedButton = document.getElementById('downloadSelectedButton');
const selectedCount = document.getElementById('selectedCount');
const selectionActions = document.getElementById('selectionActions');
const downloadsList = document.getElementById('downloadsList');
const activeCount = document.getElementById('activeCount');
const connectionStatus = document.getElementById('connectionStatus');
const wsStatus = document.getElementById('wsStatus');
const globalStats = document.getElementById('globalStats');

// Theme Management
const initTheme = () => {
  const savedTheme = localStorage.getItem('theme') || 'light';
  document.documentElement.classList.toggle('dark', savedTheme === 'dark');
};

themeToggle.addEventListener('click', () => {
  const isDark = document.documentElement.classList.toggle('dark');
  localStorage.setItem('theme', isDark ? 'dark' : 'light');
});

// File Picker for .torrent files
browseButton.addEventListener('click', () => {
  filePicker.click();
});

filePicker.addEventListener('change', (e) => {
  const files = Array.from(e.target.files);
  if (files.length > 0) {
    // Convert FileList to paths and add to selection
    const torrentFiles = files.filter(f => f.name.endsWith('.torrent'));

    if (torrentFiles.length > 0) {
      // Add selected files to torrents list directly
      const torrentItems = torrentFiles.map(file => ({
        id: file.name,
        name: file.name,
        path: file.name, // Browser can't give us real path
        size: file.size,
        fileObject: file
      }));

      // Update UI
      selectedTorrents = new Set(); // Reset to Set for consistency
      displayTorrents(torrentItems);


      folderStatus.innerHTML = `<span class="status-success">✓ Selected ${torrentFiles.length} torrent file(s)</span>`;

      console.log(`Selected ${torrentFiles.length} .torrent files`);
    } else {
      folderStatus.innerHTML = '<span class="status-error">✗ No .torrent files selected</span>';
    }
  }
});

// Scan Folder
scanButton.addEventListener('click', async () => {
  const path = folderPath.value.trim();
  if (!path) return;

  scanButton.disabled = true;
  scanButton.textContent = 'Scanning...';

  try {
    const response = await fetch('/api/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ folder_path: path })
    });

    const data = await response.json();

    if (data.success) {
      currentFolder = data.folder;
      displayTorrents(data.torrents);
      folderStatus.textContent = `✓ Found ${data.count} torrent files in ${data.folder}`;
      folderStatus.style.borderColor = 'var(--primary)';
      folderStatus.style.background = 'rgba(224, 93, 56, 0.05)';
      folderStatus.style.color = 'var(--foreground)';
    } else {
      folderStatus.textContent = `✗ Error: ${data.error}`;
      folderStatus.style.borderColor = 'var(--destructive)';
      folderStatus.style.background = 'rgba(239, 68, 68, 0.05)';
    }
  } catch (error) {
    folderStatus.textContent = `✗ Network error: ${error.message}`;
  } finally {
    scanButton.disabled = false;
    scanButton.innerHTML = `
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor">
        <path d="M17 17l-5-5m2-5a7 7 0 11-14 0 7 7 0 0114 0z" stroke-width="2" stroke-linecap="round"/>
      </svg>
      Scan
    `;
  }
});

// Display Torrents
function displayTorrents(torrents) {
  torrentCount.textContent = `${torrents.length} files`;

  if (torrents.length === 0) {
    torrentsList.innerHTML = `
      <svg width="64" height="64" viewBox="0 0 64 64" fill="none" stroke="var(--muted-foreground)">
        <path d="M32 8L8 20V44L32 56L56 44V20L32 8Z" stroke-width="2"/>
      </svg>
      <p>No torrents found in this folder</p>
    `;
    torrentsList.className = 'torrents-list empty-state';
    return;
  }

  torrentsList.className = 'torrents-list';
  torrentsList.innerHTML = torrents.map(torrent => `
    <div class="torrent-item" data-id="${torrent.id}" data-path="${torrent.path}">
      <input type="checkbox" class="torrent-checkbox" data-id="${torrent.id}">
      <div class="torrent-info">
        <div class="torrent-name">${torrent.name}</div>
        <div class="torrent-size">${formatBytes(torrent.size)}</div>
      </div>
    </div>
  `).join('');

  // Attach checkbox listeners
  document.querySelectorAll('.torrent-checkbox').forEach(checkbox => {
    checkbox.addEventListener('change', (e) => {
      const id = e.target.dataset.id;
      const item = e.target.closest('.torrent-item');

      if (e.target.checked) {
        selectedTorrents.add(item.dataset.path);
        item.classList.add('selected');
      } else {
        selectedTorrents.delete(item.dataset.path);
        item.classList.remove('selected');
      }

      updateSelection();
    });
  });
}

// Update Selection UI
function updateSelection() {
  selectedCount.textContent = selectedTorrents.size;
  selectionActions.style.display = selectedTorrents.size > 0 ? 'block' : 'none';
}

// Download Selected
downloadSelectedButton.addEventListener('click', () => {
  if (selectedTorrents.size === 0) return;

  const torrents = Array.from(selectedTorrents);
  const downloadPathInput = document.getElementById('downloadPath');
  const downloadDir = downloadPathInput ? downloadPathInput.value : '';

  socket.emit('start_download', {
    torrents,
    downloadDir
  });

  selectedTorrents.clear();
  document.querySelectorAll('.torrent-checkbox').forEach(cb => {
    cb.checked = false;
    cb.closest('.torrent-item').classList.remove('selected');
  });
  updateSelection();
});

// WebSocket Event Handlers
socket.on('connect', () => {
  console.log('WebSocket connected');
  connectionStatus.textContent = 'Connected';
  wsStatus.classList.add('connected');
});

socket.on('disconnect', () => {
  console.log('WebSocket disconnected');
  connectionStatus.textContent = 'Disconnected';
  wsStatus.classList.remove('connected');
});

socket.on('connected', (data) => {
  console.log('Server ready:', data);
});

socket.on('downloads_started', (data) => {
  console.log('Downloads started:', data);
  displayDownloads(data.downloads);
});

socket.on('download_update', (download) => {
  console.log('Download update:', download);
  updateDownload(download);
});

socket.on('downloads_complete', (data) => {
  console.log('Downloads complete:', data);
  globalStats.textContent = data.success ? '✓ All downloads completed' : '✗ Some downloads failed';
});

socket.on('download_error', (data) => {
  console.error('Download error:', data);
  globalStats.textContent = `✗ Error: ${data.error}`;
});

// Display Downloads
function displayDownloads(downloads) {
  activeCount.textContent = `${downloads.length} active`;

  if (downloads.length === 0) {
    downloadsList.innerHTML = `
      <svg width="64" height="64" viewBox="0 0 64 64" fill="none" stroke="var(--muted-foreground)">
        <circle cx="32" cy="32" r="20" stroke-width="2"/>
        <path d="M32 22v20m-10-10h20" stroke-width="2" stroke-linecap="round"/>
      </svg>
      <p>No active downloads</p>
    `;
    downloadsList.className = 'downloads-list empty-state';
    return;
  }

  downloadsList.className = 'downloads-list';
  downloadsList.innerHTML = downloads.map(createDownloadHTML).join('');
}

// Update SingleDownload
function updateDownload(download) {
  const existingItem = document.querySelector(`[data-download-id="${download.id}"]`);

  if (existingItem) {
    existingItem.outerHTML = createDownloadHTML(download);
  } else {
    const emptyState = downloadsList.querySelector('.empty-state');
    if (emptyState) {
      downloadsList.className = 'downloads-list';
      downloadsList.innerHTML = '';
    }
    downloadsList.insertAdjacentHTML('beforeend', createDownloadHTML(download));
  }

  // Update active count
  const activeDownloads = document.querySelectorAll('.download-item').length;
  activeCount.textContent = `${activeDownloads} active`;
}

// Create Download HTML with premium cyberpunk design
function createDownloadHTML(download) {
  const statusClass = `status-${download.status}`;
  const progress = download.progress || 0;
  const speed = download.speed || 0;
  const eta = download.eta || '--:--';
  const seeders = download.seeders || 0;
  const connections = download.connections || 0;

  // Status icon based on state
  const statusIcons = {
    downloading: '⬇️',
    paused: '⏸️',
    completed: '✅',
    failed: '❌',
    cancelled: '🚫',
    queued: '⏳'
  };
  const statusIcon = statusIcons[download.status] || '📦';

  return `
    <div class="download-item ${statusClass}" data-download-id="${download.id}">
      <div class="download-header">
        <div class="download-name" title="${download.name}">
          <span class="status-icon">${statusIcon}</span>
          ${download.name}
        </div>
        <div class="download-status ${statusClass}">${download.status}</div>
      </div>

      <div class="download-progress-container">
        <div class="download-progress-bar">
          <div class="download-progress-fill ${download.status === 'downloading' ? 'animated' : ''}"
               style="width: ${progress}%">
            <div class="progress-glow"></div>
          </div>
        </div>
        <span class="progress-text">${progress.toFixed(1)}%</span>
      </div>

      <div class="download-stats">
        <div class="stat-item speed">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>
          </svg>
          <span>${formatSpeed(speed)}</span>
        </div>
        <div class="stat-item eta">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="10"/>
            <path d="M12 6v6l4 2"/>
          </svg>
          <span>${eta}</span>
        </div>
        <div class="stat-item peers">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/>
            <circle cx="9" cy="7" r="4"/>
            <path d="M23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/>
          </svg>
          <span class="peer-count">${seeders > 0 ? `${seeders} seeds` : `${connections} conn`}</span>
        </div>
      </div>

      <div class="download-controls">
        ${download.status === 'downloading' ? `
          <button class="btn-control btn-pause" onclick="pauseDownload('${download.id}')" title="Pause">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
              <rect x="4" y="3" width="3" height="10" rx="1"/>
              <rect x="9" y="3" width="3" height="10" rx="1"/>
            </svg>
          </button>
        ` : ''}
        ${download.status === 'paused' ? `
          <button class="btn-control btn-resume" onclick="resumeDownload('${download.id}')" title="Resume">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
              <path d="M5 3l8 5-8 5V3z"/>
            </svg>
          </button>
        ` : ''}
        <button class="btn-control btn-cancel" onclick="cancelDownload('${download.id}')" title="Cancel">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M4 4l8 8m0-8l-8 8"/>
          </svg>
        </button>
      </div>
    </div>
  `;
}

// Download Controls
function pauseDownload(id) {
  socket.emit('pause_download', { id });
}

function resumeDownload(id) {
  socket.emit('resume_download', { id });
}

function cancelDownload(id) {
  socket.emit('cancel_download', { id });
}

// Utilities
function formatBytes(bytes) {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function formatSpeed(bytesPerSec) {
  if (bytesPerSec === 0) return '0 B/s';
  const k = 1024;
  const sizes = ['B/s', 'KB/s', 'MB/s', 'GB/s'];
  const i = Math.floor(Math.log(bytesPerSec) / Math.log(k));
  return parseFloat((bytesPerSec / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Initialize
initTheme();
