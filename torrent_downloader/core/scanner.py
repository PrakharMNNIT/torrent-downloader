"""Torrent file scanning and validation"""

import logging
from pathlib import Path
from typing import List

from ..utils.security import SecurityValidator


logger = logging.getLogger(__name__)


class TorrentScanner:
    """Find and validate torrent files with security checks"""

    def __init__(self, validator: SecurityValidator = None):
        """
        Initialize scanner

        Args:
            validator: Security validator instance (creates new if None)
        """
        self.validator = validator or SecurityValidator()

    def find_torrents(self, root_path: str) -> List[Path]:
        """
        Find all .torrent files recursively with security validation

        Args:
            root_path: Root directory to search

        Returns:
            List of validated torrent file paths

        Raises:
            PermissionError: If root_path is outside allowed directories
            FileNotFoundError: If root_path doesn't exist
        """
        root = Path(root_path).resolve()

        # Security validation
        self.validator.validate_directory(root)

        # Find all torrent files
        torrents = list(root.rglob("*.torrent"))
        logger.info(f"Found {len(torrents)} torrent files in {root}")

        # Validate each file is readable
        valid_torrents = []
        for torrent in torrents:
            if not torrent.exists():
                logger.warning(f"Torrent file disappeared: {torrent}")
                continue

            if not torrent.is_file():
                logger.warning(f"Not a file: {torrent}")
                continue

            try:
                # Test read permission
                with open(torrent, 'rb') as f:
                    f.read(1)
                valid_torrents.append(torrent)
            except PermissionError:
                logger.warning(f"No read permission: {torrent.name}")
            except Exception as e:
                logger.error(f"Error accessing {torrent.name}: {e}")

        logger.info(f"Validated {len(valid_torrents)} readable torrent files")
        return valid_torrents
