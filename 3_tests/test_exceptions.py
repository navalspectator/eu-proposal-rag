"""Tests for the custom exception hierarchy."""

from pathlib import Path
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))


def test_pdf_extraction_error():
    """Test PDFExtractionError with context."""
    from exceptions import PDFExtractionError
    
    pdf_path = Path("test.pdf")
    error = PDFExtractionError("Test error", pdf_path=pdf_path, page_num=5)
    
    assert str(error) != ""
    assert error.pdf_path == pdf_path
    assert error.context == {"page_num": 5}
    assert "test.pdf" in str(error)


def test_pdf_read_error():
    """Test PDFReadError."""
    from exceptions import PDFReadError
    
    pdf_path = Path("missing.pdf")
    error = PDFReadError("File not found", pdf_path=pdf_path)
    
    assert isinstance(error, PDFReadError)
    assert error.pdf_path == pdf_path


def test_pdf_corrupted_error():
    """Test PDFCorruptedError."""
    from exceptions import PDFCorruptedError, PDFReadError
    
    pdf_path = Path("corrupted.pdf")
    error = PDFCorruptedError("PDF is corrupted", pdf_path=pdf_path, page_num=3)
    
    assert isinstance(error, PDFCorruptedError)
    assert isinstance(error, PDFReadError)  # Should inherit from PDFReadError
    assert error.context == {"page_num": 3}


def test_table_extraction_error():
    """Test TableExtractionError."""
    from exceptions import TableExtractionError, PDFExtractionError
    
    error = TableExtractionError("Table extraction failed", pdf_path=Path("test.pdf"))
    assert isinstance(error, TableExtractionError)
    assert isinstance(error, PDFExtractionError)


def test_work_package_detection_error():
    """Test WorkPackageDetectionError."""
    from exceptions import WorkPackageDetectionError, TableExtractionError
    
    error = WorkPackageDetectionError("WP detection failed")
    assert isinstance(error, WorkPackageDetectionError)
    assert isinstance(error, TableExtractionError)


def test_markdown_rendering_error():
    """Test MarkdownRenderingError."""
    from exceptions import MarkdownRenderingError, PDFExtractionError
    
    error = MarkdownRenderingError("Rendering failed", pdf_path=Path("test.pdf"))
    assert isinstance(error, MarkdownRenderingError)
    assert isinstance(error, PDFExtractionError)


def test_configuration_error():
    """Test ConfigurationError."""
    from exceptions import ConfigurationError, PDFExtractionError
    
    error = ConfigurationError("Invalid configuration")
    assert isinstance(error, ConfigurationError)
    assert isinstance(error, PDFExtractionError)


def test_validation_error():
    """Test ValidationError."""
    from exceptions import ValidationError, PDFExtractionError
    
    error = ValidationError("Validation failed", pdf_path=Path("test.pdf"))
    assert isinstance(error, ValidationError)
    assert isinstance(error, PDFExtractionError)
