"""Markdown rendering utilities for sections and tables."""

from typing import Dict, List, Optional, Sequence, TYPE_CHECKING
import re

from sections import Section, TableCaption

if TYPE_CHECKING:
    from section_processors.section_3_1 import TableContent


def _sanitize_markdown_line(line: str) -> str:
    stripped = line.lstrip()
    if stripped.startswith("#"):
        leading = line[: len(line) - len(stripped)]
        return f"{leading}\\{stripped}"
    return line


def _render_table_generic(lines: Sequence[str]) -> Optional[List[str]]:
    """Render arbitrary table lines into Markdown pipes if column structure is detectable."""

    rows: List[List[str]] = []
    max_cols = 0

    for raw in lines:
        line = raw.strip()
        if not line:
            continue

        # Escape leading hashes in cells to prevent markdown heading interpretation
        if line.startswith("#") and "|" not in line:
            # If it's a single line starting with #, don't treat as table
            # This preserves the escaped hash behavior for non-table content
            return None

        if "|" in line:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
        elif "\t" in line:
            cells = [cell.strip() for cell in line.split("\t") if cell.strip()]
        else:
            # Try splitting on 2+ spaces (most common for tabular data)
            cells = [cell.strip() for cell in re.split(r"\s{2,}", line) if cell.strip()]
            # Only accept if we have multiple columns from multi-space splitting
            if len(cells) < 2:
                # No explicit markers and no multi-space columns - reject
                return None

        if not cells:
            continue

        max_cols = max(max_cols, len(cells))
        rows.append(cells)

    if not rows or max_cols < 2:
        return None

    normalized: List[List[str]] = []
    for row in rows:
        padded = row + [""] * (max_cols - len(row))
        normalized.append([cell.strip() for cell in padded])

    md_lines: List[str] = []
    md_lines.append("| " + " | ".join(normalized[0]) + " |")
    md_lines.append("| " + " | ".join(["---"] * max_cols) + " |")
    for row in normalized[1:]:
        md_lines.append("| " + " | ".join(row) + " |")

    return md_lines


def _append_table_markdown(output: List[str], table_content: "TableContent") -> None:
    """Append Markdown representation of a table (with optional WP blocks).
    
    Pipeline-wide table markdown writing: All tables attempt generic markdown
    rendering first. WP blocks maintain their dedicated parsing/extraction logic
    but use the same rendering function for consistency.
    """

    label = table_content.location.label
    allow_heading = label == "3.1b"

    # For WP blocks, process each block individually with simple heading logic
    if table_content.wp_blocks:
        for block in table_content.wp_blocks:
            # Simple approach: use first non-empty line as heading, format as WP{number} {title}
            # Skip common metadata lines that shouldn't be headings
            skip_patterns = [
                r"^work\s+package\s+(?:number|no)",
                r"^wp\s+no",
                r"^objectives?:",
                r"^description\s+of\s+work",
            ]
            
            heading = None
            heading_idx = None
            
            for idx, line in enumerate(block.lines):
                line_stripped = line.strip()
                if not line_stripped:
                    continue
                
                # Skip if it matches metadata patterns
                if any(re.match(pattern, line_stripped, re.IGNORECASE) for pattern in skip_patterns):
                    continue
                
                # Use this line as heading - extract title part if it contains "WP title" or similar
                # Otherwise use the whole line
                title_match = re.search(r"(?:wp\s+title|work\s+package\s+title)\s*:?\s*(.+)$", line_stripped, re.IGNORECASE)
                if title_match:
                    heading = f"WP{block.wp_no} {title_match.group(1).strip()}"
                else:
                    # Use the line as-is, but prefix with WP number
                    heading = f"WP{block.wp_no} {line_stripped}"
                
                heading_idx = idx
                break
            
            if heading and allow_heading:
                output.append(f"#### {heading}")
            
            # Remove heading line from body if we found one
            body_lines = list(block.lines)
            if heading_idx is not None and heading_idx < len(body_lines):
                body_lines.pop(heading_idx)

            # Always attempt generic table rendering first (pipeline-wide approach)
            md_table_block = _render_table_generic(body_lines)
            if md_table_block:
                output.extend(md_table_block)
            else:
                # Fallback to sanitized text only if table structure isn't detectable
                block_body_lines = [
                    _sanitize_markdown_line(line) 
                    for line in body_lines 
                    if line.strip()
                ]
                if block_body_lines:
                    output.append("\n".join(block_body_lines))
            output.append("")
        return

    # For non-WP tables, always attempt generic markdown rendering first
    md_table = _render_table_generic(table_content.lines)
    if md_table:
        output.extend(md_table)
        output.append("")
        return

    # Fallback for non-tabular content (preserve existing behavior)
    # If first line starts with #, sanitize it to escape the hash
    first_line = next((line.strip() for line in table_content.lines if line.strip()), None)
    if first_line:
        if first_line.startswith("#") and allow_heading:
            output.append(_sanitize_markdown_line(first_line))
        elif allow_heading:
            output.append(f"#### {first_line}")
        else:
            output.append(_sanitize_markdown_line(first_line))
    body_lines = [_sanitize_markdown_line(line) for line in table_content.lines[1:] if line.strip()]
    if body_lines:
        output.append("\n".join(body_lines))
    output.append("")


