"""Tests for the new immutable data structures."""

import pytest

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))


def test_table_caption_creation():
    """Test creating a valid TableCaption."""
    from data_structures import create_table_caption
    
    caption = create_table_caption("3.1a", "List of work packages", "Table 3.1a")
    assert caption.label == "3.1a"
    assert caption.title == "List of work packages"
    assert caption.source_line == "Table 3.1a"


def test_table_caption_validation():
    """Test TableCaption validation."""
    from data_structures import TableCaption
    from exceptions import ValidationError
    
    # Valid caption
    caption = TableCaption("3.1b", "Work package description", "source")
    assert caption.label == "3.1b"
    
    # Invalid label format
    with pytest.raises(ValidationError, match="Invalid table label format"):
        TableCaption("invalid", "Title", "source")
    
    # Empty label
    with pytest.raises(ValidationError, match="non-empty string"):
        TableCaption("", "Title", "source")
    
    # Empty title
    with pytest.raises(ValidationError, match="non-empty string"):
        TableCaption("3.1a", "", "source")


def test_section_creation():
    """Test creating a valid Section."""
    from data_structures import create_section
    
    section = create_section("1.1", "Objectives and ambition", 2)
    assert section.number == "1.1"
    assert section.title == "Objectives and ambition"
    assert section.level == 2


def test_section_validation():
    """Test Section validation."""
    from data_structures import Section
    from exceptions import ValidationError
    
    # Valid section
    section = Section("1", "Excellence", 1)
    assert section.number == "1"
    
    # Invalid level
    with pytest.raises(ValidationError, match="between 1 and 6"):
        Section("1", "Title", 0)
    
    with pytest.raises(ValidationError, match="between 1 and 6"):
        Section("1", "Title", 7)
    
    # Empty number
    with pytest.raises(ValidationError, match="non-empty string"):
        Section("", "Title", 1)
    
    # Invalid number format
    with pytest.raises(ValidationError, match="Invalid section number format"):
        Section("invalid", "Title", 1)


def test_section_immutability():
    """Test that Section is immutable."""
    from data_structures import create_section
    
    section = create_section("1", "Excellence", 1)
    
    # Adding a line should return a new section
    new_section = section.add_line("Test line")
    
    assert len(section.lines) == 0
    assert len(new_section.lines) == 1
    assert section is not new_section


def test_section_add_line():
    """Test adding lines to a section."""
    from data_structures import create_section
    from exceptions import ValidationError
    
    section = create_section("1", "Excellence", 1)
    section = section.add_line("Line 1")
    section = section.add_line("Line 2")
    
    assert len(section.lines) == 2
    assert section.lines[0] == "Line 1"
    assert section.lines[1] == "Line 2"
    
    # Invalid line should raise error
    with pytest.raises(ValidationError):
        section.add_line(None)  # type: ignore


def test_section_add_table():
    """Test adding tables to a section."""
    from data_structures import create_section, create_table_caption
    
    section = create_section("3.1", "Work plan and resources", 2)
    table = create_table_caption("3.1a", "List of work packages", "source")
    
    new_section = section.add_table(table)
    
    assert len(section.tables) == 0
    assert len(new_section.tables) == 1
    assert new_section.tables[0].label == "3.1a"


def test_processing_result():
    """Test ProcessingResult creation and validation."""
    from data_structures import ProcessingResult, create_processing_result
    from exceptions import ValidationError
    
    # Valid result
    result = create_processing_result(
        markdown="# Test",
        section_span=(10, 100),
        table_contents={"3.1a": None}  # type: ignore
    )
    
    assert result.markdown == "# Test"
    assert result.section_span == (10, 100)
    
    # Invalid span (start > end)
    with pytest.raises(ValidationError, match="cannot be greater"):
        ProcessingResult(
            markdown=None,
            section_span=(100, 10),
            table_contents=tuple()
        )


def test_section_builder():
    """Test SectionBuilder pattern."""
    from migration_utils import SectionBuilder
    
    section = (SectionBuilder("1.1", "Objectives", 2)
               .add_line("Line 1")
               .add_line("Line 2")
               .add_table("3.1a", "List of work packages", "source")
               .build())
    
    assert section.number == "1.1"
    assert len(section.lines) == 2
    assert len(section.tables) == 1


def test_migration_utilities():
    """Test migration between old and new section formats."""
    from sections import Section as OldSection
    from migration_utils import migrate_old_section_to_new, migrate_new_section_to_old
    
    # Create old section
    old_section = OldSection("1", "Excellence", 1)
    old_section.add_line("Test line")
    
    # Migrate to new
    new_section = migrate_old_section_to_new(old_section)
    assert new_section.number == "1"
    assert len(new_section.lines) == 1
    
    # Migrate back to old
    migrated_old = migrate_new_section_to_old(new_section)
    assert migrated_old.number == "1"
    assert len(migrated_old.lines) == 1
