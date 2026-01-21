"""
Torrent Downloader CLI - Production-grade torrent download manager
"""

__version__ = "2.0.0"
__author__ = "Principal Engineer"
__license__ = "MIT"

from .core.downloader import Aria2cDownloader
from .core.scanner import TorrentScanner
from .core.parser import SelectionParser
from .utils.security import SecurityValidator

__all__ = [
    "Aria2cDownloader",
    "TorrentScanner",
    "SelectionParser",
    "SecurityValidator",
]
