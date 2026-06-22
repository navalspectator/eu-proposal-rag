"""Heading and tag parsing for PDF text lines."""

import re
from collections import OrderedDict
from pathlib import Path
from typing import Dict, List, Optional, Pattern

from config import DEFAULT_RAW_DIR_H2020, DEFAULT_RAW_DIR_HORIZON_EUROPE
from data_structures import Section, TableCaption
from utils import RegexPatterns, normalize_text

# Backward compatibility - expose commonly used patterns
HEADING_REGEX = RegexPatterns.HEADING
TAG_REGEX = RegexPatterns.TAG


# Section definitions for different EU funding programs
# Horizon Europe (current structure)
HORIZON_EUROPE_SECTIONS = {
    "0": {"canonical_title": "List of participants", "tags": ["#@APP-FORM-HERIAIA@#"], "level": 1},
    "1": {"canonical_title": "Excellence", "tags": ["#@REL-EVA-RE@#"], "level": 1},
    "1.1": {"canonical_title": "Objectives and ambition", "tags": ["#@PRJ-OBJ-PO@#"], "level": 2},
    "1.2": {"canonical_title": "Methodology", "tags": ["#@CON-MET-CM@#", "#@COM-PLE-CP@#"], "level": 2},
    "2": {"canonical_title": "Impact", "tags": ["#@IMP-ACT-IA@#"], "level": 1},
    "2.1": {"canonical_title": "Project's pathways towards impact", "tags": [], "level": 2},
    "2.2": {
        "canonical_title": "Measures to maximise impact - Dissemination, exploitation, and communication",
        "tags": ["#@COM-DIS-VIS-CDV@#"],
        "level": 2,
    },
    "2.3": {"canonical_title": "Summary", "tags": [], "level": 2},
    "3": {"canonical_title": "Quality and efficiency of the implementation", "tags": ["#@QUA-LIT-QL@#"], "level": 1},
    "3.1": {"canonical_title": "Work plan and resources", "tags": ["#@WRK-PLA-WP@#"], "level": 2},
    "3.2": {
        "canonical_title": "Capacity of participants and consortium as a whole",
        "tags": ["#@CON-SOR-CS@#", "#@PRJ-MGT-PM@#"],
        "level": 2,
    },
}

# Horizon 2020 (older structure)
HORIZON_2020_SECTIONS = {
    "0": {"canonical_title": "List of participants", "tags": ["#@APP-FORM-HERIAIA@#"], "level": 1},
    "1": {"canonical_title": "Excellence", "tags": ["#@REL-EVA-RE@#"], "level": 1},
    "1.1": {
        "canonical_title": "Objectives",
        "alternative_titles": ["Objectives and ambition"],  # For fuzzy matching with HEU
        "tags": ["#@PRJ-OBJ-PO@#"],
        "level": 2,
    },
    "1.2": {
        "canonical_title": "Relation to the work programme",
        "tags": [],
        "level": 2,
    },
    "1.3": {
        "canonical_title": "Concept and methodology",
        "alternative_titles": ["Methodology"],  # For fuzzy matching with HEU
        "tags": ["#@CON-MET-CM@#", "#@COM-PLE-CP@#"],
        "level": 2,
    },
    "1.4": {
        "canonical_title": "Ambition",
        "tags": [],
        "level": 2,
    },
    "2": {"canonical_title": "Impact", "tags": ["#@IMP-ACT-IA@#"], "level": 1},
    "2.1": {
        "canonical_title": "Expected impacts",
        "alternative_titles": ["Project's pathways towards impact", "Project's pathways to impact"],
        "tags": [],
        "level": 2,
    },
    "2.2": {
        "canonical_title": "Measures to maximise impact",
        "alternative_titles": [
            "Measures to maximise impact - Dissemination, exploitation, and communication",
            "Dissemination, exploitation, communication",
        ],
        "tags": ["#@COM-DIS-VIS-CDV@#"],
        "level": 2,
    },
    # Note: H2020 does NOT have 2.3 Summary
    "3": {
        "canonical_title": "Quality and efficiency of the implementation",
        "alternative_titles": ["Implementation"],
        "tags": ["#@QUA-LIT-QL@#"],
        "level": 1,
    },
    "3.1": {
        "canonical_title": "Work plan",
        "alternative_titles": [
            "Work plan and resources",
            "Work plan (WPs, deliverables, milestones)",
            "Work plan — Work packages, deliverables",
        ],
        "tags": ["#@WRK-PLA-WP@#"],
        "level": 2,
    },
    "3.2": {
        "canonical_title": "Management structure and procedures",
        "tags": ["#@PRJ-MGT-PM@#"],
        "level": 2,
    },
    "3.3": {
        "canonical_title": "Consortium as a whole",
        "alternative_titles": ["Capacity of participants and consortium as a whole", "Capacity of participants"],
        "tags": ["#@CON-SOR-CS@#"],
        "level": 2,
    },
    "3.4": {
        "canonical_title": "Resources to be committed",
        "tags": [],
        "level": 2,
    },
}


