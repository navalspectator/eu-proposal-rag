#!/usr/bin/env python3
"""Simple test script to verify config flags without pytest."""

import sys
from pathlib import Path

# Add 2_rag to path
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))

def test_config_flags():
    """Test that all config flags exist and are boolean."""
    from config import (
        USE_HEADINGS,
        USE_3_1_TABLE_CAPTIONS,
        USE_SECTION_3_TABLES,
        DETECT_WP_TABLES,
        USE_LEVEL3_SECTION_1_HEADINGS,
        USE_LEVEL3_SECTION_2_HEADINGS,
    )
    
    # Test table flags
    assert isinstance(USE_HEADINGS, bool), "USE_HEADINGS must be bool"
    assert isinstance(USE_3_1_TABLE_CAPTIONS, bool), "USE_3_1_TABLE_CAPTIONS must be bool"
    assert isinstance(USE_SECTION_3_TABLES, bool), "USE_SECTION_3_TABLES must be bool"
    assert isinstance(DETECT_WP_TABLES, bool), "DETECT_WP_TABLES must be bool"
    
    # Test level-3 heading flags
    assert isinstance(USE_LEVEL3_SECTION_1_HEADINGS, bool), "USE_LEVEL3_SECTION_1_HEADINGS must be bool"
    assert isinstance(USE_LEVEL3_SECTION_2_HEADINGS, bool), "USE_LEVEL3_SECTION_2_HEADINGS must be bool"
    
    print("✓ All config flags are properly defined and are boolean")
    print(f"  USE_3_1_TABLE_CAPTIONS: {USE_3_1_TABLE_CAPTIONS}")
    print(f"  USE_SECTION_3_TABLES: {USE_SECTION_3_TABLES}")
    print(f"  DETECT_WP_TABLES: {DETECT_WP_TABLES}")
    print(f"  USE_LEVEL3_SECTION_1_HEADINGS: {USE_LEVEL3_SECTION_1_HEADINGS}")
    print(f"  USE_LEVEL3_SECTION_2_HEADINGS: {USE_LEVEL3_SECTION_2_HEADINGS}")
    return True

def test_table_caption_regex():
    """Test that TABLE_3_1_CAPTION_RE works."""
    from config import TABLE_3_1_CAPTION_RE
    
    assert TABLE_3_1_CAPTION_RE.search("Table 3.1a List of work packages"), "Should match 3.1a"
    assert TABLE_3_1_CAPTION_RE.search("Tables 3.1b Work package description"), "Should match 3.1b"
    assert TABLE_3_1_CAPTION_RE.search("Table 3.1j Summary"), "Should match 3.1j"
    assert not TABLE_3_1_CAPTION_RE.search("Table 3.1k Invalid"), "Should not match 3.1k"
    assert not TABLE_3_1_CAPTION_RE.search("Table 3.2a Wrong section"), "Should not match 3.2a"
    
    print("✓ Table caption regex works correctly")
    return True

if __name__ == "__main__":
    print("Running config flag tests...\n")
    try:
        test_config_flags()
        print()
        test_table_caption_regex()
        print("\n✅ All tests passed!")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

