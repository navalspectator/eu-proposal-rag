"""Tests for the consolidated utilities module."""

import pytest

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))


def test_regex_patterns_heading():
    """Test HEADING regex pattern."""
    from utils import RegexPatterns
    
    # Should match level 1 headings
    match = RegexPatterns.HEADING.match("2 Impact")
    assert match is not None
    assert match.group(1) == "2"
    
    # Should match level 2 headings
    match = RegexPatterns.HEADING.match("1.1 Objectives and ambition")
    assert match is not None
    assert match.group(1) == "1.1"
    assert match.group(2) == "Objectives and ambition"
    
    # Should NOT match level 3 headings (these are handled separately)
    match = RegexPatterns.HEADING.match("1.1.1 Ambition of the Project")
    assert match is None, "Level 3 headings should not match HEADING regex"
    
    match = RegexPatterns.HEADING.match("2.1.2 Alignment with Call Objectives")
    assert match is None, "Level 3 headings should not match HEADING regex"
    
    # Should not match table rows
    match = RegexPatterns.HEADING.match("4 4 LUT Integration")
    assert match is None


def test_regex_patterns_table_caption():
    """Test TABLE_3_1_CAPTION regex pattern."""
    from utils import RegexPatterns
    
    match = RegexPatterns.TABLE_3_1_CAPTION.search("Table 3.1a List of work packages")
    assert match is not None
    assert match.group(1).lower() == "a"
    
    match = RegexPatterns.TABLE_3_1_CAPTION.search("Tables 3.1b Work package description")
    assert match is not None
    assert match.group(1).lower() == "b"


def test_normalize_text():
    """Test text normalization function."""
    from utils import normalize_text
    
    # Test quote normalization
    result = normalize_text("Project's pathways")
    assert "project's" in result.lower()
    
    # Test punctuation removal
    result = normalize_text("Measures to maximise impact - Dissemination, exploitation, and communication")
    assert "-" not in result
    assert "," not in result
    
    # Test whitespace collapse
    result = normalize_text("Multiple    spaces   here")
    assert "  " not in result


def test_clean_text_line():
    """Test clean_text_line function."""
    from utils import clean_text_line
    
    # Normal line should be cleaned
    result = clean_text_line("  This   is   a   line  ")
    assert result == "This is a line"
    
    # Line with inline page counter should be empty
    result = clean_text_line("page page \\* arabic mergeformat")
    assert result == ""


def test_section_tuple():
    """Test section_tuple function."""
    from utils import section_tuple
    
    assert section_tuple("3.1") == (3, 1)
    assert section_tuple("3.1.2") == (3, 1, 2)
    assert section_tuple("1") == (1,)
    assert section_tuple("2.3") == (2, 3)


def test_is_noise_line():
    """Test is_noise_line function."""
    from utils import is_noise_line
    
    # Normal text should not be noise
    assert not is_noise_line("This is a normal line of text with reasonable content.")
    
    # Gibberish should be noise
    assert is_noise_line("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789{}[]-|\\/")
    
    # Long dense line should be noise
    long_dense = "A" * 150
    assert is_noise_line(long_dense)
    
    # Short normal line should not be noise
    assert not is_noise_line("Short normal text")


def test_validate_config_value():
    """Test validate_config_value function."""
    from utils import validate_config_value
    
    # Valid values should pass
    assert validate_config_value(5, int, "test_int") == 5
    assert validate_config_value("test", str, "test_str") == "test"
    assert validate_config_value(0.5, float, "test_float") == 0.5
    
    # Invalid values should raise ValueError
    with pytest.raises(ValueError):
        validate_config_value("5", int, "test_int")
    
    with pytest.raises(ValueError):
        validate_config_value(5, str, "test_str")
