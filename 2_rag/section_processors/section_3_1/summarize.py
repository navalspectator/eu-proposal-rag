"""Logging/printing summary of detected section 3.1 tables."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Optional, Tuple

from config import USE_SECTION_3_TABLES
from .types import TABLE_DEFS, TableContent


def summarize_section_3_1(
    pdf_path: Path,
    section_span: Tuple[Optional[int], Optional[int]],
    tables: Dict[str, TableContent],
) -> None:
    """Log and print the detected 3.1 tables and work-package blocks."""
    
    # Early return if section 3 table extraction is disabled
    if not USE_SECTION_3_TABLES:
        return

    start, end = section_span
    if start is None or end is None:
        logging.warning(f"[3.1 summary] Section 3.1 not found in {pdf_path.name}")
        print(f"\n=== Section 3.1 summary for {pdf_path.name} ===")
        print("Section 3.1 not found.")
        return

    ordered_tables = sorted(
        tables.values(),
        key=lambda table: (
            list(TABLE_DEFS.keys()).index(table.location.label) if table.location.label in TABLE_DEFS else 999,
            table.location.caption_idx is None,
            table.location.caption_idx if table.location.caption_idx is not None else float("inf"),
        ),
    )
    logging.info(
        f"[3.1 summary] Tables in {pdf_path.name}: {', '.join(t.location.label for t in ordered_tables) or 'none'}"
    )

    print(f"\n=== Section 3.1 summary for {pdf_path.name} ===")
    print(f"Section span: lines {start}-{end}")

    if ordered_tables:
        print("\nFound tables in 3.1:")
        for table in ordered_tables:
            loc = table.location
            caption = loc.caption_idx if loc.caption_idx is not None else "n/a"
            start_line = loc.start_idx if loc.start_idx is not None else "n/a"
            end_line = loc.end_idx if loc.end_idx is not None else "n/a"
            print(f"  - {loc.label} at line {caption} (content: {start_line}-{end_line})")
    else:
        print("\nNo Table 3.1 captions detected in section 3.1.")

    table_b = tables.get("3.1b")
    if table_b is None or not table_b.wp_blocks:
        print("\nNo work package blocks detected in Table 3.1b.")
        return

    logging.info(
        f"[3.1 summary] Work packages in {pdf_path.name}: {', '.join(f'WP{wp.wp_no}' for wp in table_b.wp_blocks)}"
    )
    print("\nWork package blocks in 3.1b:")
    for wp in table_b.wp_blocks:
        print(f"  - WP{wp.wp_no}: lines {wp.start_idx}-{wp.end_idx} ({len(wp.lines)} lines)")
