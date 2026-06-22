"""Custom exception hierarchy for the PDF extraction pipeline.

This module defines domain-specific exceptions that provide better error handling
and debugging capabilities than generic exceptions.
"""

from pathlib import Path
from typing import Optional, Any


class PDFExtractionError(Exception):
    """Base exception for all PDF extraction related errors."""
    
    def __init__(self, message: str, pdf_path: Optional[Path] = None, **context: Any) -> None:
        """
        Initialize PDF extraction error.
        
        Args:
            message: Human-readable error description.
            pdf_path: Path to the PDF file that caused the error (if applicable).
            **context: Additional context information for debugging.
        """
        super().__init__(message)
        self.pdf_path = pdf_path
        self.context = context
    
    def __str__(self) -> str:
        """Return formatted error message with context."""
        base_msg = super().__str__()
        if self.pdf_path:
            base_msg = f"{base_msg} (PDF: {self.pdf_path})"
        if self.context:
            context_str = ", ".join(f"{k}={v}" for k, v in self.context.items())
            base_msg = f"{base_msg} [Context: {context_str}]"
        return base_msg


class PDFReadError(PDFExtractionError):
    """Raised when PDF file cannot be read or parsed."""
    pass


class PDFCorruptedError(PDFReadError):
    """Raised when PDF file is corrupted or malformed."""
    pass


class SectionParsingError(PDFExtractionError):
    """Raised when section detection or parsing fails."""
    pass


class TableExtractionError(PDFExtractionError):
    """Raised when table extraction fails."""
    pass


class WorkPackageDetectionError(TableExtractionError):
    """Raised when work package detection fails in section 3.1."""
    pass


class MarkdownRenderingError(PDFExtractionError):
    """Raised when Markdown rendering fails."""
    pass


class ConfigurationError(PDFExtractionError):
    """Raised when configuration is invalid or missing."""
    pass


class ValidationError(PDFExtractionError):
    """Raised when data validation fails."""
    pass


# Utility functions for error handling
def handle_pdf_error(func):
    """
    Decorator to wrap PDF processing functions with proper error handling.
    
    Converts common exceptions into domain-specific exceptions with context.
    """
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except FileNotFoundError as e:
            pdf_path = args[0] if args and isinstance(args[0], Path) else None
            raise PDFReadError(f"PDF file not found: {e}", pdf_path=pdf_path) from e
        except PermissionError as e:
            pdf_path = args[0] if args and isinstance(args[0], Path) else None
            raise PDFReadError(f"Permission denied accessing PDF: {e}", pdf_path=pdf_path) from e
        except Exception as e:
            # Only catch truly unexpected errors here
            pdf_path = args[0] if args and isinstance(args[0], Path) else None
            raise PDFExtractionError(f"Unexpected error in {func.__name__}: {e}", pdf_path=pdf_path) from e
    
    return wrapper

