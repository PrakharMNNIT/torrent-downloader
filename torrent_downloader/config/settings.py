"""Configuration management with YAML support"""

import logging
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Optional

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False


logger = logging.getLogger(__name__)


@dataclass
class DownloadConfig:
    """Download behavior configuration"""
    directory: str = "downloads"
    max_concurrent: int = 3


@dataclass
class Aria2cConfig:
    """Aria2c-specific configuration"""
    max_connections: int = 16
    split: int = 16
    min_split_size: str = "1M"
    disk_cache: str = "64M"
    file_allocation: str = "falloc"
    max_download_speed: Optional[str] = None
    max_upload_speed: str = "0"


@dataclass
class UIConfig:
    """User interface configuration"""
    use_rich_progress: bool = True
    desktop_notifications: bool = True
    sound_effects: bool = False
    colorized_output: bool = True


@dataclass
class SecurityConfig:
    """Security settings"""
    allowed_directories: List[str] = field(
        default_factory=lambda: ["~/Downloads", "/tmp/torrents"]
    )


@dataclass
class Config:
    """Main configuration container"""
    download: DownloadConfig = field(default_factory=DownloadConfig)
    aria2c: Aria2cConfig = field(default_factory=Aria2cConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        """
        Load configuration from YAML file

        Args:
            path: Path to config file (defaults to ~/.torrent_downloader.yaml)

        Returns:
            Config instance with loaded or default settings
        """
        if path is None:
            path = Path.home() / ".torrent_downloader.yaml"

        if not YAML_AVAILABLE:
            logger.warning(
                "PyYAML not installed, using default config. "
                "Install with: pip install pyyaml"
            )
            return cls()

        if not path.exists():
            logger.info(f"Config file not found at {path}, using defaults")
            return cls()

        try:
            with open(path) as f:
                data = yaml.safe_load(f)

            if not data:
                return cls()

            return cls(
                download=DownloadConfig(**data.get("download", {})),
                aria2c=Aria2cConfig(**data.get("aria2c", {})),
                ui=UIConfig(**data.get("ui", {})),
                security=SecurityConfig(**data.get("security", {}))
            )
        except Exception as e:
            logger.error(f"Error loading config from {path}: {e}")
            return cls()

    def save(self, path: Optional[Path] = None) -> bool:
        """
        Save configuration to YAML file

        Args:
            path: Path to save config (defaults to ~/.torrent_downloader.yaml)

        Returns:
            True if saved successfully
        """
        if not YAML_AVAILABLE:
            logger.error("PyYAML not installed, cannot save config")
            return False

        if path is None:
            path = Path.home() / ".torrent_downloader.yaml"

        try:
            config_dict = {
                "download": asdict(self.download),
                "aria2c": asdict(self.aria2c),
                "ui": asdict(self.ui),
                "security": asdict(self.security),
            }

            with open(path, 'w') as f:
                yaml.safe_dump(config_dict, f, default_flow_style=False)

            logger.info(f"Configuration saved to {path}")
            return True
        except Exception as e:
            logger.error(f"Error saving config to {path}: {e}")
            return False

    @classmethod
    def create_default(cls, path: Optional[Path] = None) -> "Config":
        """
        Create and save default configuration file

        Args:
            path: Path to save config

        Returns:
            Config instance with defaults
        """
        config = cls()
        config.save(path)
        return config
