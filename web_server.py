"""
Flask Web Server for Torrent Downloader
Real-time WebSocket updates with async download management
"""

import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import json

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS

from torrent_downloader.core.async_downloader import AsyncAria2cDownloader
from torrent_downloader.core.scanner import TorrentScanner
from torrent_downloader.config.settings import Config
from torrent_downloader.utils.security import SecurityValidator


app = Flask(__name__)
app.config['SECRET_KEY'] = 'torrent-downloader-secret-key'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global state
downloads: Dict[str, dict] = {}
current_folder: Optional[Path] = None
config = Config.load()


@app.route('/')
def index():
    """Serve the main UI"""
    return render_template('index.html')


@app.route('/api/scan', methods=['POST'])
def scan_folder():
    """Scan folder for torrent files"""
    global current_folder

    data = request.json
    folder_path = data.get('folder_path', '.')

    # Expand common shortcuts
    folder_path = folder_path.strip()

    # Expand ~ to home directory
    if folder_path.startswith('~'):
        folder_path = str(Path.home() / folder_path[2:] if len(folder_path) > 1 else Path.home())

    # Handle common folder shortcuts
    shortcuts = {
        'Downloads': Path.home() / 'Downloads',
        'Documents': Path.home() / 'Documents',
        'Desktop': Path.home() / 'Desktop',
        'Music': Path.home() / 'Music',
        'Videos': Path.home() / 'Videos',
        'Pictures': Path.home() / 'Pictures',
    }

    if folder_path in shortcuts:
        folder_path = str(shortcuts[folder_path])

    try:
        current_folder = Path(folder_path).resolve()
        validator = SecurityValidator()
        scanner = TorrentScanner(validator)

        torrents = scanner.find_torrents(str(current_folder))

        torrent_list = [
            {
                'id': str(t.name),
                'name': t.name,
                'path': str(t),
                'size': t.stat().st_size if t.exists() else 0
            }
            for t in torrents
        ]

        logger.info(f"Scanned {current_folder}: found {len(torrent_list)} torrents")

        return jsonify({
            'success': True,
            'folder': str(current_folder),
            'torrents': torrent_list,
            'count': len(torrent_list)
        })

    except Exception as e:
        logger.error(f"Scan error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/downloads', methods=['GET'])
def get_downloads():
    """Get current download status"""
    return jsonify({
        'success': True,
        'downloads': list(downloads.values())
    })


@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logger.info('Client connected')
    emit('connected', {'status': 'ready'})


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnect"""
    logger.info('Client disconnected')


@socketio.on('start_download')
def handle_start_download(data):
    """Start downloading selected torrents"""
    try:
        torrent_paths = data.get('torrents', [])

        if not torrent_paths:
            emit('download_error', {'error': 'No torrents selected'})
            return

        # Convert to Path objects
        torrent_files = [Path(p) for p in torrent_paths]

        # Initialize downloads
        for torrent in torrent_files:
            download_id = str(torrent.name)
            downloads[download_id] = {
                'id': download_id,
                'name': torrent.name,
                'status': 'queued',
                'progress': 0,
                'speed': 0,
                'eta': None,
                'started_at': datetime.now().isoformat()
            }

        emit('downloads_started', {
            'count': len(torrent_files),
            'downloads': list(downloads.values())
        })

        download_dir = data.get('downloadDir')

        # Start async download in background
        socketio.start_background_task(run_download, torrent_files, download_dir)

    except Exception as e:
        logger.error(f"Start download error: {e}")
        emit('download_error', {'error': str(e)})


def run_download(torrent_files: List[Path], download_dir_Override: str = None):
    """Background task to run download"""
    try:
        logger.info(f"Starting download for {len(torrent_files)} torrents")
        print(f"\n🚀 Starting download for {len(torrent_files)} torrents...")

        # Create new event loop for this thread
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # Determine download directory
        if download_dir_Override:
            # Handle user input (including ~ expansion)
            download_dir = Path(download_dir_Override).expanduser().resolve()
        else:
            download_dir = current_folder or Path.cwd() / "downloads"

        # Create directory if it doesn't exist
        download_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"[DEBUG] Download directory: {download_dir}")
        logger.info(f"[DEBUG] Torrent files: {[str(t) for t in torrent_files]}")
        print(f"📁 Download directory: {download_dir}")

        downloader = AsyncAria2cDownloader(
            download_dir=str(download_dir),
            config=config,
            setup_signals=False  # Disable signal handlers in background thread
        )

        # Progress callback for real-time WebSocket updates
        def on_progress(data: dict):
            """Emit progress updates via WebSocket"""
            # Update all active downloads with the progress data
            for torrent in torrent_files:
                download_id = str(torrent.name)
                if download_id in downloads:
                    # Merge partial updates
                    if 'progress' in data:
                        downloads[download_id]['progress'] = data['progress']
                    if 'speed' in data:
                        downloads[download_id]['speed'] = data['speed']
                    if 'eta' in data:
                        downloads[download_id]['eta'] = data['eta']
                    if 'seeders' in data:
                        downloads[download_id]['seeders'] = data.get('seeders', 0)
                    if 'connections' in data:
                        downloads[download_id]['connections'] = data.get('connections', 0)
                    if 'status' in data:
                        downloads[download_id]['status'] = data['status']

                    # Emit update to all clients
                    socketio.emit('download_update', downloads[download_id])
                    logger.debug(f"[WS] Emitted progress for {download_id}: {data.get('progress', '?')}%")

        # Update status
        for torrent in torrent_files:
            download_id = str(torrent.name)
            if download_id in downloads:
                downloads[download_id]['status'] = 'downloading'
                socketio.emit('download_update', downloads[download_id])

        logger.info("[DEBUG] Calling downloader.download()...")
        # Run download with progress callback
        success = loop.run_until_complete(
            downloader.download(torrent_files, use_rich=False, progress_callback=on_progress)
        )

        logger.info(f"[DEBUG] Download completed with success={success}")
        print(f"✅ Download completed: success={success}")

        # Update final status
        status = 'completed' if success else 'failed'
        for torrent in torrent_files:
            download_id = str(torrent.name)
            if download_id in downloads:
                downloads[download_id]['status'] = status
                downloads[download_id]['progress'] = 100 if success else downloads[download_id].get('progress', 0)
                socketio.emit('download_update', downloads[download_id])

        socketio.emit('downloads_complete', {'success': success})

    except Exception as e:
        error_msg = f"Download error: {type(e).__name__}: {str(e)}"
        logger.error(error_msg, exc_info=True)
        print(f"❌ {error_msg}")
        import traceback
        traceback.print_exc()

        socketio.emit('download_error', {'error': str(e)})
    finally:
        loop.close()


@socketio.on('pause_download')
def handle_pause_download(data):
    """Pause a download"""
    download_id = data.get('id')
    if download_id in downloads:
        downloads[download_id]['status'] = 'paused'
        emit('download_update', downloads[download_id])


@socketio.on('resume_download')
def handle_resume_download(data):
    """Resume a download"""
    download_id = data.get('id')
    if download_id in downloads:
        downloads[download_id]['status'] = 'downloading'
        emit('download_update', downloads[download_id])


@socketio.on('cancel_download')
def handle_cancel_download(data):
    """Cancel a download"""
    download_id = data.get('id')
    if download_id in downloads:
        downloads[download_id]['status'] = 'cancelled'
        emit('download_update', downloads[download_id])


if __name__ == '__main__':
    print('='*60)
    print('🌐 Torrent Downloader Web UI')
    print('='*60)
    print('📍 URL: http://localhost:8000')
    print('🔧 Backend: Flask + WebSocket')
    print('⚡ Real-time updates enabled')
    print('='*60)

    socketio.run(app, host='0.0.0.0', port=8000, debug=True)
