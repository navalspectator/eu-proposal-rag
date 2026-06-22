"""Logging configuration module - only applies logging when explicitly called.

This module provides functions to set up logging for the PDF extractor.
Unlike the old config.py, importing this module has no side effects.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from config import LOG_LEVEL, LOG_DIR


def setup_logging(
    log_file: Optional[Path] = None,
    level: str = LOG_LEVEL,
    console: bool = False,
    force_setup: bool = True
) -> Path:
    """
    Configure logging for the PDF extractor.
    
    Args:
        log_file: Custom log file path. If None, generates timestamped filename.
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        console: Whether to also log to console/stdout.
        force_setup: Whether to override existing logging configuration.
        
    Returns:
        Path to the log file being used.
        
    Raises:
        ValueError: If invalid log level is provided.
    """
    # Validate log level
    valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if level.upper() not in valid_levels:
        raise ValueError(f"Invalid log level '{level}'. Must be one of: {valid_levels}")
    
    # Create log directory
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    
    # Generate log file name if not provided
    if log_file is None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = LOG_DIR / f"pdfextractor_{timestamp}.log"
    
    # Ensure log file directory exists
    log_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Configure logging handlers
    handlers = [logging.FileHandler(str(log_file), encoding='utf-8')]
    if console:
        handlers.append(logging.StreamHandler())
    
    # Configure logging
    logging.basicConfig(
        handlers=handlers,
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        force=force_setup  # Override any existing configuration if requested
    )
    
    # Log the setup completion
    logger = logging.getLogger(__name__)
    logger.info(f"PDF Extractor logging configured. Log file: {log_file}")
    logger.info(f"Log level: {level.upper()}, Console output: {console}")
    
    return log_file


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for the given name.
    
    Args:
        name: Logger name (typically __name__ from calling module).
        
    Returns:
        Logger instance.
    """
    return logging.getLogger(name)


def setup_test_logging(level: str = "ERROR") -> None:
    """
    Set up minimal logging for tests (console only, high level).
    
    Args:
        level: Logging level for tests (default: ERROR to reduce noise).
    """
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(levelname)s: %(message)s",
        force=True
    )

