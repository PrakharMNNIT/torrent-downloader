"""Test Python 3.8 compatibility for security module"""

import pytest
from pathlib import Path
from torrent_downloader.utils.security import SecurityValidator


class TestPython38Compatibility:
    """Verify backward compatibility with Python 3.8"""

    def test_is_relative_to_within_allowed(self):
        """Test _is_relative_to returns True for allowed paths"""
        validator = SecurityValidator()

        # Test home directory
        home = Path.home()
        subdir = home / "Downloads"

        assert validator._is_relative_to(subdir, home) is True

    def test_is_relative_to_outside_allowed(self):
        """Test _is_relative_to returns False for paths outside"""
        validator = SecurityValidator()

        home = Path.home()
        root = Path("/")

        # Root is not relative to home
        assert validator._is_relative_to(root, home) is False

    def test_is_relative_to_same_path(self):
        """Test _is_relative_to with identical paths"""
        validator = SecurityValidator()

        path = Path.home()

        assert validator._is_relative_to(path, path) is True

    def test_validate_directory_allowed_path(self, tmp_path):
        """Test validate_directory accepts paths within ALLOWED_ROOTS"""
        validator = SecurityValidator()

        # tmp_path is typically under /tmp or similar
        # Should pass validation as /tmp is in ALLOWED_ROOTS
        test_dir = Path.cwd() / "test_download"
        test_dir.mkdir(exist_ok=True)

        try:
            validator.validate_directory(test_dir)
        finally:
            test_dir.rmdir()

    def test_validate_directory_rejects_outside_path(self):
        """Test validate_directory rejects paths outside ALLOWED_ROOTS"""
        validator = SecurityValidator()

        # Override ALLOWED_ROOTS for testing
        original_roots = validator.ALLOWED_ROOTS
        validator.ALLOWED_ROOTS = [Path.home() / "Downloads"]

        try:
            with pytest.raises(PermissionError, match="Access denied"):
                validator.validate_directory(Path("/etc"))
        finally:
            validator.ALLOWED_ROOTS = original_roots
