"""Async download execution with asyncio"""

import asyncio
import logging
import re
import signal
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Any

from tenacity import (
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    AsyncRetrying
)

from ..utils.security import SecurityValidator
from ..utils.system import SystemDetector
from ..config.settings import Config
from .downloader import DownloadStats


logger = logging.getLogger(__name__)


class AsyncAria2cDownloader:
    """Async aria2c downloader with non-blocking I/O"""

    def __init__(
        self,
        download_dir: str,
        config: Config,
        setup_signals: bool = True
    ):
        """Initialize async downloader

        Args:
            download_dir: Directory for downloads
            config: Application config
            setup_signals: Whether to setup signal handlers (disable for web/threaded contexts)
        """
        self.download_dir = Path(download_dir)
        self.config = config
        self.validator = SecurityValidator()
        self.stats = None
        self.system = SystemDetector() # Keep this, it's used elsewhere
        self.session_file = self.download_dir / ".aria2c_session.txt"
        self._current_process: Optional[asyncio.subprocess.Process] = None
        self._shutdown_requested = False

        # Only setup signal handlers in main thread (CLI mode)
        if setup_signals:
            self._setup_signal_handlers()

    def _setup_signal_handlers(self) -> None:
        """Setup graceful shutdown handlers for SIGINT and SIGTERM"""
        def signal_handler(signum, frame):
            """Handle shutdown signals"""
            signal_name = "SIGINT" if signum == signal.SIGINT else "SIGTERM"
            logger.info(f"Received {signal_name}, initiating graceful shutdown...")
            print(f"\n⚠️  {signal_name} received - shutting down gracefully...")
            self._shutdown_requested = True

            # Terminate aria2c if running
            if self._current_process and self._current_process.returncode is None:
                try:
                    self._current_process.terminate()
                    logger.info("Terminated aria2c process")
                except Exception as e:
                    logger.error(f"Error terminating process: {e}")

            # Exit with appropriate code
            sys.exit(128 + signum)

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        logger.debug("Signal handlers registered for SIGINT and SIGTERM")

    async def download(
        self,
        torrent_files: List[Path],
        use_rich: bool = True,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None
    ) -> bool:
        """
        Download torrents asynchronously with progress tracking

        Args:
            torrent_files: List of torrent file paths
            use_rich: Use Rich TUI for progress display
            progress_callback: Optional callback for progress updates
                               Called with dict: {filename, progress, speed, eta, peers, status}

        Returns:
            True if all downloads successful
        """
        self._progress_callback = progress_callback
        if not torrent_files:
            logger.warning("No torrents selected")
            print("📭 No torrents selected")
            return False

        # Create download directory
        try:
            self.download_dir.mkdir(parents=True, exist_ok=True)
        except PermissionError:
            print(f"❌ Permission denied: Cannot create {self.download_dir}")
            return False

        # Initialize stats
        self.stats = DownloadStats(total_files=len(torrent_files))

        # Build command with torrent files as arguments
        # Convert Path objects to strings (no quoting needed for subprocess_exec)
        file_paths = [str(path.resolve()) for path in torrent_files]
        logger.info(f"[DEBUG] Resolved {len(file_paths)} torrent file paths")
        for i, fp in enumerate(file_paths):
            logger.info(f"[DEBUG]   [{i+1}] {fp}")
        cmd = self._build_command(file_paths)
        logger.info(f"[DEBUG] Built aria2c command with {len(cmd)} arguments")

        # Display header
        self._print_header(torrent_files)

        try:
            # Run download with async retry logic (no input_data needed)
            success = await self._run_download_with_retry(
                cmd, use_rich
            )

            # Send notification
            if success:
                self._send_completion_notification(len(torrent_files))

            return success

        except KeyboardInterrupt:
            print("\n⚠️  Download cancelled by user")
            logger.info("Download cancelled by user")
            return False
        except Exception as e:
            print(f"❌ Download error after retries: {e}")
            logger.error(f"Download error: {e}", exc_info=True)
            return False

    def _build_command(self, torrent_files: List[str] = None) -> List[str]:
        """Build aria2c command with optional torrent files as arguments"""
        cmd = [
            "aria2c",
            f"--dir={self.download_dir}",
            "--seed-time=0",
            f"--max-concurrent-downloads={self.config.download.max_concurrent}",
            f"--max-connection-per-server={self.config.aria2c.max_connections}",
            f"--split={self.config.aria2c.split}",
            f"--min-split-size={self.config.aria2c.min_split_size}",
            f"--disk-cache={self.config.aria2c.disk_cache}",
            f"--file-allocation={self.config.aria2c.file_allocation}",
            "--continue=true",
            "--allow-overwrite=false",
            "--auto-file-renaming=true",
            "--summary-interval=1",
            "--human-readable=true",
            "--download-result=full",
            "--console-log-level=info",
            "--show-console-readout=true",
            f"--save-session={self.session_file}",
            "--save-session-interval=30",
        ]

        # Load previous session if exists
        if self.session_file.exists():
            logger.info("Found session file, will resume incomplete downloads")
            print("🔄 Resuming from previous session...")
            cmd.append(f"--input-file={self.session_file}")

        # Add torrent files using --torrent-file flag (CRITICAL FIX)
        # aria2c expects .torrent files via -T/--torrent-file, NOT as raw path arguments
        if torrent_files:
            for tf in torrent_files:
                cmd.extend(["--torrent-file", tf])
                logger.info(f"[DEBUG] Added --torrent-file {tf}")

        logger.info(f"[DEBUG] Final aria2c command: {' '.join(cmd)}")
        return cmd

    async def _run_download_with_retry(
        self,
        cmd: List[str],
        use_rich: bool
    ) -> bool:
        """Execute download with async retry logic"""
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type((Exception,)),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True
        ):
            with attempt:
                return await self._run_download(cmd, use_rich)

    async def _run_download(
        self,
        cmd: List[str],
        use_rich: bool
    ) -> bool:
        """Execute aria2c download process asynchronously"""
        logger.info(f"[DEBUG] _run_download starting...")
        logger.info(f"[DEBUG] Command: {cmd}")

        # Create subprocess (no stdin needed, files passed as args)
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT
        )
        logger.info(f"[DEBUG] aria2c process started with PID: {process.pid}")

        # Track process for signal handlers
        self._current_process = process

        # Stream output asynchronously
        await self._stream_output_async(process)

        # Wait for completion
        returncode = await process.wait()

        # Clear process reference
        self._current_process = None

        # Check if shutdown was requested
        if self._shutdown_requested:
            logger.info("Shutdown completed gracefully")
            print("✅ Download state saved, shutdown complete")
            return False

        # Check result
        if returncode == 0:
            logger.info("[DEBUG] aria2c completed successfully (exit code 0)")
            self._print_success()
            return True
        else:
            error_msg = f"aria2c exited with code {returncode}"
            logger.error(f"[DEBUG] aria2c FAILED: {error_msg}")
            print(f"\n❌ {error_msg}")
            logger.error(error_msg)
            raise RuntimeError(error_msg)

    async def _stream_output_async(
        self,
        process: asyncio.subprocess.Process
    ) -> None:
        """Stream aria2c output asynchronously and parse progress"""
        # Regex patterns for aria2c output
        # Example: [#abc123 45MiB/1.2GiB(3%) CN:16 DL:5.2MiB ETA:3m45s]
        progress_pattern = re.compile(
            r'\[#[a-f0-9]+ '
            r'(?P<downloaded>[\d.]+[KMGT]?i?B)/'
            r'(?P<total>[\d.]+[KMGT]?i?B)'
            r'\((?P<percent>\d+)%\)'
            r'(?: CN:(?P<connections>\d+))?'
            r'(?: SD:(?P<seeders>\d+))?'
            r'(?: DL:(?P<speed>[\d.]+[KMGT]?i?B))?'
            r'(?: UL:(?P<upload>[\d.]+[KMGT]?i?B))?'
            r'(?: ETA:(?P<eta>[\dhms]+))?'
        , re.IGNORECASE)

        # Alternative simpler pattern for speed line
        speed_pattern = re.compile(
            r'DL:(?P<speed>[\d.]+[KMGT]?i?B)/s'
        , re.IGNORECASE)

        while True:
            line = await process.stdout.readline()
            if not line:
                break

            decoded_line = line.decode().strip()
            print(decoded_line)  # Still print to console
            logger.debug(f"[aria2c] {decoded_line}")

            # Try to parse progress from the line
            if self._progress_callback:
                match = progress_pattern.search(decoded_line)
                if match:
                    progress_data = {
                        'progress': int(match.group('percent')),
                        'downloaded': match.group('downloaded'),
                        'total': match.group('total'),
                        'speed': self._parse_speed(match.group('speed')) if match.group('speed') else 0,
                        'speed_str': f"{match.group('speed')}/s" if match.group('speed') else '0 B/s',
                        'eta': match.group('eta') or '--:--',
                        'connections': int(match.group('connections') or 0),
                        'seeders': int(match.group('seeders') or 0),
                        'status': 'downloading'
                    }
                    logger.info(f"[DEBUG] Parsed progress: {progress_data}")
                    try:
                        self._progress_callback(progress_data)
                    except Exception as e:
                        logger.error(f"Progress callback error: {e}")
                else:
                    # Check for speed-only pattern
                    speed_match = speed_pattern.search(decoded_line)
                    if speed_match:
                        speed_str = speed_match.group('speed')
                        progress_data = {
                            'speed': self._parse_speed(speed_str),
                            'speed_str': f"{speed_str}/s",
                            'status': 'downloading'
                        }
                        try:
                            self._progress_callback(progress_data)
                        except Exception as e:
                            logger.error(f"Progress callback error: {e}")

    def _parse_speed(self, speed_str: Optional[str]) -> int:
        """Parse speed string like '5.2MiB' to bytes per second"""
        if not speed_str:
            return 0

        # Remove 'iB' suffix if present
        speed_str = speed_str.upper().replace('IB', '').replace('B', '')

        multipliers = {
            'K': 1024,
            'M': 1024 ** 2,
            'G': 1024 ** 3,
            'T': 1024 ** 4,
        }

        try:
            # Extract number and unit
            match = re.match(r'([\d.]+)([KMGT])?', speed_str)
            if match:
                value = float(match.group(1))
                unit = match.group(2) or ''
                return int(value * multipliers.get(unit, 1))
        except (ValueError, AttributeError):
            pass

        return 0

    def _print_header(self, files: List[Path]) -> None:
        """Print download header"""
        print(f"\n{'='*60}")
        print(f"📥 Starting async download of {len(files)} torrent(s)")
        print(f"📁 Download directory: {self.download_dir.resolve()}")
        print(f"{'='*60}")
        print("Files:")
        for i, f in enumerate(files, 1):
            print(f"  {i:2d}. {f.name}")
        print(f"{'='*60}")
        print("Progress (Ctrl+C to cancel):\n")

    def _print_success(self) -> None:
        """Print success message and cleanup session"""
        elapsed = self.stats.elapsed_time
        print(f"\n{'='*60}")
        print("✅ All downloads completed successfully!")
        print(f"📁 Location: {self.download_dir.resolve()}")
        print(f"⏱️  Time: {self._format_duration(elapsed)}")
        print(f"{'='*60}")

        # Cleanup session file
        self._cleanup_session_file()

    def _cleanup_session_file(self) -> None:
        """Remove session file after successful completion"""
        try:
            if self.session_file.exists():
                self.session_file.unlink()
                logger.debug(f"Cleaned up session file: {self.session_file}")
        except Exception as e:
            logger.warning(f"Failed to cleanup session file: {e}")

    def _send_completion_notification(self, file_count: int) -> None:
        """Send desktop notification on completion"""
        if self.config.ui.desktop_notifications:
            self.system.send_notification(
                "Torrent Download Complete",
                f"{file_count} file(s) downloaded to {self.download_dir.name}"
            )

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """Format duration as HH:MM:SS"""
        hours, remainder = divmod(int(seconds), 3600)
        minutes, secs = divmod(remainder, 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"
