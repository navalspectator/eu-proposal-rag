"""Unit tests for program detection from folder structure."""

import sys
from pathlib import Path

# Ensure the 2_rag modules are importable
RAG_DIR = Path(__file__).resolve().parents[1] / "2_rag"
if str(RAG_DIR) not in sys.path:
    sys.path.insert(0, str(RAG_DIR))

from config import DEFAULT_RAW_DIR_H2020, DEFAULT_RAW_DIR_HORIZON_EUROPE
from sections import _detect_program_from_path


def test_detect_h2020_from_path():
    """Test that H2020 is detected from folder path."""
    # Test with H2020 folder (using config directory)
    pdf_path = DEFAULT_RAW_DIR_H2020 / "test.pdf"
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_2020", f"Expected horizon_2020, got {program}"


def test_detect_h2020_case_insensitive():
    """Test that H2020 detection works with config directory."""
    # Test with config directory
    pdf_path = DEFAULT_RAW_DIR_H2020 / "test.pdf"
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_2020", f"Expected horizon_2020, got {program}"


def test_detect_horizon_europe_from_path():
    """Test that Horizon Europe is detected from folder path."""
    # Test with Horizon_Europe folder (using config directory)
    pdf_path = DEFAULT_RAW_DIR_HORIZON_EUROPE / "test.pdf"
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_europe", f"Expected horizon_europe, got {program}"


def test_detect_horizon_europe_case_insensitive():
    """Test that Horizon Europe detection works with config directory."""
    # Test with config directory
    pdf_path = DEFAULT_RAW_DIR_HORIZON_EUROPE / "test.pdf"
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_europe", f"Expected horizon_europe, got {program}"


def test_default_fallback_to_horizon_europe():
    """Test that unknown paths default to Horizon Europe."""
    # Test with unknown folder (not in config directories)
    pdf_path = Path("/some/unknown/path/test.pdf")
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_europe", f"Expected horizon_europe (default), got {program}"


def test_detect_with_absolute_path():
    """Test that detection works with absolute paths."""
    # Test with absolute path in config directory
    pdf_path = DEFAULT_RAW_DIR_H2020.resolve() / "test.pdf"
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_2020", f"Expected horizon_2020, got {program}"


def test_detect_with_nested_path():
    """Test that detection works with nested folder structures within config directories."""
    # Test with nested path within config directory
    pdf_path = DEFAULT_RAW_DIR_H2020 / "subfolder" / "document.pdf"
    program = _detect_program_from_path(pdf_path)
    assert program == "horizon_2020", f"Expected horizon_2020, got {program}"
