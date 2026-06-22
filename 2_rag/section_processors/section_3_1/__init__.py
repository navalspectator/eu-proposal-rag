"""Section 3.1 table detection façade."""

from .types import TABLE_CAPTION_RE, TABLE_DEFS, TABLE_LABEL_REGEX, TableContent, TableLocation
from .detect import collect_section_3_1_tables, detect_3_1_tables, find_section_span
from .summarize import summarize_section_3_1

__all__ = [
    "TABLE_DEFS",
    "TABLE_LABEL_REGEX",
    "TABLE_CAPTION_RE",
    "TableContent",
    "TableLocation",
    "collect_section_3_1_tables",
    "detect_3_1_tables",
    "find_section_span",
    "summarize_section_3_1",
]
