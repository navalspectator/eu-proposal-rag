"""PDF input utilities: read pages, de-duplicate headers/footers, flatten."""

import re
from collections import Counter
from pathlib import Path
from typing import List, Tuple

import pdfplumber

from config import COMMON_LINE_THRESHOLD
from exceptions import PDFReadError, PDFCorruptedError, handle_pdf_error
from utils import RegexPatterns, clean_text_line

# Backward compatibility - expose commonly used patterns
FOOTNOTE_RE = RegexPatterns.FOOTNOTE
URL_RE = RegexPatterns.URL
PAGE_COUNTER_RE = RegexPatterns.PAGE_COUNTER
INLINE_PAGE_COUNTER_RE = RegexPatterns.INLINE_PAGE_COUNTER
HEADING_REGEX = RegexPatterns.HEADING
LEVEL3_HEADING_AT_START_RE = re.compile(
    r"^\s*[12]\.[0-9A-Za-z]+\.[0-9A-Za-z]+(?!\.[0-9A-Za-z])(?:\s*[\)\.\:\-–,;])?"
)


def _clean_line(line: str) -> str:
    """Strip inline page counter artifacts if present."""
    return clean_text_line(line)


def _split_trailing_footnotes(lines: List[str]) -> Tuple[List[str], List[str]]:
    """Separate trailing footnote/link blocks at the end of a page."""

    if not lines:
        return lines, []

    candidates = []
    for line in reversed(lines):
        stripped = line.strip()
        if not stripped:
            candidates.append(line)
            continue
        if FOOTNOTE_RE.match(stripped) or URL_RE.match(stripped) or PAGE_COUNTER_RE.search(stripped):
            candidates.append(line)
            continue
        break

    block_len = len(candidates)
    # Only treat as footnote block if we have a meaningful tail (e.g., 2+ lines) and it's a small portion of the page.
    if block_len >= 2 and block_len <= max(12, int(len(lines) * 0.5)):
        return lines[: len(lines) - block_len], list(reversed(candidates))
    return lines, []


def _parse_footnotes(foot_lines: List[str]) -> List[Tuple[str, str]]:
    """Parse footnote lines into (number, text) tuples."""

    notes: List[Tuple[str, str]] = []
    current_num: str | None = None
    current_lines: List[str] = []

    for line in foot_lines:
        stripped = line.strip()
        m = FOOTNOTE_RE.match(stripped)
        if m:
            # flush previous
            if current_num is not None and current_lines:
                notes.append((current_num, " ".join(current_lines).strip()))
            current_num = m.group(0).strip().rstrip(").")
            current_lines = [stripped[m.end() :].strip()]
            continue

        if URL_RE.match(stripped) and current_num is not None:
            current_lines.append(stripped)
            continue

        if current_num is not None:
            current_lines.append(stripped)

    if current_num is not None and current_lines:
        notes.append((current_num, " ".join(current_lines).strip()))

    return notes


def _inline_footnotes(body_lines: List[str], notes: List[Tuple[str, str]]) -> List[str]:
    """Inline footnotes near their first numeric citation; append unmatched at end."""

    if not notes:
        return body_lines

    updated = list(body_lines)
    used: set[str] = set()

    for num, text in notes:
        pattern = re.compile(rf"(?<!\d)({re.escape(num)})(?!\d)")
        inserted = False
        for idx, line in enumerate(updated):
            if pattern.search(line):
                updated[idx] = f"{line} (fn{num}: {text})"
                used.add(num)
                inserted = True
                break
        if not inserted:
            updated.append(f"[fn{num}] {text}")

    return updated


@handle_pdf_error
def extract_raw_lines(pdf_path: Path) -> List[List[str]]:
    """Read each PDF page and split into normalized text lines.
    
    Args:
        pdf_path: Path to the PDF file to process.
        
    Returns:
        List of pages, where each page is a list of text lines.
        
    Raises:
        PDFReadError: If the PDF cannot be opened or read.
        PDFCorruptedError: If the PDF appears to be corrupted.
    """
    if not pdf_path.exists():
        raise PDFReadError(f"PDF file does not exist: {pdf_path}", pdf_path=pdf_path)
    
    if not pdf_path.is_file():
        raise PDFReadError(f"Path is not a file: {pdf_path}", pdf_path=pdf_path)
    
    pages_lines: List[List[str]] = []
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            if not pdf.pages:
                raise PDFCorruptedError("PDF contains no pages", pdf_path=pdf_path)
                
            for page_num, page in enumerate(pdf.pages):
                try:
                    text = page.extract_text() or ""
                except Exception as e:
                    raise PDFCorruptedError(f"Failed to extract text from page {page_num + 1}: {e}", 
                                          pdf_path=pdf_path, page_num=page_num) from e
                
                lines = []
                for raw in text.splitlines():
                    if not raw.strip():
                        continue
                    cleaned = _clean_line(" ".join(raw.split()))
                    if cleaned.strip():
                        lines.append(cleaned)
                
                # Join lines that appear to be sentence continuations
                # This helps preserve sentences that were split across lines in the PDF
                joined_lines = []
                for line in lines:
                    stripped = line.strip()
                    if not stripped:
                        if joined_lines:  # Preserve blank lines between paragraphs
                            joined_lines.append("")
                        continue
                    
                    # Skip if this is clearly a new sentence/paragraph (starts with uppercase after heading markers)
                    is_new_sentence = (
                        stripped[0].isupper() or
                        any(stripped.startswith(marker) for marker in ['#', 'Table', 'Figure', 'Objective', 'KER', 'WP']) or
                        FOOTNOTE_RE.match(stripped) or
                        HEADING_REGEX.match(stripped) or
                        LEVEL3_HEADING_AT_START_RE.match(stripped)
                    )
                    
                    # Check if this line looks like a continuation of the previous line
                    # (starts with lowercase and previous line doesn't end with sentence-ending punctuation)
                    if (joined_lines and 
                        not is_new_sentence and
                        not stripped[0].isupper() and
                        len(joined_lines[-1].strip()) > 0 and
                        not joined_lines[-1].rstrip().endswith(('.', '!', '?', ':', ';'))):
                        # Join with previous line (sentence continuation)
                        joined_lines[-1] = f"{joined_lines[-1]} {stripped}"
                    else:
                        joined_lines.append(line)
                
                body, foot = _split_trailing_footnotes(joined_lines)
                notes = _parse_footnotes(foot)
                lines = _inline_footnotes(body, notes)
                pages_lines.append(lines)
                
    except pdfplumber.utils.PDFSyntaxError as e:
        raise PDFCorruptedError(f"PDF syntax error: {e}", pdf_path=pdf_path) from e
    except Exception as e:
        if isinstance(e, (PDFReadError, PDFCorruptedError)):
            raise  # Re-raise our custom exceptions
        raise PDFReadError(f"Failed to process PDF: {e}", pdf_path=pdf_path) from e
    
    return pages_lines


def compute_common_lines(pages_lines: List[List[str]], threshold: float = COMMON_LINE_THRESHOLD) -> set:
    # Identify header/footer lines that repeat across pages above the threshold.
    counts = Counter()
    num_pages = len(pages_lines)

    for lines in pages_lines:
        for line in set(lines):
            counts[line] += 1

    return {line for line, count in counts.items() if num_pages > 0 and (count / num_pages) >= threshold}


def flatten_lines(pages_lines: List[List[str]], common: set) -> List[str]:
    # Flatten pages into one list while dropping common header/footer lines.
    out: List[str] = []
    for lines in pages_lines:
        for line in lines:
            if line not in common:
                out.append(line)
    return out
