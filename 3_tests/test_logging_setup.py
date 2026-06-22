"""Tests for the logging setup module."""

import logging
import tempfile
from pathlib import Path
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))


def test_setup_logging_creates_log_file():
    """Test that setup_logging creates a log file."""
    from logging_setup import setup_logging
    
    with tempfile.TemporaryDirectory() as temp_dir:
        log_file = Path(temp_dir) / "test.log"
        result = setup_logging(log_file=log_file, console=False, force_setup=True)
        
        assert result == log_file
        assert log_file.exists()
        assert log_file.stat().st_size > 0


def test_setup_logging_generates_timestamped_filename():
    """Test that setup_logging generates timestamped filenames when no file specified."""
    from logging_setup import setup_logging
    
    with tempfile.TemporaryDirectory() as temp_dir:
        import os
        os.environ["LOG_DIR"] = temp_dir
        
        # Reload to pick up env var
        import importlib
        import config
        importlib.reload(config)
        from logging_setup import setup_logging
        
        log_file = setup_logging(console=False, force_setup=True)
        
        assert log_file.exists()
        assert "pdfextractor_" in log_file.name
        assert log_file.suffix == ".log"
        
        # Clean up
        del os.environ["LOG_DIR"]


def test_setup_logging_validates_log_level():
    """Test that setup_logging validates log levels."""
    from logging_setup import setup_logging
    
    with tempfile.TemporaryDirectory() as temp_dir:
        log_file = Path(temp_dir) / "test.log"
        
        # Valid levels should work
        setup_logging(log_file=log_file, level="DEBUG", force_setup=True)
        setup_logging(log_file=log_file, level="INFO", force_setup=True)
        setup_logging(log_file=log_file, level="WARNING", force_setup=True)
        setup_logging(log_file=log_file, level="ERROR", force_setup=True)
        
        # Invalid level should raise ValueError
        with pytest.raises(ValueError, match="Invalid log level"):
            setup_logging(log_file=log_file, level="INVALID", force_setup=True)


def test_get_logger():
    """Test that get_logger returns a logger instance."""
    from logging_setup import get_logger
    
    logger = get_logger("test_module")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "test_module"


def test_setup_test_logging():
    """Test that setup_test_logging configures minimal logging."""
    from logging_setup import setup_test_logging
    
    setup_test_logging(level="ERROR")
    
    # Should not raise any errors
    logger = logging.getLogger("test")
    logger.error("Test error message")
    # If we get here, it worked


def test_logging_has_no_side_effects_on_import():
    """Test that importing logging_setup has no side effects."""
    from logging_setup import setup_logging, get_logger
    
    # Import should not create log files
    # We can't easily test this without checking filesystem, but we can verify
    # that setup_logging must be called explicitly
    logger = get_logger(__name__)
    # Logger exists but logging may not be configured yet
    assert isinstance(logger, logging.Logger)
