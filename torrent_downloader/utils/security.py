"""Security validation and sanitization utilities"""

import shlex
from pathlib import Path
from typing import List


class SecurityValidator:
    """Path validation and sanitization for security"""

    # Allowed base directories for torrent operations
    ALLOWED_ROOTS = [
        Path.home(),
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
    def _is_relative_to(path: Path, parent: Path) -> bool:
        """
        Python 3.8-compatible check if path is relative to parent

        Path.is_relative_to() was added in Python 3.9, this provides
        backward compatibility for Python 3.8.

        Args:
            path: Path to check
            parent: Potential parent path

        Returns:
            True if path is relative to parent, False otherwise
        """
        try:
            path.relative_to(parent)
            return True
        except ValueError:
            return False

    @classmethod
    def validate_directory(cls, path: Path) -> None:
        """
        Validate directory is within allowed paths

        Prevents path traversal attacks by ensuring directory
        access is restricted to safe locations.

        Args:
            path: Directory path to validate

        Raises:
            PermissionError: If path is outside allowed directories
            FileNotFoundError: If path doesn't exist
        """
        resolved = path.resolve()

        # Check if path is within any allowed root (Python 3.8 compatible)
        if not any(
            cls._is_relative_to(resolved, root)
            for root in cls.ALLOWED_ROOTS
        ):
            raise PermissionError(
                f"Access denied: {resolved} is outside allowed directories\n"
                f"Allowed: {', '.join(str(r) for r in cls.ALLOWED_ROOTS)}"
            )

        if not resolved.exists():
            raise FileNotFoundError(f"Directory not found: {resolved}")

    @staticmethod
    def sanitize_paths(paths: List[Path]) -> str:
        """
        Sanitize multiple paths for aria2c input

        Args:
            paths: List of Path objects

        Returns:
            Newline-separated string of sanitized paths
        """
        validator = SecurityValidator()
        return "\n".join(validator.sanitize_path(p) for p in paths)
