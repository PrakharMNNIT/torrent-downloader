"""Test suite for torrent_downloader package"""

import pytest
from torrent_downloader.core.parser import SelectionParser


class TestSelectionParser:
    """Test cases for SelectionParser"""

    def test_parse_single_selection(self):
        """Test parsing single index"""
        assert SelectionParser.parse("1", 10) == {1}
        assert SelectionParser.parse("5", 10) == {5}
        assert SelectionParser.parse("10", 10) == {10}

    def test_parse_range_selection(self):
        """Test parsing ranges"""
        assert SelectionParser.parse("1-3", 10) == {1, 2, 3}
        assert SelectionParser.parse("5-7", 10) == {5, 6, 7}
        assert SelectionParser.parse("1-10", 10) == set(range(1, 11))

    def test_parse_mixed_selection(self):
        """Test parsing mixed selections"""
        assert SelectionParser.parse("1,3,5", 10) == {1, 3, 5}
        assert SelectionParser.parse("1,3-5,7", 10) == {1, 3, 4, 5, 7}
        assert SelectionParser.parse("1-3,5-7,9", 10) == {1, 2, 3, 5, 6, 7, 9}

    def test_parse_with_whitespace(self):
        """Test handling of whitespace"""
        assert SelectionParser.parse("1, 3, 5", 10) == {1, 3, 5}
        assert SelectionParser.parse(" 1-3 , 5-7 ", 10) == {1, 2, 3, 5, 6, 7}
        assert SelectionParser.parse("  1  ", 10) == {1}

    def test_parse_empty_selection(self):
        """Test handling of empty input"""
        assert SelectionParser.parse("", 10) == set()
        assert SelectionParser.parse("   ", 10) == set()
        assert SelectionParser.parse(",,,", 10) == set()

    def test_parse_invalid_index(self):
        """Test error handling for invalid indices"""
        with pytest.raises(ValueError, match="exceeds maximum"):
            SelectionParser.parse("11", 10)

        with pytest.raises(ValueError, match="must be >= 1"):
            SelectionParser.parse("0", 10)

        with pytest.raises(ValueError, match="must be >= 1"):
            SelectionParser.parse("-1", 10)

    def test_parse_invalid_range(self):
        """Test error handling for invalid ranges"""
        with pytest.raises(ValueError, match="Invalid range"):
            SelectionParser.parse("5-3", 10)

        with pytest.raises(ValueError, match="exceeds maximum"):
            SelectionParser.parse("5-11", 10)

        with pytest.raises(ValueError, match="must be >= 1"):
            SelectionParser.parse("0-5", 10)

    def test_parse_invalid_format(self):
        """Test error handling for invalid formats"""
        with pytest.raises(ValueError, match="Invalid number"):
            SelectionParser.parse("abc", 10)

        with pytest.raises(ValueError, match="Invalid number"):
            SelectionParser.parse("1a", 10)

        with pytest.raises(ValueError, match="Invalid range format"):
            SelectionParser.parse("1-2-3", 10)

    def test_parse_edge_cases(self):
        """Test edge cases"""
        # Maximum index
        assert SelectionParser.parse("100", 100) == {100}

        # Single item list
        assert SelectionParser.parse("1", 1) == {1}

        # Full range
        assert SelectionParser.parse("1-5", 5) == {1, 2, 3, 4, 5}

        # Duplicate selections (sets deduplicate)
        assert SelectionParser.parse("1,1,1", 10) == {1}
        assert SelectionParser.parse("1-3,2-4", 10) == {1, 2, 3, 4}
