"""Types and constants for section 3.1 table detection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from config import TABLE_3_1_CAPTION_RE
from .wp_detector import WorkPackageBlock

TABLE_DEFS: Dict[str, str] = {
    "3.1a": "List of work packages",
    "3.1b": "Work package description",
    "3.1c": "List of deliverables",
    "3.1d": "List of milestones",
    "3.1e": "Critical risks for implementation",
    "3.1f": "Summary of staff effort",
    "3.1g": "",
    "3.1h": "",
    "3.1i": "",
    "3.1j": "",
}

TABLE_LABEL_REGEX = re.compile(r"tables?\s*3[.\s-]?1\s*([a-j])[:\s\-–]?\b", re.IGNORECASE)
TABLE_CAPTION_RE = TABLE_3_1_CAPTION_RE


@dataclass
class TableLocation:
    """Represents a detected table in section 3.1."""

    label: str
    caption_idx: Optional[int]
    start_idx: Optional[int]
    end_idx: Optional[int]


@dataclass
class TableContent:
    """Holds extracted lines (and optional WP blocks) for a table."""

    location: TableLocation
    lines: List[str]
    wp_blocks: Optional[List[WorkPackageBlock]] = None
