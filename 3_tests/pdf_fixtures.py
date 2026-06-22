"""Minimal PDF fixture builder for deterministic tests (no external deps)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple


@dataclass
class TableDef:
    """Definition for a simple grid-based table."""

    x0: float
    y0: float
    col_widths: Sequence[float]
    row_height: float
    rows: List[List[str]]


def _escape_pdf_text(text: str) -> str:
    """Escape parentheses and backslashes for PDF literal strings."""

    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def _text_block(
    lines: Sequence[str],
    start_x: float = 60,
    start_y: float = 770,
    line_height: float = 16,
) -> str:
    """Render a simple text block using a single font."""

    if not lines:
        return ""

    parts: List[str] = [
        "BT",
        "/F1 12 Tf",
        f"1 0 0 1 {start_x:.2f} {start_y:.2f} Tm",
        f"{line_height:.2f} TL",
    ]
    for idx, line in enumerate(lines):
        if idx > 0:
            parts.append("T*")
        parts.append(f"({_escape_pdf_text(line)}) Tj")
    parts.append("ET")
    return "\n".join(parts)


def _table_commands(table: TableDef) -> str:
    """Draw a grid table with text inside cells."""

    x_positions: List[float] = [table.x0]
    for width in table.col_widths:
        x_positions.append(x_positions[-1] + width)

    y_positions: List[float] = [table.y0 - idx * table.row_height for idx in range(len(table.rows) + 1)]

    cmds: List[str] = ["1 w"]
    # Horizontal lines
    for y in y_positions:
        cmds.append(f"{x_positions[0]:.2f} {y:.2f} m {x_positions[-1]:.2f} {y:.2f} l S")
    # Vertical lines
    for x in x_positions:
        cmds.append(f"{x:.2f} {y_positions[0]:.2f} m {x:.2f} {y_positions[-1]:.2f} l S")

    # Cell text
    cmds.append("BT")
    cmds.append("/F1 10 Tf")
    for r_idx, row in enumerate(table.rows):
        for c_idx, cell in enumerate(row):
            cx = x_positions[c_idx] + 4
            cy = y_positions[r_idx + 1] + (table.row_height * 0.35)
            cmds.append(f"1 0 0 1 {cx:.2f} {cy:.2f} Tm")
            cmds.append(f"({_escape_pdf_text(cell)}) Tj")
    cmds.append("ET")
    return "\n".join(cmds)


def _page_stream(lines: Sequence[str], tables: Iterable[TableDef] | None = None) -> bytes:
    """Build a single page content stream."""

    parts: List[str] = []
    text_block = _text_block(lines)
    if text_block:
        parts.append(text_block)

    for table in tables or []:
        parts.append(_table_commands(table))

    return "\n".join(parts).encode("latin-1")


def _stream_object(stream: bytes) -> bytes:
    """Wrap raw stream bytes as a PDF stream object."""

    return (
        f"<< /Length {len(stream)} >>\n".encode("ascii")
        + b"stream\n"
        + stream
        + b"\nendstream\n"
    )


def _regular_object(body: str) -> bytes:
    """Wrap a plain dictionary/string as a PDF indirect object body."""

    return body.encode("ascii") + b"\n"


def _build_pdf_bytes(page_streams: Sequence[bytes]) -> bytes:
    """Construct a minimal PDF file with the provided page streams."""

    # Object ids: 1 = Catalog, 2 = Pages, 3 = Font, then pairs of (content, page)
    objects: dict[int, bytes] = {}

    catalog_id = 1
    pages_id = 2
    font_id = 3

    objects[font_id] = _regular_object("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    page_ids: List[int] = []
    next_id = 4
    for stream in page_streams:
        content_id = next_id
        page_id = next_id + 1
        next_id += 2

        objects[content_id] = _stream_object(stream)
        page_dict = (
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
        )
        objects[page_id] = _regular_object(page_dict)
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    pages_dict = f"<< /Type /Pages /Count {len(page_ids)} /Kids [ {kids} ] >>"
    objects[pages_id] = _regular_object(pages_dict)
    objects[catalog_id] = _regular_object(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")

    # Assemble file with xref table
    ordered_ids = sorted(objects.keys())
    offsets: dict[int, int] = {}

    content = bytearray()
    content.extend(b"%PDF-1.4\n")
    for obj_id in ordered_ids:
        offsets[obj_id] = len(content)
        content.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        content.extend(objects[obj_id])
        content.extend(b"endobj\n")

    xref_start = len(content)
    content.extend(f"xref\n0 {max(ordered_ids) + 1}\n".encode("ascii"))
    content.extend(b"0000000000 65535 f \n")
    for obj_id in range(1, max(ordered_ids) + 1):
        offset = offsets[obj_id]
        content.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    trailer = f"<< /Size {max(ordered_ids) + 1} /Root {catalog_id} 0 R >>"
    content.extend(f"trailer\n{trailer}\nstartxref\n{xref_start}\n%%EOF".encode("ascii"))
    return bytes(content)


def write_pdf(path: Path, pages: Sequence[Tuple[Sequence[str], Iterable[TableDef] | None]]) -> Path:
    """Write a deterministic PDF with the given pages (lines + tables)."""

    streams = [_page_stream(lines, tables) for lines, tables in pages]
    pdf_bytes = _build_pdf_bytes(streams)
    path.write_bytes(pdf_bytes)
    return path


def build_pipeline_fixture_pdf(path: Path) -> Path:
    """Create a two-page PDF covering headings, tables, and footnotes."""

    # Page 1: section headings with trailing footnotes
    page1_lines = [
        "Demo Header",
        "1 Excellence",
        "Project overview with ref 1",
        "1.1 Objectives and ambition",
        "1.1.1 Technical approach",
        "Objective statement continues 2",
        "1 This is the first footnote.",
        "2 Another supporting note.",
    ]

    # Page 2: section 3.1 with table captions and WP-style content
    wp_table = TableDef(
        x0=60,
        y0=610,
        col_widths=[90, 160, 110, 90],
        row_height=22,
        rows=[
            ["WP#", "Work package title", "Lead beneficiary", "Start month"],
            ["WP1", "Core Platform", "Org1", "1"],
            ["WP2", "Data Layer", "Org2", "7"],
        ],
    )
    deliverables_table = TableDef(
        x0=330,
        y0=430,
        col_widths=[80, 80, 80],
        row_height=26,
        rows=[
            ["No", "Title", "Month"],
            ["D1.1", "Management Plan", "3"],
            ["D1.2", "Data Plan", "6"],
        ],
    )
    page2_lines = [
        "Demo Header",
        "3 Quality and efficiency of the implementation",
        "3.1 Work plan and resources",
        "Table 3.1a List of work packages",
        "WP overview row for list rendering",
        "Table 3.1b Work package description",
        "Work package number 1",
        "Work package title: Core Platform",
        "Objectives: Build platform.",
        "Table 3.1c List of deliverables",
    ]

    return write_pdf(path, [(page1_lines, None), (page2_lines, [wp_table, deliverables_table])])


def build_table_orientation_pdf(path: Path) -> Path:
    """Create a PDF with portrait and landscape tables for orientation checks."""

    portrait_table = TableDef(
        x0=60,
        y0=650,
        col_widths=[80, 90],
        row_height=38,
        rows=[
            ["Header A", "Header B"],
            ["R1C1", "R1C2"],
            ["R2C1", "R2C2"],
            ["R3C1", "R3C2"],
        ],
    )
    landscape_table = TableDef(
        x0=320,
        y0=500,
        col_widths=[140, 140, 140],
        row_height=22,
        rows=[
            ["WP#", "Lead beneficiary", "End month"],
            ["WP1", "Org1", "6"],
            ["WP2", "Org2", "12"],
        ],
    )

    lines = ["Table orientation fixtures"]
    return write_pdf(path, [(lines, [portrait_table, landscape_table])])
