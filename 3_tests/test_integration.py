"""Integration tests for the full PDF extraction pipeline."""

import tempfile
from pathlib import Path
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))


def test_pipeline_imports():
    """Test that all pipeline components can be imported together."""
    from config import DEFAULT_RAW_DIR, USE_HEADINGS
    from logging_setup import setup_logging, get_logger
    from exceptions import PDFExtractionError
    from utils import RegexPatterns
    from sections import parse_sections
    from reader import extract_raw_lines, compute_common_lines, flatten_lines
    from tables import extract_tables
    from pipeline import run_pipeline
    
    # If we get here, all imports work
    assert DEFAULT_RAW_DIR is not None
    assert USE_HEADINGS is not None


def test_config_and_logging_integration():
    """Test that config and logging work together."""
    from config import LOG_DIR, LOG_LEVEL
    from logging_setup import setup_logging, get_logger
    
    with tempfile.TemporaryDirectory() as temp_dir:
        import os
        os.environ["LOG_DIR"] = temp_dir
        
        # Reload config
        import importlib
        import config
        importlib.reload(config)
        from logging_setup import setup_logging
        
        log_file = setup_logging(console=False, force_setup=True)
        logger = get_logger("test")
        logger.info("Test message")
        
        # Verify log file was created
        assert log_file.exists()
        
        # Clean up
        del os.environ["LOG_DIR"]


def test_error_handling_integration():
    """Test that error handling works across modules."""
    from exceptions import PDFReadError, handle_pdf_error
    from pathlib import Path
    
    @handle_pdf_error
    def test_function(pdf_path: Path):
        raise FileNotFoundError("File not found")
    
    # Should convert FileNotFoundError to PDFReadError
    with pytest.raises(PDFReadError):
        test_function(Path("nonexistent.pdf"))


def test_utils_and_sections_integration():
    """Test that utils and sections work together."""
    from utils import RegexPatterns, normalize_text
    from sections import parse_sections, normalize_title
    
    # Test that both use the same normalization
    text1 = "Project's pathways"
    text2 = "Project's pathways"
    
    normalized1 = normalize_text(text1)
    normalized2 = normalize_title(text2)
    
    assert normalized1 == normalized2
    
    # Test that sections use the regex from utils
    lines = ["1.1 Objectives and ambition"]
    sections = parse_sections(lines)
    assert len(sections) > 0
    assert sections[-1].number == "1.1"


def test_data_structures_and_sections_integration():
    """Test integration between new and old data structures."""
    from sections import Section as OldSection, parse_sections
    from migration_utils import migrate_old_section_to_new, SectionBuilder
    
    # Parse sections using old format
    lines = ["1.1 Objectives and ambition", "Some content"]
    old_sections = parse_sections(lines)
    
    # Migrate to new format
    if old_sections:
        new_section = migrate_old_section_to_new(old_sections[0])
        assert new_section.number == old_sections[0].number
        assert len(new_section.lines) == len(old_sections[0].lines)
    
    # Test builder
    section = (SectionBuilder("1", "Excellence", 1)
               .add_lines(["Line 1", "Line 2"])
               .build())
    assert len(section.lines) == 2


def test_pipeline_components_work_together():
    """Test that pipeline components can work together without errors."""
    from config import USE_HEADINGS, USE_3_1_TABLE_CAPTIONS, USE_SECTION_3_TABLES, DETECT_WP_TABLES
    from sections import parse_sections, HEADING_REGEX
    from utils import RegexPatterns
    from render import render_markdown
    
    # Test that regex patterns are consistent
    assert HEADING_REGEX == RegexPatterns.HEADING
    
    # Test that sections can be parsed and rendered
    lines = [
        "1 Excellence",
        "Some content here",
        "1.1 Objectives and ambition",
        "More content"
    ]
    
    sections = parse_sections(lines)
    assert len(sections) > 0
    
    # Test rendering (if headings enabled)
    if USE_HEADINGS:
        md = render_markdown(sections, include_section_content=False)
        assert "Excellence" in md
        assert "1.1" in md


def test_pipeline_end_to_end_matches_golden(tmp_path):
    """Run the full pipeline on a synthetic PDF and compare against a golden markdown file."""
    from markdown_cleaner import clean_markdown
    from pipeline import run_pipeline
    from pdf_fixtures import build_pipeline_fixture_pdf

    pdf_path = tmp_path / "pipeline_fixture.pdf"
    build_pipeline_fixture_pdf(pdf_path)

    md, section_span, table_contents = run_pipeline(pdf_path)
    assert section_span == (6, 20)
    assert {"3.1a", "3.1b", "3.1c"}.issubset(table_contents.keys())

    cleaned = clean_markdown(md or "")
    golden_path = Path(__file__).parent / "fixtures" / "pipeline_fixture.md"
    expected = golden_path.read_text().strip()

    assert cleaned.strip() == expected
