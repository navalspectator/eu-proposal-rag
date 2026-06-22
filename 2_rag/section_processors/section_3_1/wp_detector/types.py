"""Dataclasses and shared patterns for 3.1b work-package detection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from tables import RectTable

HEADER_HINTS = [
    "work package number",
    "work package title",
    "lead participant",
    "lead beneficiary",
    "start month",
    "end month",
    "pm",
]
WP_HEADER_RE = re.compile(r"\bwp\b|work package", re.IGNORECASE)
WP_ROW_RE = re.compile(r"^(?:wp\s*)?\d+\b", re.IGNORECASE)
OBJECTIVES_RE = re.compile(r"^objectives[:\s]", re.IGNORECASE)
DESCRIPTION_RE = re.compile(r"^(description of work|description)\b", re.IGNORECASE)
TASK_RE = re.compile(r"(task\s*\d+\.\d+|t\d+\.\d+)", re.IGNORECASE)
WORK_PACKAGE_NUMBER_RE = re.compile(r"work package (?:number|no)\b", re.IGNORECASE)
WORK_PACKAGE_TITLE_RE = re.compile(r"work package (?:title|name)\b", re.IGNORECASE)
WP_START_RE = re.compile(
    r"^(?:Work package (?:number|No)\s+(\d+)\b|WP\s*No\s+(\d+)\b|WP#\s*(\d+)\b)",
    re.IGNORECASE,
)
TITLE_HINT_RE = re.compile(r"(Work package title|WP title)", re.IGNORECASE)
WP_META_HINTS = re.compile(
    r"(partner\s*#|short name|pms|start month|end month|lead beneficiary|lead participant)",
    re.IGNORECASE,
)


@dataclass
class WorkPackageDetection:
    """Represents the outcome of the WP 3.1b detection pipeline."""

    stage: str
    confidence: float
    caption_idx: Optional[int] = None
    line_span: Optional[Tuple[int, int]] = None
    page_num: Optional[int] = None
    table: Optional[RectTable] = None
    tables: Optional[List[RectTable]] = None
    notes: Optional[str] = None


@dataclass
class WorkPackageBlock:
    """Represents a single work package block within Table 3.1b."""

    wp_no: int
    start_idx: int
    end_idx: int
    lines: List[str]
