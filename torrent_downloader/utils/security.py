"""Security validation and sanitization utilities"""

import shlex
from pathlib import Path
from typing import List


class SecurityValidator:
    """Path validation and sanitization for security"""

    # Allowed base directories for torrent operations
    ALLOWED_ROOTS = [
        Path.home(),  # Full home directory access
        Path.cwd(),
        Path("/tmp"),
    ]

    @staticmethod
    def sanitize_path(path: Path) -> str:
        """
        Sanitize file path to prevent command injection

        Uses shlex.quote() to escape shell metacharacters that could
        be exploited for command injection attacks.

        Args:
            path: Path object to sanitize

        Returns:
            Shell-escaped string safe for subprocess commands
        """
        return shlex.quote(str(path.resolve()))

    @staticmethod
    def _is_relative_to(path: Path, base: Path) -> bool:
        """
        Backport of Path.is_relative_to() for Python 3.8 compatibility

        Args:
            path: Path to check
            base: Base path to check against

        Returns:
            True if path is relative to base
        """
        try:
            path.resolve().relative_to(base.resolve())
            return True
        except ValueError:
            return False

    @classmethod
    def validate_directory(cls, directory: str) -> Path:
        """
        Validate that directory is within allowed roots

        Args:
            directory: Directory path to validate

        Returns:
            Validated Path object

        Raises:
            ValueError: If directory is outside allowed roots or doesn't exist
        """
        dir_path = Path(directory).resolve()

        # Check if directory exists
        if not dir_path.exists():
            raise ValueError(f"Directory does not exist: {directory}")

        if not dir_path.is_dir():
            raise ValueError(f"Path is not a directory: {directory}")

        # Check if directory is within allowed roots
        for allowed_root in cls.ALLOWED_ROOTS:
            if cls._is_relative_to(dir_path, allowed_root):
                return dir_path

        allowed_str = ", ".join(str(r) for r in cls.ALLOWED_ROOTS)
        raise ValueError(
            f"Access denied: {directory} is outside allowed directories\n"
            f"Allowed: {allowed_str}"
        )

    @classmethod
    def validate_file(cls, file_path: str) -> Path:
        """
        Validate that file is within allowed roots

        Args:
            file_path: File path to validate

        Returns:
            Validated Path object

        Raises:
            ValueError: If file is outside allowed roots or doesn't exist
        """
        path = Path(file_path).resolve()

        if not path.exists():
            raise ValueError(f"File does not exist: {file_path}")

        if not path.is_file():
            raise ValueError(f"Path is not a file: {file_path}")

        for allowed_root in cls.ALLOWED_ROOTS:
            if cls._is_relative_to(path, allowed_root):
                return path

        allowed_str = ", ".join(str(r) for r in cls.ALLOWED_ROOTS)
        raise ValueError(
            f"Access denied: {file_path} is outside allowed directories\n"
            f"Allowed: {allowed_str}"
        )
