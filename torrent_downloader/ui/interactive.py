"""Interactive file browser with arrow key navigation"""

import logging
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

# Try to import simple-term-menu
try:
    from simple_term_menu import TerminalMenu
    INTERACTIVE_AVAILABLE = True
except ImportError:
    INTERACTIVE_AVAILABLE = False
    logger.warning(
        "simple-term-menu not available. "
        "Install with: pip install simple-term-menu"
    )


class InteractiveFileBrowser:
    """Interactive file browser with keyboard navigation"""

    @staticmethod
    def is_available() -> bool:
        """Check if interactive browser is available"""
        return INTERACTIVE_AVAILABLE

    @staticmethod
    def select_files(
        torrent_files: List[Path],
        root_path: Path = None
    ) -> Optional[List[Path]]:
        """
        Interactive file selection with arrow keys

        Controls:
        - ↑/↓: Navigate
        - SPACE: Toggle selection
        - ENTER: Confirm
        - q: Quit without selection
        - a: Select all

        Args:
            torrent_files: List of torrent file paths
            root_path: Root path for relative display (optional)

        Returns:
            List of selected files, or None if cancelled
        """
        if not INTERACTIVE_AVAILABLE:
            logger.error("Interactive browser not available")
            return None

        if not torrent_files:
            return []

        # Prepare display options
        if root_path is None:
            root_path = Path.cwd()

        file_options = []
        for f in torrent_files:
            try:
                relative = f.relative_to(root_path)
            except ValueError:
                relative = f
            file_options.append(str(relative))

        # Create menu
        terminal_menu = TerminalMenu(
            file_options,
            multi_select=True,
            show_multi_select_hint=True,
            multi_select_select_on_accept=False,
            multi_select_empty_ok=True,
            multi_select_keys=["space"],
            title=(
                "🎯 Select torrents to download\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "  ↑/↓: Navigate  │  SPACE: Toggle  │  ENTER: Confirm\n"
                "  a: Select All  │  q: Cancel\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            ),
            show_search_hint=True,
            search_key="/",
            cycle_cursor=True,
            clear_screen=True,
        )

        # Show menu and get selection
        try:
            selected_indices = terminal_menu.show()
        except KeyboardInterrupt:
            logger.info("Interactive selection cancelled by user")
            return None

        # Handle selection
        if selected_indices is None:
            # User pressed 'q' or ESC
            return None

        if isinstance(selected_indices, int):
            # Single selection (shouldn't happen with multi_select, but handle it)
            selected_indices = (selected_indices,)

        if not selected_indices:
            # Empty selection
            return []

        # Return selected files
        return [torrent_files[i] for i in selected_indices]
