"""Selection parsing with comprehensive validation"""

from typing import Set


class SelectionParser:
    """Parse and validate user selection input"""

    @staticmethod
    def parse(selections: str, max_index: int) -> Set[int]:
        """
        Parse selection string with comprehensive validation

        Supports formats:
        - Single: "1", "5", "10"
        - Range: "1-5", "10-15"
        - Mixed: "1,3,5-7,10"

        Args:
            selections: User input string
            max_index: Maximum valid index

        Returns:
            Set of selected indices

        Raises:
            ValueError: If input is invalid

        Examples:
            >>> SelectionParser.parse("1,3,5", 10)
            {1, 3, 5}
            >>> SelectionParser.parse("1-5", 10)
            {1, 2, 3, 4, 5}
            >>> SelectionParser.parse("1,3-5,7", 10)
            {1, 3, 4, 5, 7}
        """
        if not selections or not selections.strip():
            return set()

        selected = set()

        for part in selections.split(","):
            part = part.strip()
            if not part:
                continue

            try:
                if "-" in part:
                    # Handle range
                    parts = part.split("-", 1)
                    if len(parts) != 2:
                        raise ValueError(f"Invalid range format: {part}")

                    start_str, end_str = parts
                    start = int(start_str.strip())
                    end = int(end_str.strip())

                    # Validate range
                    if start > end:
                        raise ValueError(
                            f"Invalid range: start ({start}) > end ({end})"
                        )
                    if start < 1:
                        raise ValueError(
                            f"Index must be >= 1, got {start}"
                        )
                    if end > max_index:
                        raise ValueError(
                            f"Index {end} exceeds maximum ({max_index})"
                        )

                    selected.update(range(start, end + 1))
                else:
                    # Handle single number
                    index = int(part)
                    if index < 1:
                        raise ValueError(
                            f"Index must be >= 1, got {index}"
                        )
                    if index > max_index:
                        raise ValueError(
                            f"Index {index} exceeds maximum ({max_index})"
                        )
                    selected.add(index)

            except ValueError as e:
                # Re-raise with better context
                if "invalid literal for int()" in str(e):
                    raise ValueError(
                        f"Invalid number in selection: '{part}'"
                    )
                raise

        return selected
