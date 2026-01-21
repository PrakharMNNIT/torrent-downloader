"""ANSI color codes for console output"""


class Colors:
    """ANSI color codes for terminal output"""

    # Reset
    RESET = "\033[0m"

    # Styles
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"

    # Foreground colors
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # Bright foreground colors
    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"

    # Background colors
    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"

    @classmethod
    def colorize(cls, text: str, *colors: str) -> str:
        """
        Wrap text in color codes

        Args:
            text: Text to colorize
            *colors: Color codes to apply

        Returns:
            Colorized text with reset at end

        Example:
            >>> Colors.colorize("Error", Colors.RED, Colors.BOLD)
            '\\033[31m\\033[1mError\\033[0m'
        """
        color_string = "".join(colors)
        return f"{color_string}{text}{cls.RESET}"

    @classmethod
    def red(cls, text: str, bold: bool = False) -> str:
        """Red text"""
        colors = (cls.BRIGHT_RED, cls.BOLD) if bold else (cls.BRIGHT_RED,)
        return cls.colorize(text, *colors)

    @classmethod
    def green(cls, text: str, bold: bool = False) -> str:
        """Green text"""
        colors = (cls.BRIGHT_GREEN, cls.BOLD) if bold else (cls.BRIGHT_GREEN,)
        return cls.colorize(text, *colors)

    @classmethod
    def yellow(cls, text: str, bold: bool = False) -> str:
        """Yellow text"""
        colors = (cls.BRIGHT_YELLOW, cls.BOLD) if bold else (cls.BRIGHT_YELLOW,)
        return cls.colorize(text, *colors)

    @classmethod
    def blue(cls, text: str, bold: bool = False) -> str:
        """Blue text"""
        colors = (cls.BRIGHT_BLUE, cls.BOLD) if bold else (cls.BRIGHT_BLUE,)
        return cls.colorize(text, *colors)

    @classmethod
    def cyan(cls, text: str, bold: bool = False) -> str:
        """Cyan text"""
        colors = (cls.BRIGHT_CYAN, cls.BOLD) if bold else (cls.BRIGHT_CYAN,)
        return cls.colorize(text, *colors)

    @classmethod
    def magenta(cls, text: str, bold: bool = False) -> str:
        """Magenta text"""
        colors = (cls.BRIGHT_MAGENTA, cls.BOLD) if bold else (cls.BRIGHT_MAGENTA,)
        return cls.colorize(text, *colors)
