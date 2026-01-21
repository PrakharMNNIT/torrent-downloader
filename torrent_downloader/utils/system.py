"""System detection and platform-specific utilities"""

import platform
import shutil
import subprocess
from typing import Optional


class SystemDetector:
    """Detect system properties and provide platform-specific functionality"""

    @staticmethod
    def get_platform() -> str:
        """Get normalized platform name"""
        return platform.system().lower()

    @staticmethod
    def get_install_command(package: str = "aria2") -> str:
        """
        Get platform-specific installation command

        Args:
            package: Package name to install

        Returns:
            Installation command string
        """
        system = SystemDetector.get_platform()

        if system == "darwin":
            return f"brew install {package}"
        elif system == "linux":
            # Detect package manager
            if shutil.which("apt"):
                return f"sudo apt install {package}"
            elif shutil.which("dnf"):
                return f"sudo dnf install {package}"
            elif shutil.which("pacman"):
                return f"sudo pacman -S {package}"
            elif shutil.which("zypper"):
                return f"sudo zypper install {package}"
            else:
                return f"Install {package} using your package manager"
        elif system == "windows":
            return f"choco install {package}"
        else:
            return f"See https://aria2.github.io/ for installation"

    @staticmethod
    def send_notification(title: str, message: str) -> bool:
        """
        Send desktop notification (cross-platform)

        Args:
            title: Notification title
            message: Notification body

        Returns:
            True if notification sent successfully
        """
        system = SystemDetector.get_platform()

        try:
            if system == "darwin":
                # macOS: use osascript
                subprocess.run([
                    "osascript", "-e",
                    f'display notification "{message}" with title "{title}"'
                ], check=False, capture_output=True, timeout=2)
                return True
            elif system == "linux":
                # Linux: use notify-send if available
                if shutil.which("notify-send"):
                    subprocess.run([
                        "notify-send", title, message
                    ], check=False, capture_output=True, timeout=2)
                    return True
            elif system == "windows":
                # Windows: use msg command
                if shutil.which("msg"):
                    subprocess.run([
                        "msg", "*", f"{title}: {message}"
                    ], check=False, capture_output=True, timeout=2)
                    return True
        except Exception:
            pass

        return False

    @staticmethod
    def play_sound(sound_type: str = "complete") -> bool:
        """
        Play system sound for feedback

        Args:
            sound_type: Type of sound (complete, error, cancel)

        Returns:
            True if sound played successfully
        """
        system = SystemDetector.get_platform()

        try:
            if system == "darwin":
                sounds = {
                    "complete": "Glass",
                    "error": "Basso",
                    "cancel": "Funk"
                }
                sound = sounds.get(sound_type, "Glass")
                subprocess.run([
                    "afplay",
                    f"/System/Library/Sounds/{sound}.aiff"
                ], check=False, capture_output=True, timeout=5)
                return True
            elif system == "linux":
                if shutil.which("paplay"):
                    sound_path = "/usr/share/sounds/freedesktop/stereo/complete.oga"
                    subprocess.run([
                        "paplay", sound_path
                    ], check=False, capture_output=True, timeout=5)
                    return True
        except Exception:
            pass

        return False
