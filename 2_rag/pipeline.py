"""Pipeline orchestration module for PDF extraction.

This module coordinates the full PDF extraction pipeline:
1. Text extraction and flattening
2. Section parsing and heading detection
3. Table detection and extraction
4. Markdown rendering

The pipeline follows a clear sequence:
    PDF → Reader → Sections → Tables → Renderer → Markdown

All components are modular and can be enabled/disabled via configuration.
"""

from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from logging_setup import get_logger

from config import (
    INCLUDE_SECTION_CONTENT,
    USE_HEADINGS,
    USE_3_1_TABLE_CAPTIONS,
    USE_SECTION_3_TABLES,
    USE_LEVEL3_SECTION_1_HEADINGS,
    USE_LEVEL3_SECTION_2_HEADINGS,
)
from level3_headings import Level3Heading, extract_level3_headings
from reader import compute_common_lines, extract_raw_lines, flatten_lines
from render import render_markdown, render_tables_only
from sections import HEADING_REGEX, Section, parse_sections
from tables import extract_tables
from section_processors.section_3_1 import (
    TABLE_DEFS,
    TABLE_LABEL_REGEX,
    collect_section_3_1_tables,
    summarize_section_3_1,
    TableContent,
)


def _attach_level3_headings(
    sections: Sequence["Section"], level3_headings: Sequence[Level3Heading]
) -> List["Section"]:
    """Attach level-3 headings to their parent sections.
    
    Args:
        sections: List of Section objects to attach headings to.
        level3_headings: List of Level3Heading objects to attach.
        
    Returns:
        New list of Section objects with level3 headings attached.
    """
    section_map = {section.number: section for section in sections}
    by_parent: Dict[str, List[Level3Heading]] = {}

    for heading in level3_headings:
        parent_key = heading.parent
        # Only attach to exact parent matches - no partial matching or fallback
        if parent_key not in section_map:
            continue
        by_parent.setdefault(parent_key, []).append(heading)

    updated_sections = []
    for section in sections:
        # Only attach level-3 headings to their exact parent section
        # (e.g., heading with parent "1.1" goes to section "1.1", not section "1")
        headings_to_add = []
        if section.number in by_parent:
            headings_to_add = sorted(by_parent[section.number], key=lambda h: h.line_index)
        
        # Add headings using immutable API
        updated_section = section
        for heading in headings_to_add:
            updated_section = updated_section.add_level3_heading(heading)
        
        updated_sections.append(updated_section)
    
    return updated_sections


