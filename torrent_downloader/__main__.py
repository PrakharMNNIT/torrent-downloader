#!/usr/bin/env python3
"""
Torrent Downloader CLI - Main entry point (Async Version)
Production-grade torrent download manager with Rich TUI and async I/O
"""

import sys
import asyncio
import logging
from pathlib import Path

from torrent_downloader.core.async_downloader import AsyncAria2cDownloader
from torrent_downloader.core.scanner import TorrentScanner
from torrent_downloader.core.parser import SelectionParser
from torrent_downloader.config.settings import Config
from torrent_downloader.ui.console import Colors
from torrent_downloader.utils.security import SecurityValidator
from torrent_downloader.utils.system import SystemDetector


# Setup logging
def setup_logging(verbose: bool = False) -> None:
    """Configure logging"""
    log_dir = Path.home() / ".torrent_downloader" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    level = logging.DEBUG if verbose else logging.INFO

    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_dir / "downloader.log"),
            logging.StreamHandler() if verbose else logging.NullHandler(),
        ]
    )


async def async_main():
    """Async main entry point"""
    # Setup logging
    setup_logging(verbose="--verbose" in sys.argv or "-v" in sys.argv)
    logger = logging.getLogger(__name__)

    try:
        # Load configuration
        config = Config.load()
        logger.info("Configuration loaded")

        # Initialize components
        validator = SecurityValidator()
        scanner = TorrentScanner(validator)
        parser = SelectionParser()
        system = SystemDetector()

        # Check aria2c availability
        downloader = AsyncAria2cDownloader(config=config)

        # Find torrents
        print(Colors.cyan("🔍 Scanning for .torrent files...", bold=True))
        torrents = scanner.find_torrents(".")

        if not torrents:
            print(Colors.yellow("📭 No .torrent files found in current directory"))
            return 0

        # Display found torrents
        print(Colors.green(f"\n✅ Found {len(torrents)} torrent(s):", bold=True))
        for i, torrent in enumerate(torrents, 1):
            relative = torrent.relative_to(Path.cwd())
            print(f"  {Colors.cyan(f'{i:2d}.')} {relative}")

        # Get user selection
        try:
            selection = input(
                f"\n{Colors.blue('🎯 Enter numbers to download')} "
                f"(e.g., 1,3-5) or {Colors.yellow('ENTER for all')}: "
            ).strip()

            if not selection:
                selected = torrents
                print(Colors.magenta("→ Downloading all files"))
            else:
                indices = parser.parse(selection, len(torrents))
                selected = [torrents[i-1] for i in sorted(indices)]

            if not selected:
                print(Colors.yellow("👋 No files selected"))
                return 0

            # Confirm download
            print(Colors.green(f"\n📥 Selected {len(selected)} file(s)", bold=True))
            for f in selected:
                print(f"  • {f.name}")

            confirm = input(
                f"\n{Colors.green('🚀 Start download?', bold=True)} "
                f"({Colors.green('y')}/{Colors.red('N')}): "
            ).lower()

            if confirm != 'y':
                print(Colors.yellow("👋 Download cancelled"))
                return 0

            # Start async download
            logger.info(f"Starting async download of {len(selected)} files")
            use_rich = config.ui.use_rich_progress

            success = await downloader.download(selected, use_rich=use_rich)

            return 0 if success else 1

        except ValueError as e:
            print(Colors.red(f"❌ Invalid input: {e}", bold=True))
            logger.error(f"Invalid input: {e}")
            return 1

    except KeyboardInterrupt:
        print(Colors.yellow("\n👋 Cancelled by user"))
        logger.info("Cancelled by user")
        return 130
    except PermissionError as e:
        print(Colors.red(f"❌ Permission denied: {e}", bold=True))
        logger.error(f"Permission denied: {e}")
        return 1
    except FileNotFoundError as e:
        print(Colors.red(f"❌ Not found: {e}", bold=True))
        logger.error(f"Not found: {e}")
        return 1
    except RuntimeError as e:
        print(Colors.red(str(e), bold=True))
        logger.error(str(e))
        return 1
    except Exception as e:
        print(Colors.red(f"❌ Unexpected error: {e}", bold=True))
        logger.exception("Unexpected error")
        return 1


def main():
    """Main entry point (sync wrapper for async)"""
    return asyncio.run(async_main())


if __name__ == "__main__":
    sys.exit(main())
