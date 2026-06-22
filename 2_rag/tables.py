"""Low-level PDF table extraction utilities."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import pdfplumber

from exceptions import TableExtractionError, PDFReadError, handle_pdf_error
from logging_setup import get_logger


@dataclass
class RectTable:
    """Represents a rectangular table extracted from the PDF geometry."""

    page_num: int
    rows: List[List[str]]
    bbox: Optional[Tuple[float, float, float, float]] = None
    orientation: str = "unknown"

    def is_empty(self) -> bool:
        """Return True if the table has no meaningful cells."""

        if not self.rows:
            return True
        return not any(any(cell.strip() for cell in row) for row in self.rows)


def _clean_row(row: Sequence[Optional[str]]) -> List[str]:
    """Normalize a raw pdfplumber row into stripped cell strings."""

    cleaned: List[str] = []
    for cell in row:
        if cell is None:
            cleaned.append("")
        else:
            cleaned.append(" ".join(cell.split()))
    return cleaned


def _infer_orientation(
    bbox: Optional[Tuple[float, float, float, float]],
    page_width: float,
    page_height: float,
    rotation: int = 0,
) -> str:
    """Guess table orientation (portrait vs landscape) using bbox and page dimensions."""

    if not bbox or not page_width or not page_height:
        return "unknown"

    x0, y0, x1, y1 = bbox
    width = max(x1 - x0, 1e-6)
    height = max(y1 - y0, 1e-6)
    table_ratio = width / height
    page_ratio = page_width / page_height

    page_is_landscape = page_ratio >= 1.1 or rotation in (90, 270)
    table_is_landscape = table_ratio >= 1.2

    if table_is_landscape and not page_is_landscape:
        return "landscape"
    if page_is_landscape and table_ratio >= 0.9:
        return "landscape"
    if table_ratio <= 0.8 and page_is_landscape:
        return "portrait"
    return "portrait"


@handle_pdf_error
def extract_tables(pdf_path: Path) -> List[RectTable]:
    """Extract all rectangular tables from the PDF using pdfplumber.
    
    Args:
        pdf_path: Path to the PDF file to process.
        
    Returns:
        List of extracted rectangular tables.
        
    Raises:
        PDFReadError: If the PDF cannot be opened.
        TableExtractionError: If table extraction fails.
    """
    logger = get_logger(__name__)
    tables: List[RectTable] = []

    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            for page_idx, page in enumerate(pdf.pages, start=1):
                page_tables = []
                
                # Primary method: find_tables
                try:
                    table_objs = page.find_tables()
                    logger.debug(f"Found {len(table_objs)} table objects on page {page_idx}")
                except Exception as e:
                    logger.warning(f"find_tables failed on page {page_idx}: {e}")
                    table_objs = []

                for table in table_objs:
                    try:
                        extracted = table.extract()
                        if not extracted:
                            continue
                        cleaned_rows = [_clean_row(row) for row in extracted if row]
                        orientation = _infer_orientation(table.bbox, page.width, page.height, rotation=page.rotation or 0)
                        rect_table = RectTable(page_num=page_idx, rows=cleaned_rows, bbox=table.bbox, orientation=orientation)
                        if not rect_table.is_empty():
                            page_tables.append(rect_table)
                    except Exception as e:
                        logger.warning(f"Failed to extract table on page {page_idx}: {e}")
                        continue

                # Fallback: use extract_tables when find_tables fails to detect geometry.
                if not table_objs:
                    try:
                        raw_tables = page.extract_tables()
                        logger.debug(f"Fallback extraction found {len(raw_tables)} tables on page {page_idx}")
                    except Exception as e:
                        logger.warning(f"extract_tables fallback failed on page {page_idx}: {e}")
                        raw_tables = []
                        
                    for raw in raw_tables:
                        if not raw:
                            continue
                        try:
                            cleaned_rows = [_clean_row(row) for row in raw if row]
                            # pdfplumber extract_tables does not return bbox; orientation unknown.
                            rect_table = RectTable(page_num=page_idx, rows=cleaned_rows)
                            if not rect_table.is_empty():
                                page_tables.append(rect_table)
                        except Exception as e:
                            logger.warning(f"Failed to process fallback table on page {page_idx}: {e}")
                            continue
                
                tables.extend(page_tables)
                logger.debug(f"Page {page_idx}: extracted {len(page_tables)} valid tables")

    except Exception as e:
        if isinstance(e, (PDFReadError, TableExtractionError)):
            raise  # Re-raise our custom exceptions
        raise TableExtractionError(f"Table extraction failed: {e}", pdf_path=pdf_path) from e

    logger.info(f"Extracted {len(tables)} tables total from {pdf_path}")
    return tables
