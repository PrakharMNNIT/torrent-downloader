"""Async download execution with asyncio"""

import asyncio
import logging
import signal
import sys
from pathlib import Path
from typing import List, Optional

from tenacity import (
    retry,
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
        download_dir: str = "downloads",
        config: Optional[Config] = None
    ):
        """Initialize async downloader"""
        self.download_dir = Path(download_dir)
        self.config = config or Config()
        self.stats = DownloadStats()
        self.validator = SecurityValidator()
        self.system = SystemDetector()
        self.session_file = self.download_dir / ".aria2c_session.txt"
        self._current_process: Optional[asyncio.subprocess.Process] = None
        self._shutdown_requested = False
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
        use_rich: bool = True
    ) -> bool:
        """
        Download torrents asynchronously with progress tracking

        Args:
            torrent_files: List of torrent file paths
            use_rich: Use Rich TUI for progress display

        Returns:
            True if all downloads successful
        """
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

        # Build command
        cmd = self._build_command()

        # Prepare input (with security sanitization)
        input_data = self.validator.sanitize_paths(torrent_files)

        # Display header
        self._print_header(torrent_files)

        try:
            # Run download with async retry logic
            success = await self._run_download_with_retry(
                cmd, input_data, use_rich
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

    def _build_command(self) -> List[str]:
        """Build aria2c command"""
        cmd = [
            "aria2c",
            "--input-file=-",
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

        return cmd

    async def _run_download_with_retry(
        self,
        cmd: List[str],
        input_data: str,
        use_rich: bool
    ) -> bool:
        """Execute download with async retry logic"""
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type((asyncio.SubprocessError,)),
            before_sleep=before_sleep_log(logger, logging.WARNING),
            reraise=True
        ):
            with attempt:
                return await self._run_download(cmd, input_data, use_rich)

    async def _run_download(
        self,
        cmd: List[str],
        input_data: str,
        use_rich: bool
    ) -> bool:
        """Execute aria2c download process asynchronously"""
        # Create subprocess
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT
        )

        # Track process for signal handlers
        self._current_process = process

        # Write input asynchronously
        try:
            process.stdin.write(input_data.encode() + b"\n")
            await process.stdin.drain()
            process.stdin.close()
            await process.stdin.wait_closed()
            logger.debug("Successfully sent input to aria2c")
        except BrokenPipeError:
            logger.error("aria2c rejected input (broken pipe)")
            print("❌ aria2c process terminated unexpectedly (retrying...)")
            process.kill()
            await process.wait()
            raise
        except Exception as e:
            logger.error(f"Error writing to aria2c stdin: {e}")
            process.kill()
            await process.wait()
            raise asyncio.SubprocessError(
                f"Failed to communicate with aria2c: {e}"
            )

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
            self._print_success()
            return True
        else:
            error_msg = f"aria2c exited with code {returncode}"
            print(f"\n❌ {error_msg}")
            logger.error(error_msg)
            raise asyncio.SubprocessError(error_msg)

    async def _stream_output_async(
        self,
        process: asyncio.subprocess.Process
    ) -> None:
        """Stream aria2c output asynchronously"""
        while True:
            line = await process.stdout.readline()
            if not line:
                break
            print(line.decode().strip())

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