def _get_section_defs(program: str) -> dict:
    """Get section definitions for a specific program.
    
    Args:
        program: Program identifier ("horizon_europe" or "horizon_2020")
        
    Returns:
        Dictionary of section definitions for the program.
    """
    if program == "horizon_2020":
        return HORIZON_2020_SECTIONS
    return HORIZON_EUROPE_SECTIONS  # Default to Horizon Europe


def _detect_program_from_path(pdf_path: Path) -> str:
    """Detect program from PDF file path by checking if it's within program directories.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Program identifier: "horizon_2020" or "horizon_europe"
    """
    abs_path = pdf_path.resolve()
    
    # Check if PDF is within H2020 directory
    try:
        abs_path.relative_to(DEFAULT_RAW_DIR_H2020.resolve())
        return "horizon_2020"
    except ValueError:
        pass
    
    # Check if PDF is within Horizon Europe directory
    try:
        abs_path.relative_to(DEFAULT_RAW_DIR_HORIZON_EUROPE.resolve())
        return "horizon_europe"
    except ValueError:
        pass
    
    # Default to Horizon Europe if not found
    return "horizon_europe"


def detect_tags(line: str) -> list[str]:
    # Pull out embedded semantic tags from a single line.
    """Return all semantic tags present on the line."""

    return TAG_REGEX.findall(line)


def normalize_title(title: str) -> str:
    """Lowercase, normalize quotes, and collapse whitespace for comparisons."""
    return normalize_text(title)


def _match_title_with_alternatives(
    extracted_title: str, 
    canonical_title: str, 
    alternative_titles: Optional[List[str]] = None
) -> bool:
    """Check if extracted title matches canonical or any alternative titles.
    
    Args:
        extracted_title: Title extracted from PDF
        canonical_title: Canonical title from section definition
        alternative_titles: Optional list of alternative titles
        
    Returns:
        True if title matches (exact or fuzzy)
    """
    normalized_extracted = normalize_title(extracted_title)
    normalized_canonical = normalize_title(canonical_title)
    
    # Exact match with canonical
    if normalized_extracted == normalized_canonical:
        return True
    
    # Check alternatives
    if alternative_titles:
        for alt_title in alternative_titles:
            if normalize_title(alt_title) == normalized_extracted:
                return True
    
    return False


