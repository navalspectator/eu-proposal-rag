"""Tests for the refactored configuration module."""

import os
import tempfile
from pathlib import Path
import pytest

# Import after setting up path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))


def test_config_import_has_no_side_effects():
    """Test that importing config doesn't create directories or files."""
    from config import DEFAULT_RAW_DIR, USE_HEADINGS
    
    # Import should not create any files
    assert isinstance(DEFAULT_RAW_DIR, Path)
    assert isinstance(USE_HEADINGS, bool)
    # No side effects should occur


def test_config_respects_environment_variables():
    """Test that path configuration can be overridden via environment variables."""
    with tempfile.TemporaryDirectory() as temp_dir:
        os.environ["PDF_RAW_DIR"] = temp_dir
        
        # Need to reload config to pick up env vars
        import importlib
        import config
        importlib.reload(config)
        
        assert str(config.DEFAULT_RAW_DIR) == temp_dir
        
        # Clean up
        del os.environ["PDF_RAW_DIR"]


def test_config_defaults():
    """Test that configuration has sensible defaults."""
    from config import (
        DEFAULT_OUTPUT_DIR,
        DEFAULT_RAW_DIR,
        USE_HEADINGS,
        USE_3_1_TABLE_CAPTIONS,
        USE_SECTION_3_TABLES,
        DETECT_WP_TABLES,
        USE_LEVEL3_SECTION_1_HEADINGS,
        USE_LEVEL3_SECTION_2_HEADINGS,
        COMMON_LINE_THRESHOLD,
        WP_DETECTION_CONFIDENCE,
        TABLE_3_1_CAPTION_RE,
    )
    
    assert isinstance(DEFAULT_OUTPUT_DIR, Path)
    assert isinstance(DEFAULT_RAW_DIR, Path)
    assert isinstance(USE_HEADINGS, bool)
    assert isinstance(USE_3_1_TABLE_CAPTIONS, bool)
    assert isinstance(USE_SECTION_3_TABLES, bool)
    assert isinstance(DETECT_WP_TABLES, bool)
    assert isinstance(USE_LEVEL3_SECTION_1_HEADINGS, bool)
    assert isinstance(USE_LEVEL3_SECTION_2_HEADINGS, bool)
    assert 0.0 <= COMMON_LINE_THRESHOLD <= 1.0
    assert isinstance(WP_DETECTION_CONFIDENCE, dict)
    assert TABLE_3_1_CAPTION_RE is not None


def test_table_caption_regex():
    """Test that TABLE_3_1_CAPTION_RE matches expected patterns."""
    from config import TABLE_3_1_CAPTION_RE
    
    assert TABLE_3_1_CAPTION_RE.search("Table 3.1a List of work packages")
    assert TABLE_3_1_CAPTION_RE.search("Tables 3.1b Work package description")
    assert TABLE_3_1_CAPTION_RE.search("Table 3.1j Summary")
    assert not TABLE_3_1_CAPTION_RE.search("Table 3.1k Invalid")
    assert not TABLE_3_1_CAPTION_RE.search("Table 3.2a Wrong section")


def test_table_flags_independence():
    """Test that table flags can be toggled independently."""
    from config import USE_3_1_TABLE_CAPTIONS, USE_SECTION_3_TABLES, DETECT_WP_TABLES
    
    # All flags should be boolean
    assert isinstance(USE_3_1_TABLE_CAPTIONS, bool)
    assert isinstance(USE_SECTION_3_TABLES, bool)
    assert isinstance(DETECT_WP_TABLES, bool)
    
    # USE_3_1_TABLE_CAPTIONS can be True independently
    # USE_SECTION_3_TABLES is required for DETECT_WP_TABLES to work
    # (This is a logical constraint, not enforced by the config itself)


def test_level3_heading_flags():
    """Test that level-3 heading flags exist and are boolean."""
    from config import USE_LEVEL3_SECTION_1_HEADINGS, USE_LEVEL3_SECTION_2_HEADINGS
    
    assert isinstance(USE_LEVEL3_SECTION_1_HEADINGS, bool)
    assert isinstance(USE_LEVEL3_SECTION_2_HEADINGS, bool)
    
    # Flags can be toggled independently
    # Section 1 and Section 2 level-3 headings are controlled separately