def _render_section_heading(section: Section) -> str:
    """Render the main heading for a section."""
    hashes = "#" * section.level
    if section.number == "0":
        return f"{hashes} {section.title}".strip()
    else:
        return f"{hashes} {section.number} {section.title}".strip()


def _render_section_content_with_level3(section: Section, lines: List[str]) -> None:
    """Render section content that includes level-3 headings."""
    child_hashes = "#" * (section.level + 1)
    heading_map = {h.number: h for h in section.level3_headings}
    buffer: List[str] = []
    
    for ln in section.lines:
        stripped = ln.strip()
        matched = next((num for num in heading_map if stripped.startswith(num)), None)
        if matched:
            if buffer:
                body_block = "\n".join(buffer).strip()
                if body_block:
                    lines.append(body_block)
                buffer = []
            h = heading_map[matched]
            lines.append(f"{child_hashes} {h.number} {h.title}".strip())
            continue
        buffer.append(ln)
    
    if buffer:
        body_block = "\n".join(buffer).strip()
        if body_block:
            lines.append(body_block)


def _render_level3_headings_only(section: Section, lines: List[str]) -> None:
    """Render only the level-3 headings without content."""
    child_hashes = "#" * (section.level + 1)
    for heading in sorted(section.level3_headings, key=lambda h: h.line_index):
        lines.append(f"{child_hashes} {heading.number} {heading.title}".strip())


def _prepare_section_tables(
    section: Section, 
    table_contents: Optional[Dict[str, "TableContent"]], 
    table_defs: Dict[str, str]
) -> List[TableCaption]:
    """Prepare and sort section tables, adding missing ones when content exists."""
    section_tables: List[TableCaption] = list(section.tables)
    seen_labels = {t.label for t in section_tables}
    
    # Add missing tables from table_contents for section 3.1
    if section.number == "3.1" and table_contents:
        order_map = {label: idx for idx, label in enumerate(table_defs.keys(), start=1)}
        
        for label, content in sorted(
            table_contents.items(),
            key=lambda item: (
                order_map.get(item[0], 999),
                item[1].location.caption_idx is None,
                item[1].location.caption_idx if item[1].location.caption_idx is not None else float("inf"),
            ),
        ):
            if label not in seen_labels:
                table_title = table_defs.get(label, label)
                # Skip tables with empty titles
                if table_title and table_title.strip():
                    section_tables.append(
                        TableCaption(label=label, title=table_title, source_line="")
                    )
                    seen_labels.add(label)
    
    # Fallback: Add expected tables (3.1a-3.1f) from table_defs only when we have content
    if section.number == "3.1" and table_defs and table_contents:
        for label, title in table_defs.items():
            if (
                label not in seen_labels 
                and title 
                and title.strip() 
                and label in table_contents
            ):
                section_tables.append(
                    TableCaption(label=label, title=title, source_line="")
                )
    
    # Sort tables for section 3.1
    if section.number == "3.1":
        order_map = {label: idx for idx, label in enumerate(table_defs.keys(), start=1)}
        section_tables = sorted(
            section_tables, key=lambda t: (order_map.get(t.label, 999), section_tables.index(t))
        )
    
    return section_tables


