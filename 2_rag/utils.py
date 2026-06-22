"""Common utilities and shared functionality for the PDF extraction pipeline."""

import re
from typing import Any, List


# Consolidated regex patterns used across modules
class RegexPatterns:
    """Container for commonly used regex patterns."""
    
    # Heading detection patterns
    # Only match level 1 (e.g., "1") and level 2 (e.g., "1.1") headings
    # Exclude level 3 (e.g., "1.1.1") which are handled separately
    HEADING = re.compile(r"^(\d+(?:\.\d+)?)(?:\.)?\s+([A-Za-z].+)$")
    NUMERIC_SECTION_HEADING = re.compile(r"^\s*(\d+\.\d+\.\d+)\s*[,.]?\s+(.*\S)$")
    
    # Tag and semantic patterns
    TAG = re.compile(r"(#@[^@]+@#)")
    # Table caption regex - explicitly allow colon, space, or other punctuation after the letter
    TABLE_3_1_CAPTION = re.compile(r"Tables?\s*3[.\s-]?1\s*([a-j])[:\s\-–]?\b", re.IGNORECASE)
    
    # Footnote and cleanup patterns
    FOOTNOTE = re.compile(r"^\d{1,3}[\)\.]?\s")
    URL = re.compile(r"^https?://", re.IGNORECASE)
    PAGE_COUNTER = re.compile(r"(page\b.*(arabic|mergeformat|numpages))", re.IGNORECASE)
    INLINE_PAGE_COUNTER = re.compile(r"page\s+page\s+\\\*\s*arabic.*mergeformat", re.IGNORECASE)
    
    # Work package patterns
    WORK_PACKAGE_NUMBER = re.compile(r"\bwork\s+package\s+number\s+(\d+)", re.IGNORECASE)
    WORK_PACKAGE_TITLE = re.compile(r"\bwork\s+package\s+title\b", re.IGNORECASE)
    WP_HEADER = re.compile(r"\bwp\s*\d+\b", re.IGNORECASE)
    WP_ROW = re.compile(r"^wp\s*\d+$", re.IGNORECASE)
    
    # Content detection patterns
    OBJECTIVES = re.compile(r"\bobjectives?\b", re.IGNORECASE)
    DESCRIPTION = re.compile(r"\bdescription\b", re.IGNORECASE)
    TASK = re.compile(r"\btask\s+\d+\.\d+\b", re.IGNORECASE)
    TITLE_HINT = re.compile(r"\btitle\b", re.IGNORECASE)
    
    # Markdown cleanup patterns
    PAGE_FOOTER = re.compile(r"^\s*Part\s+B\s*-\s*Page\b.*$", re.IGNORECASE | re.MULTILINE)
    CALL_TOPIC_HEADER = re.compile(r"^\s*(call\s+)?HORIZON-[A-Z0-9-]+[.:]?\s*.*$", re.IGNORECASE | re.MULTILINE)
    EU_GRANTS_HEADER = re.compile(r"^\s*EU Grants\b.*$", re.IGNORECASE | re.MULTILINE)
    REF_ARES = re.compile(r"Ref\.?\s*Ares\([^)]*\)\s*-\s*\d{2}/\d{2}/\d{4}", re.IGNORECASE)
    TAGGED_NOTICE = re.compile(r"^\s*\[?This document is tagged.*processing.\]?\s*$", re.IGNORECASE | re.MULTILINE)
    EUROPEAN_CITY = re.compile(r"^\s*EUROPEAN\s+CITY\b.*$", re.IGNORECASE | re.MULTILINE)


def normalize_text(text: str) -> str:
    """
    Normalize text for comparison purposes.
    
    Args:
        text: Input text to normalize.
        
    Returns:
        Normalized text (lowercase, normalized quotes, collapsed whitespace).
    """
    # Remove semantic tags
    clean = re.sub(r"#@.*", "", text)
    # Normalize quotes and case - handle both smart quotes and regular apostrophes
    normalized = (
        clean.replace("\u2018", "'")  # Left single quotation mark
        .replace("\u2019", "'")       # Right single quotation mark (apostrophe)
        .replace("\u201C", '"')       # Left double quotation mark
        .replace("\u201D", '"')       # Right double quotation mark
        .lower()
        .strip()
    )
    # Replace punctuation with spaces
    normalized = re.sub(r"[-–—,:;]", " ", normalized)
    # Collapse whitespace
    normalized = " ".join(normalized.split())
    return normalized


def clean_text_line(line: str) -> str:
    """
    Clean a single text line by normalizing whitespace and removing artifacts.
    
    Args:
        line: Input line to clean.
        
    Returns:
        Cleaned line.
    """
    # Remove inline page counter artifacts
    if RegexPatterns.INLINE_PAGE_COUNTER.search(line):
        return ""
    
    # Normalize whitespace
    return " ".join(line.split())


def validate_config_value(value: Any, expected_type: type, name: str) -> Any:
    """
    Validate a configuration value.
    
    Args:
        value: Value to validate.
        expected_type: Expected type of the value.
        name: Name of the configuration parameter.
        
    Returns:
        Validated value.
        
    Raises:
        ValueError: If validation fails.
    """
    if not isinstance(value, expected_type):
        raise ValueError(f"Configuration parameter '{name}' must be of type {expected_type.__name__}, got {type(value).__name__}")
    
    return value


def section_tuple(section: str) -> tuple:
    """
    Convert a dotted section number to a comparable tuple.
    
    Args:
        section: Section number like '3.1.2'.
        
    Returns:
        Tuple of integers for comparison.
    """
    result: List[int] = []
    for part in section.split("."):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit():
            break
        result.append(int(part))
    return tuple(result)


def is_noise_line(line: str, gibberish_chars: set = None) -> bool:
    """
    Determine if a line contains mostly noise/gibberish.
    
    Args:
        line: Line to check.
        gibberish_chars: Set of characters considered gibberish.
        
    Returns:
        True if the line is likely noise.
    """
    if gibberish_chars is None:
        gibberish_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789{}[]-|\\/\'\"().:")
    
    stripped = line.strip()
    
    # Don't treat markdown headings as noise
    if stripped.startswith("#"):
        return False
    
    if len(stripped) < 50:
        # Short lines can still be noise if dominated by symbols
        non_space = [ch for ch in stripped if not ch.isspace()]
        if not non_space:
            return False
        special_ratio = sum(1 for ch in non_space if ch in gibberish_chars) / len(non_space)
        return special_ratio > 0.7
    
    non_space = [ch for ch in stripped if not ch.isspace()]
    if not non_space:
        return False
    
    special_ratio = sum(1 for ch in non_space if ch in gibberish_chars) / len(non_space)
    space_ratio = line.count(" ") / max(len(line), 1)
    long_and_dense = len(stripped) > 120 and space_ratio < 0.05
    
    return special_ratio > 0.6 or long_and_dense
