"""Aria2c integration with Rich TUI and progress tracking"""

import logging
import select
import subprocess
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)

from ..utils.security import SecurityValidator
from ..utils.system import SystemDetector
from ..ui.progress import ProgressDisplay
from ..config.settings import Config


logger = logging.getLogger(__name__)


@dataclass
class DownloadStats:
    """Track download statistics"""
    total_files: int = 0
    completed_files: int = 0
    failed_files: int = 0
    start_time: float = field(default_factory=time.time)
    total_bytes: int = 0
    downloaded_bytes: int = 0
    current_speed: float = 0.0

    @property
    def elapsed_time(self) -> float:
        """Calculate elapsed time in seconds"""
        return time.time() - self.start_time

    @property
    def progress_percent(self) -> float:
        """Calculate overall progress percentage"""
        if self.total_bytes > 0:
            return (self.downloaded_bytes / self.total_bytes) * 100
        return 0.0

    @property
    def eta_seconds(self) -> Optional[float]:
        """Calculate estimated time remaining"""
        if self.current_speed > 0 and self.total_bytes > 0:
            remaining = self.total_bytes - self.downloaded_bytes
            return remaining / self.current_speed
        return None


class Aria2cDownloader:
    """Production-grade aria2c integration with progress tracking"""

    def __init__(
        self,
        download_dir: str = "downloads",
        config: Optional[Config] = None
    ):
        """
        Initialize downloader

        Args:
            download_dir: Directory to save downloads
            config: Configuration object (creates default if None)
        """
        self.download_dir = Path(download_dir)
        self.config = config or Config()
        self.stats = DownloadStats()
        self.validator = SecurityValidator()
        self.system = SystemDetector()

        # Session file for resume capability
        self.session_file = self.download_dir / ".aria2c_session.txt"

        self._validate_aria2c()

    def _validate_aria2c(self) -> None:
        """
        Check aria2c availability

        Raises:
            RuntimeError: If aria2c is not installed
        """
        if not shutil.which("aria2c"):
            install_cmd = self.system.get_install_command("aria2")
            raise RuntimeError(
                f"❌ aria2c not found\n"
                f"   Install with: {install_cmd}"
            )

    def download(self, torrent_files: List[Path], use_rich: bool = True) -> bool:
        """
        Download torrents with progress tracking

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
            # Run download with retry logic
            success = self._run_download_with_retry(cmd, input_data, use_rich)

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
        """
        Build optimized aria2c command with resume support

        Returns:
            List of command arguments
        """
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
            # Resume capability via session files
            f"--save-session={self.session_file}",
            "--save-session-interval=30",  # Save every 30 seconds
        ]

        # Load previous session if exists (resume downloads)
        if self.session_file.exists():
            logger.info(f"Found session file, will resume incomplete downloads")
            print("🔄 Resuming from previous session...")
            cmd.append(f"--input-file={self.session_file}")

        logger.debug(f"Built aria2c command: {' '.join(cmd)}")
        return cmd

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((subprocess.SubprocessError, BrokenPipeError)),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True
    )
    def _run_download_with_retry(
        self,
        cmd: List[str],
        input_data: str,
        use_rich: bool
    ) -> bool:
        """
        Execute aria2c download process with retry logic

        Retries up to 3 times with exponential backoff (2s, 4s, 8s)
        for transient failures like network issues.

        Args:
            cmd: Command to execute
            input_data: Input for aria2c stdin
            use_rich: Use Rich TUI

        Returns:
            True if download successful

        Raises:
            subprocess.SubprocessError: After all retries exhausted
        """
        return self._run_download(cmd, input_data, use_rich)

    def _run_download(
        self,
        cmd: List[str],
        input_data: str,
        use_rich: bool
    ) -> bool:
        """
        Execute aria2c download process (internal)

        Args:
            cmd: Command to execute
            input_data: Input for aria2c stdin
            use_rich: Use Rich TUI

        Returns:
            True if download successful

        Raises:
            subprocess.SubprocessError: On unrecoverable errors
            BrokenPipeError: On process communication failures
        """
        process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )

        # CRITICAL FIX: Send input to aria2c via stdin
        try:
            process.stdin.write(input_data + "\n")
            process.stdin.flush()
            process.stdin.close()
            logger.debug("Successfully sent input to aria2c")
        except BrokenPipeError as e:
            logger.error("aria2c rejected input (broken pipe)")
            print("❌ aria2c process terminated unexpectedly (retrying...)")
            process.kill()
            raise  # Let retry logic handle it
        except Exception as e:
            logger.error(f"Error writing to aria2c stdin: {e}")
            print(f"❌ Error communicating with aria2c: {e}")
            process.kill()
            raise subprocess.SubprocessError(f"Failed to communicate with aria2c: {e}")

        # Stream output
        if use_rich:
            try:
                from ..ui.progress import ProgressDisplay
                progress = ProgressDisplay(self.stats)
                progress.stream_output(process)
            except ImportError:
                logger.warning("Rich not available, falling back to simple output")
                self._stream_output_simple(process)
        else:
            self._stream_output_simple(process)

        # Wait for completion
        try:
            process.wait()
        except subprocess.TimeoutExpired:
            logger.error("aria2c process timeout")
            process.kill()
            raise subprocess.SubprocessError("Download timeout")

        # Check result
        if process.returncode == 0:
            self._print_success()
            return True
        else:
            error_msg = f"aria2c exited with code {process.returncode}"
            print(f"\n❌ {error_msg}")
            logger.error(error_msg)
            # Raise exception to trigger retry for non-zero exit codes
            raise subprocess.SubprocessError(error_msg)

    def _stream_output_simple(self, process: subprocess.Popen) -> None:
        """
        Stream aria2c output in real-time (simple mode)

        Args:
            process: subprocess.Popen instance
        """
        while True:
            if process.poll() is not None:
                break

            # Non-blocking read with timeout
            try:
                ready, _, _ = select.select([process.stdout], [], [], 0.5)
                if ready:
                    line = process.stdout.readline()
                    if line:
                        print(line.strip())
            except Exception as e:
                logger.error(f"Error reading aria2c output: {e}")
                break

    def _print_header(self, files: List[Path]) -> None:
        """Print download header"""
        print(f"\n{'='*60}")
        print(f"📥 Starting download of {len(files)} torrent(s)")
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

        # Cleanup session file on successful completion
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

            if self.config.ui.sound_effects:
                self.system.play_sound("complete")

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """Format duration as HH:MM:SS"""
        hours, remainder = divmod(int(seconds), 3600)
        minutes, secs = divmod(remainder, 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"
