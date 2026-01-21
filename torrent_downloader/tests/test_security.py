"""Test security validation"""

import pytest
from pathlib import Path
from torrent_downloader.utils.security import SecurityValidator


class TestSecurityValidator:
    """Test cases for SecurityValidator"""

    def test_sanitize_path_basic(self):
        """Test basic path sanitization"""
        validator = SecurityValidator()
        path = Path("/tmp/test.torrent")
        sanitized = validator.sanitize_path(path)

        # Should be shell-escaped
        assert sanitized.startswith("/")
        assert "test.torrent" in sanitized

    def test_sanitize_path_with_spaces(self):
        """Test sanitization of paths with spaces"""
        validator = SecurityValidator()
        path = Path("/tmp/test file.torrent")
        sanitized = validator.sanitize_path(path)

        # Spaces should be escaped or quoted
        assert "\\ " in sanitized or "'" in sanitized or '"' in sanitized

    def test_sanitize_path_with_special_chars(self):
        """Test sanitization of paths with special characters"""
        validator = SecurityValidator()
        # Semicolon could be used for command injection
        path = Path("/tmp/test;rm -rf.torrent")
        sanitized = validator.sanitize_path(path)

        # Should be quoted to prevent injection
        assert "'" in sanitized or '"' in sanitized

    def test_validate_directory_allowed(self):
        """Test validation of allowed directories"""
        validator = SecurityValidator()

        # Home directory should be allowed
        home = Path.home()
        validator.validate_directory(home)  # Should not raise

        # Current directory should be allowed
        cwd = Path.cwd()
        validator.validate_directory(cwd)  # Should not raise

    def test_validate_directory_nonexistent(self):
        """Test validation of nonexistent directory"""
        validator = SecurityValidator()
        nonexistent = Path("/nonexistent/path/that/does/not/exist")

        with pytest.raises(FileNotFoundError):
            validator.validate_directory(nonexistent)

    def test_sanitize_multiple_paths(self):
        """Test sanitizing multiple paths"""
        validator = SecurityValidator()
        paths = [
            Path("/tmp/test1.torrent"),
            Path("/tmp/test2.torrent"),
            Path("/tmp/test3.torrent"),
        ]

        sanitized = validator.sanitize_paths(paths)

        # Should have newline-separated paths
        lines = sanitized.split("\n")
        assert len(lines) == 3
        assert all("test" in line for line in lines)
