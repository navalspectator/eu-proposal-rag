"""Work package (Table 3.1b) detection façade."""

from .types import (
    WorkPackageBlock,
    WorkPackageDetection,
)
from .detection import detect_work_package_header
from .blocks import build_wp_content_from_rect, extract_work_package_blocks, wp_tables_from_rect

__all__ = [
    "WorkPackageBlock",
    "WorkPackageDetection",
    "detect_work_package_header",
    "extract_work_package_blocks",
    "wp_tables_from_rect",
    "build_wp_content_from_rect",
]
