"""Markdown post-processing utilities.

This module incrementally normalizes extracted Markdown. Over time, new
cleanup routines can be added as recurring issues are discovered. For now it
removes pagination footers and call-topic headers that leak from the PDF.
"""

from __future__ import annotations

import re
from utils import RegexPatterns, is_noise_line

# Use consolidated regex patterns
PAGE_FOOTER_RE = RegexPatterns.PAGE_FOOTER
CALL_TOPIC_HEADER_RE = RegexPatterns.CALL_TOPIC_HEADER
EU_GRANTS_HEADER_RE = RegexPatterns.EU_GRANTS_HEADER
REF_ARES_RE = RegexPatterns.REF_ARES
TAGGED_NOTICE_RE = RegexPatterns.TAGGED_NOTICE
EUROPEAN_CITY_RE = RegexPatterns.EUROPEAN_CITY
NUMERIC_SECTION_HEADING_RE = RegexPatterns.NUMERIC_SECTION_HEADING


def _is_noise_line(line: str) -> bool:
    """Determine if a line contains mostly noise/gibberish."""
    return is_noise_line(line)


def _normalized_heading_label(line: str) -> str | None:
    """Return a simplified label for heading-like lines used for deduplication."""

    stripped = line.strip()
    if not stripped:
        return None
    if stripped.startswith("#"):
        return stripped.lstrip("# ").strip().lower()
    if stripped.lower().startswith("list of participants"):
        return "list of participants"
    return None


def clean_markdown(markdown: str) -> str:
    """Return Markdown stripped of known boilerplate artifacts."""

    cleaned = PAGE_FOOTER_RE.sub("", markdown)
    cleaned = CALL_TOPIC_HEADER_RE.sub("", cleaned)
    cleaned = EU_GRANTS_HEADER_RE.sub("", cleaned)
    cleaned = TAGGED_NOTICE_RE.sub("", cleaned)
    cleaned = EUROPEAN_CITY_RE.sub("", cleaned)
    cleaned = re.sub(r"HORIZON-[A-Z0-9-]+", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(REF_ARES_RE, "", cleaned)

    cleaned_lines = []
    previous_label: str | None = None
    for raw_line in cleaned.splitlines():
        line = raw_line.rstrip()
        if _is_noise_line(line):
            continue

        # Promote numeric section identifiers that lost heading markers during extraction.
        if not line.lstrip().startswith("#") and "|" not in line:
            match = NUMERIC_SECTION_HEADING_RE.match(line)
            if match:
                number, title = match.groups()
                line = f"### {number} {title}"

        if not line.strip():
            cleaned_lines.append("")
            # Don't reset previous_label on blank lines - they might separate duplicates
            continue

        label = _normalized_heading_label(line)
        # Skip duplicate headings/labels if they're the same and no meaningful content between
        if label and label == previous_label:
            # Check if there's any meaningful content (non-empty, non-heading) since last label
            # Look at recent non-empty lines (excluding the current line and blank lines)
            recent_non_empty = [line for line in cleaned_lines[-10:] if line.strip()]
            has_meaningful_content = any(
                not recent_line.strip().startswith("#") and
                _normalized_heading_label(recent_line) is None  # Not a heading/label
                for recent_line in recent_non_empty
            )
            # If no meaningful content between duplicates, skip this duplicate
            # This handles cases where metadata was removed, leaving only the duplicate heading
            if not has_meaningful_content:
                continue

        cleaned_lines.append(line)
        previous_label = label

    cleaned = "\n".join(cleaned_lines)
    # Collapse excessive spaces/tabs but preserve intentional blank lines between paragraphs.
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    # Remove blank lines immediately after headings when followed by non-heading content
    # This handles cases where metadata removal leaves blank lines between heading and content
    cleaned = re.sub(r"(^#+[^\n]+)\n\n([^#\n|])", r"\1\n\2", cleaned, flags=re.MULTILINE)
    # Remove leading blank lines but preserve content
    cleaned = cleaned.lstrip("\n")
    # Ensure single newline at end
    if cleaned and not cleaned.endswith("\n"):
        cleaned = cleaned + "\n"
    return cleaned
