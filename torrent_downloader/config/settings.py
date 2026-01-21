"""Configuration management with YAML support and Pydantic validation"""

import logging
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False


logger = logging.getLogger(__name__)


class DownloadConfig(BaseModel):
    """Download behavior configuration with validation"""
    directory: str = Field(
        default="downloads",
        description="Directory to save downloads"
    )
    max_concurrent: int = Field(
        default=3,
        ge=1,
        le=16,
        description="Maximum concurrent downloads (1-16)"
    )

    @field_validator('max_concurrent')
    @classmethod
    def validate_max_concurrent(cls, v: int) -> int:
        if v > 10:
            logger.warning(
                f"max_concurrent={v} may cause high resource usage. "
                "Recommended: <=5 for typical systems"
            )
        return v


class Aria2cConfig(BaseModel):
    """Aria2c-specific configuration with validation"""
    max_connections: int = Field(
        default=16,
        ge=1,
        le=64,
        description="Max connections per server (1-64)"
    )
    split: int = Field(
        default=16,
        ge=1,
        le=64,
        description="Number of connections for a single download"
    )
    min_split_size: str = Field(
        default="1M",
        pattern=r'^\d+[KMG]$',
        description="Minimum size to split (e.g., 1M, 20M, 1G)"
    )
    disk_cache: str = Field(
        default="64M",
        pattern=r'^\d+[KMG]$',
        description="Disk cache size (e.g., 16M, 64M, 128M)"
    )
    file_allocation: str = Field(
        default="falloc",
        pattern=r'^(none|prealloc|trunc|falloc)$',
        description="File allocation method: none, prealloc, trunc, falloc"
    )
    max_download_speed: Optional[str] = Field(
        default=None,
        pattern=r'^\d+[KM]?$',
        description="Max download speed (e.g., 5M, 1000K, 0 for unlimited)"
    )
    max_upload_speed: str = Field(
        default="0",
        pattern=r'^\d+[KM]?$',
        description="Max upload speed (0 = no seeding)"
    )

    @field_validator('max_connections', 'split')
    @classmethod
    def validate_connection_limits(cls, v: int, info) -> int:
        if v > 32:
            logger.warning(
                f"{info.field_name}={v} may be excessive. "
                "Most servers limit connections. Recommended: <=16"
            )
        return v

    @field_validator('disk_cache')
    @classmethod
    def validate_disk_cache(cls, v: str) -> str:
        # Extract numeric value
        import re
        match = re.match(r'^(\d+)([KMG])$', v)
        if match:
            value, unit = int(match.group(1)), match.group(2)
            multipliers = {'K': 1024, 'M': 1024**2, 'G': 1024**3}
            bytes_value = value * multipliers[unit]

            # Warn for excessive cache
            if bytes_value > 512 * 1024**2:  # > 512MB
                logger.warning(
                    f"disk_cache={v} is very large. "
                    "Recommended: 16M-128M for typical usage"
                )
        return v


class UIConfig(BaseModel):
    """User interface configuration"""
    use_rich_progress: bool = Field(
        default=True,
        description="Use Rich library for TUI progress display"
    )
    desktop_notifications: bool = Field(
        default=True,
        description="Enable desktop notifications on completion"
    )
    sound_effects: bool = Field(
        default=False,
        description="Play sound effects (experimental)"
    )
    colorized_output: bool = Field(
        default=True,
        description="Use ANSI colors in terminal output"
    )


class SecurityConfig(BaseModel):
    """Security settings with validation"""
    allowed_directories: List[str] = Field(
        default_factory=lambda: ["~/Downloads", "/tmp/torrents"],
        description="Directories where downloads are permitted"
    )
    strict_mode: bool = Field(
        default=True,
        description="Reject symlinks and enforce strict path validation"
    )

    @field_validator('allowed_directories')
    @classmethod
    def validate_allowed_directories(cls, v: List[str]) -> List[str]:
        if not v:
            raise ValueError("allowed_directories cannot be empty")

        # Warn about overly permissive paths
        dangerous_paths = ["/", "/tmp", "/usr", "/etc", "/var"]
        for path in v:
            expanded = Path(path).expanduser()
            if str(expanded) in dangerous_paths:
                logger.warning(
                    f"Security risk: '{path}' is overly permissive. "
                    "Consider using more specific subdirectories."
                )

        return v


class Config(BaseModel):
    """Main configuration container with full validation"""
    download: DownloadConfig = Field(default_factory=DownloadConfig)
    aria2c: Aria2cConfig = Field(default_factory=Aria2cConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        """
        Load configuration from YAML file with validation

        Args:
            path: Path to config file (defaults to ~/.torrent_downloader.yaml)

        Returns:
            Validated Config instance

        Raises:
            ValueError: If configuration is invalid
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

            # Pydantic will validate all fields
            try:
                return cls(
                    download=DownloadConfig(**data.get("download", {})),
                    aria2c=Aria2cConfig(**data.get("aria2c", {})),
                    ui=UIConfig(**data.get("ui", {})),
                    security=SecurityConfig(**data.get("security", {}))
                )
            except Exception as validation_error:
                logger.error(
                    f"Configuration validation failed: {validation_error}\n"
                    f"File: {path}\n"
                    "Using default configuration."
                )
                print(f"⚠️  Config validation error: {validation_error}")
                print("   Using default settings. Check your YAML file.")
                return cls()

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
            # Convert Pydantic models to dict
            config_dict = {
                "download": self.download.model_dump(),
                "aria2c": self.aria2c.model_dump(),
                "ui": self.ui.model_dump(),
                "security": self.security.model_dump(),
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