def _render_section_tables(
    section: Section, 
    section_tables: List[TableCaption], 
    table_contents: Optional[Dict[str, "TableContent"]], 
    lines: List[str]
) -> None:
    """Render all tables for a section."""
    for table in section_tables:
        table_hashes = "#" * (section.level + 1)
        table_heading = f"{table_hashes} Table {table.label} {table.title}".strip()
        lines.append(table_heading)
        if table_contents and table.label in table_contents:
            _append_table_markdown(lines, table_contents[table.label])


def render_markdown(
    sections: Sequence[Section],
    table_contents: Optional[Dict[str, "TableContent"]] = None,
    *,
    table_defs: Optional[Dict[str, str]] = None,
    include_section_content: bool = False,
) -> str:
    """Render sections as Markdown while optionally omitting body content.
    
    Args:
        sections: Sequence of Section objects to render.
        table_contents: Optional dictionary of table contents.
        table_defs: Optional dictionary mapping table labels to titles.
        include_section_content: Whether to include section body content.
        
    Returns:
        Rendered Markdown string.
    """
    table_defs = table_defs or {}
    lines: List[str] = []
    
    for section in sections:
        # Render section heading
        lines.append(_render_section_heading(section))

        # Render section content if requested
        if include_section_content and section.lines:
            if section.level3_headings:
                _render_section_content_with_level3(section, lines)
            else:
                # For section 0, try to render as table if it looks tabular
                if section.number == "0":
                    md_table = _render_table_generic(section.lines)
                    if md_table:
                        lines.extend(md_table)
                    else:
                        # Fallback to plain text if table detection fails
                        body = "\n".join(section.lines).strip()
                        if body:
                            lines.append(body)
                else:
                    body = "\n".join(section.lines).strip()
                    if body:
                        lines.append(body)
        elif section.level3_headings:
            _render_level3_headings_only(section, lines)

        # Prepare and render tables
        section_tables = _prepare_section_tables(section, table_contents, table_defs)
        _render_section_tables(section, section_tables, table_contents, lines)

        lines.append("")

    return "\n".join(lines).strip() + "\n"


def render_tables_only(
    table_contents: Dict[str, "TableContent"],
    *,
    table_defs: Optional[Dict[str, str]] = None,
    section_heading: str = "3.1 Work plan and resources",
) -> str:
    """Render only Table 3.1 content without heading parsing."""

    table_defs = table_defs or {}
    order_map = {label: idx for idx, label in enumerate(table_defs.keys(), start=1)}
    lines: list[str] = [f"# {section_heading}"]

    def _sort_key(item):
        loc = item[1].location
        return (
            order_map.get(item[0], 999),
            loc.caption_idx is None,
            loc.caption_idx if loc.caption_idx is not None else float("inf"),
        )

    for label, content in sorted(table_contents.items(), key=_sort_key):
        title = table_defs.get(label, label)
        lines.append(f"## Table {label} {title}".strip())
        _append_table_markdown(lines, content)

    return "\n".join(lines).strip() + "\n"


def render_front_matter(metadata: "ProposalMetadata") -> str:
    """Deprecated: use metadata_config.render_front_matter instead."""
    from metadata_config import render_front_matter as _render_front_matter  # Local import to avoid cycles
    return _render_front_matter(metadata)
