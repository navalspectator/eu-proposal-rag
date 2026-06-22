"""Utilities for extracting work-package blocks and synthesizing WP content."""

from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

from config import WP_LOOKAHEAD_LIMIT
from tables import RectTable

from .types import (
    TITLE_HINT_RE,
    WP_META_HINTS,
    WP_START_RE,
    WorkPackageBlock,
)


def extract_work_package_blocks(lines: Sequence[str], start_idx: int, end_idx: int) -> List[WorkPackageBlock]:
    """Split a WP region into work-package blocks by WP number and title/meta cues."""

    wp_region = lines[start_idx:end_idx]
    work_packages: List[WorkPackageBlock] = []
    current_block: Optional[dict] = None

    for offset, line in enumerate(wp_region):
        match = WP_START_RE.match(line.strip())
        if not match:
            continue

        lookahead_limit = min(offset + WP_LOOKAHEAD_LIMIT, len(wp_region))
        window = wp_region[offset + 1 : lookahead_limit]
        if not (
            any(TITLE_HINT_RE.search(wp_region[idx]) for idx in range(offset + 1, lookahead_limit))
            or any(WP_META_HINTS.search(ln) for ln in window)
        ):
            continue

        if current_block is not None:
            current_block["end_idx"] = start_idx + offset
            work_packages.append(
                WorkPackageBlock(
                    wp_no=current_block["wp_no"],
                    start_idx=current_block["start_idx"],
                    end_idx=current_block["end_idx"],
                    lines=list(lines[current_block["start_idx"] : current_block["end_idx"]]),
                )
            )

        wp_no = int(match.group(1) or match.group(2) or match.group(3))
        current_block = {"wp_no": wp_no, "start_idx": start_idx + offset}

    if current_block is not None:
        current_block["end_idx"] = end_idx
        work_packages.append(
            WorkPackageBlock(
                wp_no=current_block["wp_no"],
                start_idx=current_block["start_idx"],
                end_idx=current_block["end_idx"],
                lines=list(lines[current_block["start_idx"] : current_block["end_idx"]]),
            )
        )

    return work_packages


def wp_tables_from_rect(rect_tables: Sequence[RectTable]) -> List[RectTable]:
    """Filter rectangular tables that look like WP description subtables."""

    if not rect_tables:
        return []

    wp_candidates: List[RectTable] = []
    for table in rect_tables:
        if not table.rows:
            continue
        header_rows = table.rows[:2] if len(table.rows) >= 2 else table.rows
        header_text = " ".join(" ".join(r) for r in header_rows).lower()
        if "wp#" in header_text or "work package" in header_text:
            meta_hits = sum(
                1
                for hint in ["lead beneficiary", "lead participant", "pms", "start month", "end month"]
                if hint in header_text
            )
            if meta_hits >= 2 or "wp#" in header_text:
                wp_candidates.append(table)

    return wp_candidates


def build_wp_content_from_rect(rect_tables: Sequence[RectTable]) -> Optional[Tuple[List[str], List[WorkPackageBlock]]]:
    """Build WP content (lines + blocks) from rectangular WP tables."""

    wp_tables = wp_tables_from_rect(rect_tables)
    if not wp_tables:
        return None

    wp_blocks: List[WorkPackageBlock] = []
    all_lines: List[str] = []
    cursor = 0
    for rect in wp_tables:
        rows = [" ".join(row).strip() for row in rect.rows if any(cell.strip() for cell in row)]
        if not rows:
            continue
        wp_no = None
        header_text = " ".join(rect.rows[0]) if rect.rows else ""
        m = re.search(r"wp[#\s]*?(\d+)", header_text, re.IGNORECASE)
        if m:
            wp_no = int(m.group(1))
        start_idx = cursor
        end_idx = cursor + len(rows)
        cursor = end_idx
        wp_blocks.append(
            WorkPackageBlock(
                wp_no=wp_no or len(wp_blocks) + 1,
                start_idx=start_idx,
                end_idx=end_idx,
                lines=rows,
            )
        )
        all_lines.extend(rows)

    return all_lines, wp_blocks
