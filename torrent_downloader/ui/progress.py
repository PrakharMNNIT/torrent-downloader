"""Rich TUI progress display"""

import re
import subprocess
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..core.downloader import DownloadStats


logger = logging.getLogger(__name__)

# Try to import Rich
try:
    from rich.console import Console
    from rich.progress import (
        Progress,
        SpinnerColumn,
        BarColumn,
        TextColumn,
        DownloadColumn,
        TransferSpeedColumn,
        TimeRemainingColumn,
    )
    from rich.live import Live
    from rich.table import Table
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    logger.warning("Rich library not available, install with: pip install rich")


class ProgressDisplay:
    """Rich TUI progress display for downloads"""

    def __init__(self, stats: "DownloadStats"):
        """
        Initialize progress display

        Args:
            stats: DownloadStats instance to track
        """
        self.stats = stats
        self.console = Console() if RICH_AVAILABLE else None

    def stream_output(self, process: subprocess.Popen) -> None:
        """
        Stream aria2c output with Rich progress tracking

        Args:
            process: subprocess.Popen instance
        """
        if not RICH_AVAILABLE:
            logger.warning("Rich not available, cannot display progress")
            return

        # Create progress display
        progress = Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(bar_width=40),
            TextColumn("[progress.percentage]{task.percentage:>3.1f}%"),
            DownloadColumn(),
            TransferSpeedColumn(),
            TimeRemainingColumn(),
            console=self.console,
        )

        # Add main task
        task_id = progress.add_task(
            "[cyan]Downloading torrents...",
            total=100
        )

        with Live(progress, console=self.console, refresh_per_second=4):
            while True:
                line = process.stdout.readline()

                if not line and process.poll() is not None:
                    break

                if line:
                    # Try to parse progress from aria2c output
                    # Format: [#1 SIZE:123MB/456MB(27%) CN:5 DL:1.2MB]
                    match = re.search(
                        r'\[#\d+.*?(\d+)%.*?DL:([\d.]+[KMG]?B)\]',
                        line
                    )
                    if match:
                        progress_pct = int(match.group(1))
                        speed = match.group(2)
                        progress.update(
                            task_id,
                            completed=progress_pct,
                            description=f"[cyan]Downloading at {speed}/s"
                        )

        # Mark complete
        progress.update(task_id, completed=100)

    def show_summary(self, files: list, download_dir: str) -> None:
        """
        Show download summary table

        Args:
            files: List of downloaded files
            download_dir: Download directory path
        """
        if not RICH_AVAILABLE:
            return

        table = Table(title="✅ Download Complete", show_header=True)
        table.add_column("File", style="cyan", no_wrap=False)
        table.add_column("Status", style="green", justify="center")

        for f in files:
            table.add_row(f.name, "✓ Downloaded")

        self.console.print(table)
        self.console.print(f"\n📁 [bold]Location:[/bold] {download_dir}")
