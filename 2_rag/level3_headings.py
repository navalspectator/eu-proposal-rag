"""Third-level heading extractor dedicated to Sections 1 and 2.

This module exists separately from the level 1/2 heading parsing and the
Section 3 table caption detection. Its only responsibility is to look for
nested headings (e.g., 1.1.1, 1.a.1, 2.1.2) that live under Sections 1 or 2.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from config import USE_LEVEL3_SECTION_1_HEADINGS, USE_LEVEL3_SECTION_2_HEADINGS

LEVEL3_HEADING_RE = re.compile(
    r"""
    ^
    \s*
    (?P<number>(?P<section>[12])\.(?P<parent>[0-9A-Za-z]+)\.(?P<child>[0-9A-Za-z]+))
    (?!\.[0-9A-Za-z])            # reject level-4 patterns like 1.2.1.4
    (?:\s*[\)\.\:\-–,;])?        # allow whitespace followed by common punctuation (period, comma, colon, dash, semicolon, closing paren)
    \s+
    (?P<title>.+?)
    \s*$
    """,
    re.VERBOSE,
)

# Patterns to filter out WP rows and task rows that shouldn't be promoted to headings
WP_ROW_RE = re.compile(r"^wp\s*\d+\b", re.IGNORECASE)
TASK_RE = re.compile(r"\btask\s*\d+\.\d+\b|\bt\d+\.\d+\b", re.IGNORECASE)


@dataclass
class Level3Heading:
    """Structured representation of a Section 1/2 third-level heading."""

    number: str
    title: str
    section: str
    parent: str
    line_index: int
    source_line: str


def _section_enabled(section: str) -> bool:
    if section == "1":
        return USE_LEVEL3_SECTION_1_HEADINGS
    if section == "2":
        return USE_LEVEL3_SECTION_2_HEADINGS
    return False


def _truncate_title(title: str, max_length: int = 100) -> str:
    """Truncate title to maximum length.
    
    Headings should be short. If a title is very long, it likely includes
    paragraph text. This function truncates at max_length, trying to break at word boundary.
    
    Args:
        title: The full title extracted from the line
        max_length: Maximum length (default 100)
        
    Returns:
        Truncated title, or original title if short enough
    """
    # If title is short, no need to truncate
    if len(title) <= max_length:
        return title
    
    # Truncate at max_length, try to break at word boundary
    truncated = title[:max_length]
    last_space = truncated.rfind(' ')
    if last_space > max_length * 0.8:  # Only if we're not losing too much
        return truncated[:last_space].strip()
    
    return truncated.strip()


def extract_level3_headings(
    lines: Sequence[str], section_3_start: Optional[int] = None
) -> Tuple[List[Level3Heading], List[str]]:
    """
    Scan flattened text lines for Section 1/2 level-3 headings.
    
    Only extracts headings that start at the beginning of a line (after optional whitespace).
    This ensures we only capture real headings, not references or embedded text.

    Args:
        lines: Raw text lines (already stripped of headers/footers).
        section_3_start: Optional line index where section 3 begins. If provided,
            scanning stops before this index to avoid extracting headings from
            section 3 content. If None, scans all lines (useful for malformed docs).

    Returns:
        A tuple of (headings, modified_lines) where:
        - headings: A list of normalized Level3Heading objects.
        - modified_lines: A copy of lines (unchanged, since we only match start-of-line).
    """

    results: List[Level3Heading] = []
    modified_lines = list(lines)  # Create mutable copy (unchanged for start-of-line only)

    # Determine the scan limit: stop before section 3 if provided
    scan_limit = section_3_start if section_3_start is not None else len(lines)

    for idx, raw_line in enumerate(lines):
        # Stop scanning if we've reached section 3
        if idx >= scan_limit:
            break

        line = raw_line.strip()
        if not line:
            continue

        # Only match headings that start at the beginning of the line
        match = LEVEL3_HEADING_RE.match(line)
        if not match:
            continue

        section = match.group("section")
        if not _section_enabled(section):
            continue

        number = match.group("number")
        parent = f"{section}.{match.group('parent')}"
        title = match.group("title").strip()

        # Skip if title is empty or just whitespace
        if not title:
            continue
        
        # Truncate title to max 100 characters if it's too long
        # This prevents paragraph text from being included in the heading
        title = _truncate_title(title, max_length=100)

        # Skip if title accidentally echoes another numbering string,
        # which usually indicates a false-positive table row.
        if LEVEL3_HEADING_RE.match(title):
            continue

        # Skip WP rows (e.g., "WP4 Integration...") that match level-3 heading pattern
        # but are actually table rows, not real headings
        if WP_ROW_RE.match(title):
            continue

        # Skip task rows (e.g., "Task 1.2...") that match level-3 heading pattern
        # but are actually task descriptions, not real headings
        if TASK_RE.search(title):
            continue

        results.append(
            Level3Heading(
                number=number,
                title=title,
                section=section,
                parent=parent,
                line_index=idx,
                source_line=raw_line.strip(),
            )
        )

    return results, modified_lines
