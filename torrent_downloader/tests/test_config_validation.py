"""Test configuration validation with Pydantic"""

import pytest
from pathlib import Path
from pydantic import ValidationError
from torrent_downloader.config.settings import (
    Config,
    DownloadConfig,
    Aria2cConfig,
    UIConfig,
    SecurityConfig
)


class TestConfigValidation:
    """Test Pydantic validation for configuration"""

    def test_valid_download_config(self):
        """Test valid download configuration"""
        config = DownloadConfig(directory="~/Downloads", max_concurrent=5)
        assert config.directory == "~/Downloads"
        assert config.max_concurrent == 5

    def test_invalid_max_concurrent_below_minimum(self):
        """Test max_concurrent below minimum (1)"""
        with pytest.raises(ValidationError) as exc_info:
            DownloadConfig(max_concurrent=0)
        assert "greater than or equal to 1" in str(exc_info.value)

    def test_invalid_max_concurrent_above_maximum(self):
        """Test max_concurrent above maximum (16)"""
        with pytest.raises(ValidationError) as exc_info:
            DownloadConfig(max_concurrent=20)
        assert "less than or equal to 16" in str(exc_info.value)

    def test_valid_aria2c_config(self):
        """Test valid aria2c configuration"""
        config = Aria2cConfig(
            max_connections=16,
            disk_cache="64M",
            file_allocation="falloc"
        )
        assert config.disk_cache == "64M"
        assert config.file_allocation == "falloc"

    def test_invalid_disk_cache_format(self):
        """Test invalid disk_cache format"""
        with pytest.raises(ValidationError) as exc_info:
            Aria2cConfig(disk_cache="invalid")
        assert "String should match pattern" in str(exc_info.value)

    def test_invalid_file_allocation(self):
        """Test invalid file_allocation value"""
        with pytest.raises(ValidationError) as exc_info:
            Aria2cConfig(file_allocation="invalid")
        assert "String should match pattern" in str(exc_info.value)

    def test_valid_file_allocation_values(self):
        """Test all valid file_allocation values"""
        valid_values = ["none", "prealloc", "trunc", "falloc"]
        for value in valid_values:
            config = Aria2cConfig(file_allocation=value)
            assert config.file_allocation == value

    def test_empty_allowed_directories(self):
        """Test empty allowed_directories raises error"""
        with pytest.raises(ValidationError) as exc_info:
            SecurityConfig(allowed_directories=[])
        assert "cannot be empty" in str(exc_info.value)

    def test_full_config_defaults(self):
        """Test full config with default values"""
        config = Config()
        assert config.download.max_concurrent == 3
        assert config.aria2c.max_connections == 16
        assert config.ui.use_rich_progress is True
        assert config.security.strict_mode is True

    def test_config_load_invalid_yaml(self, tmp_path):
        """Test config gracefully handles invalid YAML"""
        config_file = tmp_path / "invalid.yaml"
        config_file.write_text("download:\n  max_concurrent: not_a_number\n")

        # Should fall back to defaults
        config = Config.load(config_file)
        assert config.download.max_concurrent == 3  # default