def _find_section_3_start(flat_lines: Sequence[str], sections: Sequence["Section"]) -> Optional[int]:
    """
    Locate the first line index that starts Section 3, using parsed sections for validation.
    
    Uses parsed sections to ensure we find the real section 3 heading (not a false positive
    from headers/footers or table captions). Validates that section 2 exists and comes before
    section 3. If validation fails or boundary is suspiciously early, returns None to scan
    all lines (useful for malformed docs).
    
    Args:
        flat_lines: Raw text lines from the PDF.
        sections: List of parsed Section objects.
        
    Returns:
        Line index where section 3 begins, or None if not found or validation fails.
    """
    # Check if section 3 exists in parsed sections
    section_3 = None
    section_2 = None
    for section in sections:
        if section.number == "3":
            section_3 = section
        elif section.number == "2":
            section_2 = section
    
    # If section 3 doesn't exist, return None to scan all lines
    if section_3 is None:
        return None
    
    # Validate that section 2 exists and comes before section 3
    # This ensures we're not finding a false positive early in the document
    if section_2 is None:
        # No section 2 found - suspicious, fall back to scanning all lines
        return None
    
    # Find section 2's position in flat_lines to ensure section 3 comes after it
    section_2_start = None
    for idx, line in enumerate(flat_lines):
        match = HEADING_REGEX.match(line.strip())
        if match and match.group(1) == "2":
            title = match.group(2).strip().lower()
            # Validate it's actually section 2 by checking title
            if section_2 and (section_2.title.lower()[:20] in title or title in section_2.title.lower()[:30]):
                section_2_start = idx
                break
    
    # Fallback: if section 2 exists in parsed sections but wasn't found via heading regex
    # (e.g., detected via tags), try to find it by looking for section 2 content
    if section_2_start is None and section_2 is not None:
        # Look for section 2 keywords after section 1
        section_1_start = None
        for idx, line in enumerate(flat_lines):
            match = HEADING_REGEX.match(line.strip())
            if match and match.group(1) == "1":
                section_1_start = idx
                break
        
        if section_1_start is not None:
            # Search for section 2 content keywords after section 1
            for idx in range(section_1_start + 1, len(flat_lines)):
                line_lower = flat_lines[idx].lower()
                if any(keyword in line_lower for keyword in ["impact", "pathways", "project's pathways"]):
                    # Look backwards for section 2 heading within reasonable distance
                    for back_idx in range(max(0, idx - 20), idx):
                        match = HEADING_REGEX.match(flat_lines[back_idx].strip())
                        if match and match.group(1) == "2":
                            title = match.group(2).strip().lower()
                            # Validate it's actually section 2 by checking title
                            if section_2 and (section_2.title.lower()[:20] in title or title in section_2.title.lower()[:30]):
                                section_2_start = back_idx
                                break
                    if section_2_start is not None:
                        break
    
    # Calculate minimum reasonable position (5% of document, but at least 10 lines)
    min_reasonable_position = max(10, len(flat_lines) // 20)
    
    # If we can't find section 2's position (even after fallback), return None to scan all lines
    # This is safer than potentially finding a false positive section 3 that cuts off level-3 headings
    if section_2_start is None:
        return None
    
    # Now search for section 3, starting after section 2
    search_start = section_2_start + 1
    
    for idx in range(search_start, len(flat_lines)):
        line = flat_lines[idx].strip()
        match = HEADING_REGEX.match(line)
        if match:
            number = match.group(1)
            # Look for exact match "3" (not "3.1", "3.2", etc.)
            if number == "3":
                title = match.group(2).strip().lower()
                # Validate it's actually section 3 by checking title against parsed section
                if section_3 and (section_3.title.lower()[:20] in title or title in section_3.title.lower()[:30]):
                    # Validate that section 3 comes after section 2 and is not suspiciously early
                    if idx > section_2_start and idx >= min_reasonable_position:
                        return idx
    
    return None


def _extract_and_flatten_text(pdf_path: Path) -> List[str]:
    """Extract and flatten text from PDF, removing headers/footers.
    
    Args:
        pdf_path: Path to the PDF file to process.
        
    Returns:
        List of flattened text lines with headers/footers removed.
        
    Raises:
        PDFReadError: If the PDF cannot be read.
        PDFCorruptedError: If the PDF is corrupted.
    """
    logger = get_logger(__name__)
    
    pages = extract_raw_lines(pdf_path)
    logger.info(f"Extracted raw pages={len(pages)}")

    common = compute_common_lines(pages)
    logger.info(f"Common header/footer lines removed={len(common)}")

    flat = flatten_lines(pages, common)
    logger.info(f"Flattened lines={len(flat)}")
    
    return flat


def _extract_tables_and_content(pdf_path: Path, flat_lines: List[str]) -> Tuple[Tuple[Optional[int], Optional[int]], Dict[str, TableContent]]:
    """Extract tables and table content from PDF if enabled.
    
    Args:
        pdf_path: Path to the PDF file to process.
        flat_lines: Flattened text lines from the PDF.
        
    Returns:
        Tuple of (section_span, table_contents):
        - section_span: (start_idx, end_idx) of section 3.1 or (None, None)
        - table_contents: Dictionary mapping table labels to TableContent objects
        
    Note:
        Only runs if USE_SECTION_3_TABLES is enabled in configuration.
    """
    logger = get_logger(__name__)
    
    if not USE_SECTION_3_TABLES:
        logger.info("Section 3 table extraction disabled via config")
        return (None, None), {}
    
    rect_tables = extract_tables(pdf_path)
    section_span, table_contents = collect_section_3_1_tables(flat_lines, rect_tables=rect_tables)
    logger.info(
        f"Detected {len(table_contents)} tables in section 3.1 "
        f"(rect tables={len(rect_tables)})"
    )
    
    return section_span, table_contents


def _process_sections_and_headings(flat_lines: List[str], pdf_path: Path) -> Tuple[List[Section], List[str]]:
    """Parse sections and attach level-3 headings if enabled.
    
    Args:
        flat_lines: Flattened text lines from the PDF.
        pdf_path: Path to PDF for program detection.
        
    Returns:
        Tuple of (sections, modified_lines) where:
        - sections: List of parsed Section objects with level-3 headings attached if enabled.
        - modified_lines: Lines with mid-line headings stripped to prevent duplication.
        
    Note:
        Level-3 heading extraction is controlled by USE_LEVEL3_SECTION_1_HEADINGS
        and USE_LEVEL3_SECTION_2_HEADINGS configuration flags.
    """
    logger = get_logger(__name__)
    
    # Only pass table parameters if table caption detection is enabled
    # This prevents table captions from being detected and added to sections when disabled
    sections = parse_sections(
        flat_lines, 
        pdf_path=pdf_path,  # Pass path for program detection
        table_defs=TABLE_DEFS if USE_3_1_TABLE_CAPTIONS else None, 
        table_label_regex=TABLE_LABEL_REGEX if USE_3_1_TABLE_CAPTIONS else None
    )
    logger.info(f"Parsed sections={len(sections)}")

    modified_lines = flat_lines  # Default: no modifications
    level3_enabled = USE_LEVEL3_SECTION_1_HEADINGS or USE_LEVEL3_SECTION_2_HEADINGS
    if level3_enabled:
        section_3_start = _find_section_3_start(flat_lines, sections)
        third_level, modified_lines = extract_level3_headings(flat_lines, section_3_start=section_3_start)
        sections = _attach_level3_headings(sections, third_level)
        logger.info(f"Detected {len(third_level)} level-3 headings in sections 1-2")
    
    return sections, modified_lines


def _render_markdown_output(sections: Optional[List[Section]], table_contents: Dict[str, TableContent]) -> Optional[str]:
    """Render the final Markdown output based on configuration.
    
    Args:
        sections: Optional list of Section objects to render.
        table_contents: Dictionary of table contents to include.
        
    Returns:
        Rendered Markdown string or None if rendering is disabled or no content.
        
    Note:
        Rendering behavior is controlled by USE_HEADINGS and USE_SECTION_3_TABLES
        configuration flags. If headings are disabled, only tables are rendered.
    """
    logger = get_logger(__name__)
    
    if not USE_HEADINGS:
        logger.info("Heading extraction disabled via config")
        if USE_SECTION_3_TABLES and table_contents:
            md = render_tables_only(table_contents, table_defs=TABLE_DEFS)
            logger.info("Markdown rendered (tables-only)")
            return md
        return None
    
    if not sections:
        return None
        
    md = render_markdown(
        sections,
        table_contents=table_contents if USE_SECTION_3_TABLES else None,
        table_defs=TABLE_DEFS,
        include_section_content=INCLUDE_SECTION_CONTENT,
    )
    logger.info("Markdown rendered")
    return md


def run_pipeline(pdf_path: Path) -> Tuple[Optional[str], Tuple[Optional[int], Optional[int]], Dict[str, TableContent]]:
    """Run the full extraction pipeline for a single PDF.
    
    Args:
        pdf_path: Path to the PDF file to process.
        
    Returns:
        Tuple of (markdown_content, section_span, table_contents).
        - markdown_content: Rendered Markdown string or None
        - section_span: Tuple of (start_idx, end_idx) for section 3.1 or (None, None)
        - table_contents: Dictionary mapping table labels to TableContent objects
    """
    logger = get_logger(__name__)
    logger.info(f"Starting extraction: {pdf_path}")

    # Step 1: Extract and flatten text
    flat_lines = _extract_and_flatten_text(pdf_path)
    
    # Step 2: Process sections and headings (if enabled) - pass pdf_path
    if USE_HEADINGS:
        sections, modified_lines = _process_sections_and_headings(flat_lines, pdf_path)
    else:
        sections = None
        modified_lines = flat_lines
    
    # Step 3: Extract tables and content (use modified_lines to avoid duplicated heading text)
    section_span, table_contents = _extract_tables_and_content(pdf_path, modified_lines)
    
    # Step 4: Render Markdown output
    md = _render_markdown_output(sections, table_contents)
    
    # Step 5: Generate summary (if tables enabled)
    if USE_SECTION_3_TABLES:
        summarize_section_3_1(pdf_path, section_span, table_contents)

    return md, section_span, table_contents