def parse_sections(
    lines: List[str],
    pdf_path: Optional[Path] = None,
    *,
    table_defs: Optional[Dict[str, str]] = None,
    table_label_regex: Optional[Pattern[str]] = None,
) -> List[Section]:
    """Parse lines into sections using tags first, then known numbered headings.
    
    Args:
        lines: Text lines to parse
        pdf_path: Optional path to PDF for program detection (uses folder structure)
        table_defs: Optional table definitions
        table_label_regex: Optional regex for table labels
        
    Returns:
        List of parsed Section objects
    """
    # Detect program from folder structure and get appropriate section definitions
    if pdf_path:
        program = _detect_program_from_path(pdf_path)
        SECTION_DEFS = _get_section_defs(program)
    else:
        # Fallback to default (Horizon Europe)
        SECTION_DEFS = _get_section_defs("horizon_europe")

    table_defs = table_defs or {}
    sections_map: "OrderedDict[str, Section]" = OrderedDict()
    current: Optional[Section] = None

    for line in lines:
        if table_label_regex and table_defs:
            table_match = table_label_regex.search(line)
            if table_match:
                label = f"3.1{table_match.group(1).lower()}"
                if label in table_defs:
                    table_title = table_defs[label]
                    # Skip tables with empty titles (e.g., 3.1g, 3.1h, 3.1i, 3.1j)
                    if not table_title or not table_title.strip():
                        continue
                    # Table captions (3.1a, 3.1b, etc.) should always belong to section 3.1
                    # Ensure section 3.1 exists in the sections map
                    section_3_1 = sections_map.setdefault(
                        "3.1",
                        Section("3.1", SECTION_DEFS["3.1"]["canonical_title"], SECTION_DEFS["3.1"]["level"]),
                    )
                    # Deduplicate: only add if not already present
                    if not any(t.label == label for t in section_3_1.tables):
                        table_caption = TableCaption(label, table_title, line.strip())
                        section_3_1 = section_3_1.add_table(table_caption)
                        sections_map["3.1"] = section_3_1
                        # Update current if it's pointing to section 3.1
                        # This prevents subsequent add_line() calls from overwriting the section
                        # with an older version that doesn't have the table
                        if current is not None and current.number == "3.1":
                            current = section_3_1
                    continue

        tags = detect_tags(line)
        if tags:
            matched = None
            for num, meta in SECTION_DEFS.items():
                if any(tag in meta.get("tags", []) for tag in tags):
                    matched = (num, meta)
                    break

            if matched:
                num, meta = matched
                current = sections_map.setdefault(num, Section(num, meta["canonical_title"], meta["level"]))
                continue

        # IMPORTANT: Skip level-3 headings (e.g., 1.2.1, 1.a.1, 2.1.2) BEFORE checking HEADING_REGEX
        # These will be handled by extract_level3_headings, not here
        # Check directly on the line to catch non-numeric formats like "1.a.1"
        # Use same pattern as level3_headings.py but more permissive for title (allow numbers/special chars)
        # Reject level-4 patterns like 1.2.1.4 using negative lookahead
        level3_pattern = re.compile(r"^\s*([12])\.([0-9A-Za-z]+)\.([0-9A-Za-z]+)(?!\.[0-9A-Za-z])(?:\s*[\)\.\:\-–,;])?\s+(.+)$")
        if level3_pattern.match(line.strip()):
            # This is a level-3 heading - skip it during level 1/2 parsing
            # It will be extracted separately by extract_level3_headings
            continue

        heading_match = HEADING_REGEX.match(line)
        if heading_match:
            number = heading_match.group(1)
            title = heading_match.group(2).strip()
            meta = SECTION_DEFS.get(number)
            
            if meta:
                # Try exact match first
                if normalize_title(title) == normalize_title(meta["canonical_title"]):
                    current = sections_map.setdefault(number, Section(number, meta["canonical_title"], meta["level"]))
                    continue
                
                # Try alternative titles if available
                alternative_titles = meta.get("alternative_titles", [])
                if _match_title_with_alternatives(title, meta["canonical_title"], alternative_titles):
                    current = sections_map.setdefault(number, Section(number, meta["canonical_title"], meta["level"]))
                    continue
                
                # If we have meta for this section number but title doesn't match,
                # still create the section with canonical title (heading line is detected, just title is off)
                # This ensures sections are created even if PDF formatting varies slightly
                current = sections_map.setdefault(number, Section(number, meta["canonical_title"], meta["level"]))
                continue
            else:
                # Heading number not in SECTION_DEFS - check if it's a subsection of a known section
                # e.g., 1.2.2, 1.2.3 are subsections of 1.2
                # Also handle non-standard formats like 1.a.2 (treat as subsection of 1)
                # Strategy: find the longest known section number that is a prefix of this number
                # BUT: only assign to parent if parent has already been encountered (via tag or heading)
                parent_section = None
                
                # Extract first numeric part for non-standard formats (e.g., "1" from "1.a.2")
                first_part = number.split(".")[0] if "." in number else number
                numeric_prefix = first_part[0] if first_part and first_part[0].isdigit() else None
                
                for known_num in sorted(SECTION_DEFS.keys(), key=len, reverse=True):  # Check longer matches first
                    # Standard case: number starts with known_num followed by a dot
                    if number.startswith(known_num + "."):
                        # Only use this parent if it has already been encountered
                        if known_num in sections_map:
                            parent_section = known_num
                            break
                    # Non-standard case: first numeric part matches (e.g., "1.a.2" -> "1")
                    elif numeric_prefix and known_num.startswith(numeric_prefix) and known_num == numeric_prefix:
                        # Only match if it's an exact single-digit match to avoid false positives
                        # AND the parent has already been encountered
                        if len(known_num) == 1 and known_num in sections_map:
                            parent_section = known_num
                            break
                
                if parent_section:
                    # This is a subsection - parent section already exists, set it as current
                    current = sections_map[parent_section]
                    # Add the heading line itself to the parent section
                    current = current.add_line(line)
                    sections_map[current.number] = current
                    continue
                # If parent not found or not yet encountered, skip this line
                # The level-3 heading extractor will find it from flat lines when parent is encountered
                # This prevents subsection headings from appearing as content in wrong sections
                continue

        if current is None:
            current = sections_map.setdefault(
                "0", Section("0", SECTION_DEFS["0"]["canonical_title"], SECTION_DEFS["0"]["level"])
            )
        # Immutable API: add_line returns a new Section
        current = current.add_line(line)
        sections_map[current.number] = current

    # Sort sections by their numeric order (0, 1, 1.1, 1.2, 2, 2.1, etc.)
    from utils import section_tuple
    sorted_sections = sorted(sections_map.values(), key=lambda s: section_tuple(s.number))
    return sorted_sections
