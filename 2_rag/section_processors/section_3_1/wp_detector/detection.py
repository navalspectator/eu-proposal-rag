"""Stage 1–3 detection pipeline for Table 3.1b (Work Package description)."""

from __future__ import annotations

from typing import Iterable, Optional, Sequence, Tuple

from config import TABLE_3_1_CAPTION_RE, WP_DETECTION_CONFIDENCE
from tables import RectTable

from .types import (
    DESCRIPTION_RE,
    HEADER_HINTS,
    OBJECTIVES_RE,
    TASK_RE,
    WORK_PACKAGE_NUMBER_RE,
    WORK_PACKAGE_TITLE_RE,
    WP_HEADER_RE,
    WP_ROW_RE,
    WorkPackageDetection,
)


def detect_work_package_header(
    lines: Sequence[str],
    section_span: Tuple[Optional[int], Optional[int]],
    tables: Sequence[RectTable],
) -> Optional[WorkPackageDetection]:
    """Detect the WP description header using caption, structure, and semantic cues."""

    stage_one = _detect_by_caption(lines, section_span)
    if stage_one:
        return stage_one

    stage_two = _detect_by_table_structure(tables)
    if stage_two:
        return stage_two

    return _detect_by_semantics(lines, section_span)


def _detect_by_caption(
    lines: Sequence[str],
    section_span: Tuple[Optional[int], Optional[int]],
) -> Optional[WorkPackageDetection]:
    start, end = section_span
    if start is None or end is None:
        return None
    for idx in range(start, end):
        line = lines[idx]
        if TABLE_3_1_CAPTION_RE.search(line):
            return WorkPackageDetection(
                stage="caption",
                confidence=WP_DETECTION_CONFIDENCE["caption"],
                caption_idx=idx,
                line_span=(idx, min(end, idx + 80)),
                notes="Detected 'Table 3.1b' caption",
            )
    return None


def _detect_by_table_structure(tables: Sequence[RectTable]) -> Optional[WorkPackageDetection]:
    wp_tables: list[RectTable] = []
    for rect_table in tables:
        if not rect_table.rows:
            continue
        header_rows = rect_table.rows[:2] if len(rect_table.rows) >= 2 else rect_table.rows
        header = " ".join([" ".join(row) for row in header_rows]).lower()
        hint_hits = sum(1 for hint in HEADER_HINTS if hint in header)
        if hint_hits >= 2:
            wp_tables.append(rect_table)
            continue

        # Check whether first column strongly resembles WP numbering.
        first_column = [row[0] for row in rect_table.rows if row]
        if first_column and _is_wp_series(first_column) and WP_HEADER_RE.search(header):
            wp_tables.append(rect_table)
            continue

        # Explicitly catch WP tables with the 'WP#' header pattern.
        if "wp#" in header:
            wp_tables.append(rect_table)

    if wp_tables:
        primary = wp_tables[0]
        return WorkPackageDetection(
            stage="table_structure",
            confidence=WP_DETECTION_CONFIDENCE["table_structure"],
            page_num=primary.page_num,
            table=primary,
            tables=wp_tables,
            notes="Header row matched WP hints",
        )
    return None


def _detect_by_semantics(
    lines: Sequence[str],
    section_span: Tuple[Optional[int], Optional[int]],
) -> Optional[WorkPackageDetection]:
    start, end = section_span
    if start is None or end is None:
        return None

    window = lines[start:end]
    for offset, line in enumerate(window):
        line_lower = line.lower()
        if WORK_PACKAGE_NUMBER_RE.search(line_lower):
            semantic_range = _expand_semantic_range(window, offset)
            if semantic_range is None:
                continue
            range_start, range_end = semantic_range
            absolute_start = start + range_start
            absolute_end = start + range_end
            return WorkPackageDetection(
                stage="semantic",
                confidence=WP_DETECTION_CONFIDENCE["semantic_block"],
                line_span=(absolute_start, absolute_end),
                notes="Semantic WP block detected (no table)",
            )
        if header := _detect_wp_block_header(line_lower):
            absolute_idx = start + offset
            return WorkPackageDetection(
                stage="semantic",
                confidence=WP_DETECTION_CONFIDENCE["semantic_header"],
                line_span=(absolute_idx, min(end, absolute_idx + 120)),
                notes=f"Detected semantic header '{header}'",
            )
    return None


def _expand_semantic_range(lines: Sequence[str], start_offset: int) -> Optional[Tuple[int, int]]:
    """Expand from the WP number line until the next heading-like separator."""

    found_title = False
    found_objectives = False
    found_description = False
    found_task = False

    for idx in range(start_offset, len(lines)):
        lowered = lines[idx].lower()
        if not found_title and WORK_PACKAGE_TITLE_RE.search(lowered):
            found_title = True
        if OBJECTIVES_RE.search(lowered):
            found_objectives = True
        if DESCRIPTION_RE.search(lowered):
            found_description = True
        if TASK_RE.search(lowered):
            found_task = True

        if idx > start_offset and lines[idx].strip() == "":
            if found_objectives and (found_description or found_task):
                return start_offset, idx

    if found_objectives and (found_description or found_task):
        return start_offset, len(lines)
    return None


def _detect_wp_block_header(line_lower: str) -> Optional[str]:
    if WORK_PACKAGE_NUMBER_RE.search(line_lower) and WORK_PACKAGE_TITLE_RE.search(line_lower):
        return "combined WP number/title"
    if line_lower.startswith("work package description"):
        return "work package description"
    return None


def _is_wp_series(values: Iterable[str]) -> bool:
    wp_hits = 0
    for value in values:
        if WP_ROW_RE.match(value.strip()):
            wp_hits += 1
    return wp_hits >= 3
