"""Detection and aggregation of section 3.1 tables."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from sections import HEADING_REGEX
from tables import RectTable
from utils import section_tuple
from config import USE_SECTION_3_TABLES, DETECT_WP_TABLES
from .wp_detector import (
    WorkPackageDetection,
    build_wp_content_from_rect,
    detect_work_package_header,
    extract_work_package_blocks,
)

from .types import TABLE_CAPTION_RE, TableContent, TableLocation


# Use the consolidated utility function
_section_tuple = section_tuple


def find_section_span(lines: List[str], section_num: str) -> Tuple[Optional[int], Optional[int]]:
    """Return the (start, end) indices for a section within flattened lines."""

    wp_row_title_re = re.compile(r"^wp\s*\d+\b", re.IGNORECASE)

    start_idx: Optional[int] = None
    for idx, line in enumerate(lines):
        match = HEADING_REGEX.match(line)
        if match and match.group(1) == section_num:
            start_idx = idx
            break

    if start_idx is None:
        return None, None

    end_idx: Optional[int] = None
    target_key = _section_tuple(section_num)
    target_major = target_key[0] if target_key else None

    for idx in range(start_idx + 1, len(lines)):
        match = HEADING_REGEX.match(lines[idx])
        if not match:
            continue

        # Skip numbered list items like "4. To design ..." which are not section headings.
        if re.match(r"^\d+\.\s", lines[idx]):
            continue

        title = match.group(2).strip()
        # Skip table rows such as "4 WP4 Integration..." that are not real headings.
        if wp_row_title_re.match(title):
            continue

        # Skip numeric-leading rows that still contain multiple numbers (likely table data, not headings).
        if sum(ch.isdigit() for ch in title) >= 2:
            continue

        section = match.group(1)
        section_key = _section_tuple(section)
        if not section_key:
            continue

        # Stay within the current section if the heading is the same or a child (e.g., 3.1.1 under 3.1)
        if section_key[: len(target_key)] == target_key:
            continue

        # If we are on the same major section (e.g., 3.x) but beyond the target subsection (e.g., 3.2 after 3.1), stop
        if target_major is not None and section_key[0] == target_major:
            if len(section_key) >= 2 and len(target_key) >= 2:
                if section_key[1] > target_key[1]:
                    end_idx = idx
                    break
            elif section_key > target_key:
                end_idx = idx
                break

        # If we moved to a higher-level major section (e.g., 4 after 3), stop
        if target_major is not None and section_key[0] > target_major:
            end_idx = idx
            break

    if end_idx is None:
        end_idx = len(lines)

    return start_idx, end_idx


def detect_3_1_tables(
    lines: List[str], section_3_1_start: int, section_3_1_end: int
) -> Dict[str, TableLocation]:
    """Detect Table 3.1x captions within the 3.1 section span."""

    tables: Dict[str, TableLocation] = {}
    region_lines = lines[section_3_1_start:section_3_1_end]

    for offset, line in enumerate(region_lines):
        match = TABLE_CAPTION_RE.search(line)
        if not match:
            continue
        label = f"3.1{match.group(1).lower()}"
        caption_idx = section_3_1_start + offset
        tables[label] = TableLocation(
            label=label,
            caption_idx=caption_idx,
            start_idx=caption_idx + 1,
            end_idx=None,
        )

    sorted_tables = sorted(tables.values(), key=lambda table: table.caption_idx)
    for idx, table in enumerate(sorted_tables):
        if idx < len(sorted_tables) - 1:
            table.end_idx = sorted_tables[idx + 1].caption_idx
        else:
            table.end_idx = section_3_1_end

    return {table.label: table for table in sorted_tables}


def _extend_section_span_for_captions(
    lines: List[str], 
    section_start: int, 
    section_end: int
) -> int:
    """Extend section span if captions occur beyond the initial boundary."""
    caption_indices = [
        idx for idx in range(section_start, len(lines)) if TABLE_CAPTION_RE.search(lines[idx])
    ]
    if not caption_indices:
        return section_end
        
    last_caption = caption_indices[-1]
    if last_caption >= section_end:
        # Find next heading after last caption
        for idx in range(last_caption + 1, len(lines)):
            if HEADING_REGEX.match(lines[idx]):
                return idx
        return len(lines)
    
    return section_end


def _build_table_contents_from_locations(
    lines: List[str], 
    tables: Dict[str, TableLocation],
    synthetic_wp_content: Optional[TableContent]
) -> Dict[str, TableContent]:
    """Build TableContent objects from TableLocation objects."""
    table_contents: Dict[str, TableContent] = {}
    
    for label, location in tables.items():
        start_idx = location.start_idx or 0
        end_idx = location.end_idx if location.end_idx is not None else len(lines)
        content_lines = lines[start_idx:end_idx]
        
        # Use synthetic content for 3.1b if available
        if label == "3.1b" and synthetic_wp_content:
            table_contents[label] = synthetic_wp_content
            continue

        # Extract WP blocks for 3.1b tables (only if WP detection is enabled)
        wp_blocks = None
        if label == "3.1b" and DETECT_WP_TABLES:
            wp_blocks = extract_work_package_blocks(lines, start_idx, end_idx)
        table_contents[label] = TableContent(location=location, lines=content_lines, wp_blocks=wp_blocks)
    
    return table_contents


def _add_synthetic_wp_content_if_missing(
    table_contents: Dict[str, TableContent],
    synthetic_wp_content: Optional[TableContent],
    rect_tables: Optional[Sequence[RectTable]]
) -> None:
    """Add synthetic WP content if 3.1b is missing or incomplete."""
    # Add synthetic content if 3.1b is missing
    if "3.1b" not in table_contents and synthetic_wp_content:
        table_contents["3.1b"] = synthetic_wp_content

    # If 3.1b is missing or lacks WP blocks, synthesize from rectangular tables
    if ("3.1b" not in table_contents or not table_contents["3.1b"].wp_blocks) and rect_tables:
        rect_payload = build_wp_content_from_rect(rect_tables or [])
        if rect_payload:
            all_lines, wp_blocks = rect_payload
            location = TableLocation(label="3.1b", caption_idx=None, start_idx=None, end_idx=None)
            table_contents["3.1b"] = TableContent(location=location, lines=all_lines, wp_blocks=wp_blocks or None)


def _trim_table_3_1a_if_overlapping(table_contents: Dict[str, TableContent]) -> None:
    """Trim Table 3.1a if it overlaps with WP descriptions."""
    if "3.1a" not in table_contents:
        return
        
    a_lines = table_contents["3.1a"].lines
    cutoff = None
    for idx, ln in enumerate(a_lines):
        if re.match(r"work package number", ln, re.IGNORECASE):
            cutoff = idx
            break
    
    if cutoff is not None and cutoff > 0:
        table_contents["3.1a"] = TableContent(
            location=table_contents["3.1a"].location,
            lines=a_lines[:cutoff],
            wp_blocks=None,
        )


def _add_semantic_wp_content_if_needed(
    lines: List[str],
    section_start: int,
    section_end: int,
    tables: Dict[str, TableLocation],
    table_contents: Dict[str, TableContent]
) -> None:
    """Add 3.1b content from semantic markers if caption is missing."""
    # Find WP number marker
    b_start = None
    for idx in range(section_start, section_end):
        if re.match(r"work package number\s+\d+", lines[idx], re.IGNORECASE):
            b_start = idx
            break
    
    if b_start is None:
        return
        
    # Find next caption after b_start to mark the end of 3.1b
    next_caption = min(
        (loc.caption_idx for loc in tables.values() if loc.caption_idx and loc.caption_idx > b_start),
        default=section_end,
    )
    
    location = TableLocation(label="3.1b", caption_idx=b_start, start_idx=b_start, end_idx=next_caption)
    wp_blocks = extract_work_package_blocks(lines, b_start, next_caption)
    
    # Determine if we should overwrite existing content
    should_overwrite = "3.1b" not in table_contents
    if "3.1b" in table_contents:
        existing = table_contents["3.1b"]
        should_overwrite = should_overwrite or existing.location.caption_idx is None
        should_overwrite = should_overwrite or not existing.wp_blocks
    
    if should_overwrite:
        table_contents["3.1b"] = TableContent(
            location=location, 
            lines=lines[b_start:next_caption], 
            wp_blocks=wp_blocks
        )


def collect_section_3_1_tables(
    lines: List[str],
    rect_tables: Optional[Sequence[RectTable]] = None,
) -> Tuple[Tuple[Optional[int], Optional[int]], Dict[str, TableContent]]:
    """Collect Table 3.1 content (including WP blocks for 3.1b).
    
    Args:
        lines: Flattened text lines from the PDF.
        rect_tables: Optional rectangular tables extracted from PDF geometry.
        
    Returns:
        Tuple of (section_span, table_contents) where:
        - section_span: (start_idx, end_idx) of section 3.1 or (None, None)
        - table_contents: Dictionary mapping table labels to TableContent objects
    """
    # Early return if section 3 table extraction is disabled
    if not USE_SECTION_3_TABLES:
        return (None, None), {}
    
    # Step 1: Find section 3.1 span
    section_start, section_end = find_section_span(lines, "3.1")
    if section_start is None or section_end is None:
        return (None, None), {}

    # Step 2: Extend span if captions occur beyond boundary
    section_end = _extend_section_span_for_captions(lines, section_start, section_end)

    # Step 3: Detect table locations from captions
    tables = detect_3_1_tables(lines, section_start, section_end)

    # Step 4: Add fallback synthetic 3.1b if no captions found but we have rect tables
    if not tables and rect_tables and DETECT_WP_TABLES:
        tables["3.1b"] = TableLocation(
            label="3.1b",
            caption_idx=None,
            start_idx=section_start,
            end_idx=section_end,
        )

    # Step 5: Detect work package content (only if WP detection is enabled)
    wp_detection = None
    synthetic_wp_content = None
    if DETECT_WP_TABLES:
        wp_detection = detect_work_package_header(lines, (section_start, section_end), rect_tables or [])
        synthetic_wp_content = _build_synthetic_wp_content(lines, wp_detection)

    # Step 6: Build table contents from locations
    table_contents = _build_table_contents_from_locations(lines, tables, synthetic_wp_content)

    # Step 7: Add synthetic WP content if missing or incomplete (only if WP detection is enabled)
    if DETECT_WP_TABLES:
        _add_synthetic_wp_content_if_missing(table_contents, synthetic_wp_content, rect_tables)

    # Step 8: Clean up overlapping content
    _trim_table_3_1a_if_overlapping(table_contents)

    # Step 9: Add semantic WP content if needed (only if WP detection is enabled)
    if DETECT_WP_TABLES:
        _add_semantic_wp_content_if_needed(lines, section_start, section_end, tables, table_contents)

    return (section_start, section_end), table_contents


def _build_synthetic_wp_content(
    lines: List[str],
    detection: Optional[WorkPackageDetection],
) -> Optional[TableContent]:
    if not detection or detection.stage == "caption":
        return None

    if detection.stage == "table_structure":
        payload = build_wp_content_from_rect(detection.tables or ([detection.table] if detection.table else []))
        if not payload:
            return None
        all_lines, wp_blocks = payload
        location = TableLocation(label="3.1b", caption_idx=None, start_idx=None, end_idx=None)
        return TableContent(location=location, lines=all_lines, wp_blocks=wp_blocks or None)

    if detection.stage == "semantic" and detection.line_span:
        start_idx, end_idx = detection.line_span
        location = TableLocation(label="3.1b", caption_idx=start_idx, start_idx=start_idx, end_idx=end_idx)
        wp_blocks = extract_work_package_blocks(lines, start_idx, end_idx)
        return TableContent(location=location, lines=lines[start_idx:end_idx], wp_blocks=wp_blocks)

    return None
