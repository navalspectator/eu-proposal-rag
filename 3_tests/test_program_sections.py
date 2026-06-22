"""Unit tests for program-specific section parsing."""

import sys
from pathlib import Path

# Ensure the 2_rag modules are importable
RAG_DIR = Path(__file__).resolve().parents[1] / "2_rag"
if str(RAG_DIR) not in sys.path:
    sys.path.insert(0, str(RAG_DIR))

from sections import parse_sections, Section
from section_processors.section_3_1 import TABLE_DEFS, TABLE_LABEL_REGEX


def test_h2020_objectives_section():
    """Test that H2020 'Objectives' matches section 1.1."""
    lines = ["1.1 Objectives"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 1.1 with canonical title
    h2020_section = next((s for s in sections if s.number == "1.1"), None)
    assert h2020_section is not None, "Section 1.1 should be found"
    assert h2020_section.title == "Objectives", f"Expected 'Objectives', got '{h2020_section.title}'"


def test_h2020_concept_and_methodology_section():
    """Test that H2020 'Concept and methodology' matches section 1.3."""
    lines = ["1.3 Concept and methodology"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 1.3
    h2020_section = next((s for s in sections if s.number == "1.3"), None)
    assert h2020_section is not None, "Section 1.3 should be found"
    assert h2020_section.title == "Concept and methodology", f"Expected 'Concept and methodology', got '{h2020_section.title}'"


def test_h2020_ambition_section():
    """Test that H2020 'Ambition' matches section 1.4."""
    lines = ["1.4 Ambition"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 1.4 (H2020-specific, doesn't exist in HEU)
    h2020_section = next((s for s in sections if s.number == "1.4"), None)
    assert h2020_section is not None, "Section 1.4 should be found in H2020"
    assert h2020_section.title == "Ambition", f"Expected 'Ambition', got '{h2020_section.title}'"


def test_h2020_relation_to_work_programme():
    """Test that H2020 section 1.2 'Relation to the work programme' is detected."""
    lines = ["1.2 Relation to the work programme"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 1.2 (H2020-specific, doesn't exist in HEU)
    h2020_section = next((s for s in sections if s.number == "1.2"), None)
    assert h2020_section is not None, "Section 1.2 should be found in H2020"
    assert h2020_section.title == "Relation to the work programme"


def test_h2020_alternative_title_matching():
    """Test that H2020 alternative titles work (e.g., 'Objectives' matches 'Objectives and ambition')."""
    # Test that "Objectives" matches via alternative title
    lines = ["1.1 Objectives"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    h2020_section = next((s for s in sections if s.number == "1.1"), None)
    assert h2020_section is not None, "Section 1.1 should be found via alternative title matching"
    # The canonical title should be "Objectives" (from H2020 config)
    assert h2020_section.title == "Objectives"


def test_h2020_work_plan_section():
    """Test that H2020 'Work plan' matches section 3.1."""
    lines = ["3.1 Work plan"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    h2020_section = next((s for s in sections if s.number == "3.1"), None)
    assert h2020_section is not None, "Section 3.1 should be found"
    assert h2020_section.title == "Work plan"


def test_h2020_consortium_as_whole():
    """Test that H2020 section 3.3 'Consortium as a whole' is detected."""
    lines = ["3.3 Consortium as a whole"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 3.3 (H2020-specific, doesn't exist in HEU)
    h2020_section = next((s for s in sections if s.number == "3.3"), None)
    assert h2020_section is not None, "Section 3.3 should be found in H2020"
    assert h2020_section.title == "Consortium as a whole"


def test_h2020_resources_section():
    """Test that H2020 section 3.4 'Resources to be committed' is detected."""
    lines = ["3.4 Resources to be committed"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 3.4 (H2020-specific)
    h2020_section = next((s for s in sections if s.number == "3.4"), None)
    assert h2020_section is not None, "Section 3.4 should be found in H2020"
    assert h2020_section.title == "Resources to be committed"


def test_h2020_no_summary_section():
    """Test that H2020 does NOT have section 2.3 Summary."""
    lines = ["2.3 Summary"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should NOT find section 2.3 in H2020 (it doesn't exist)
    h2020_section = next((s for s in sections if s.number == "2.3"), None)
    assert h2020_section is None, "Section 2.3 should NOT be found in H2020 (doesn't exist)"


def test_horizon_europe_objectives_and_ambition():
    """Test that Horizon Europe 'Objectives and ambition' matches section 1.1."""
    lines = ["1.1 Objectives and ambition"]
    pdf_path = Path("1_data/raw/proposals/Horizon_Europe/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    heu_section = next((s for s in sections if s.number == "1.1"), None)
    assert heu_section is not None, "Section 1.1 should be found"
    assert heu_section.title == "Objectives and ambition"


def test_horizon_europe_summary_section():
    """Test that Horizon Europe section 2.3 'Summary' is detected."""
    lines = ["2.3 Summary"]
    pdf_path = Path("1_data/raw/proposals/Horizon_Europe/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should find section 2.3 (HEU-specific, doesn't exist in H2020)
    heu_section = next((s for s in sections if s.number == "2.3"), None)
    assert heu_section is not None, "Section 2.3 should be found in Horizon Europe"
    assert heu_section.title == "Summary"


def test_horizon_europe_no_relation_to_work_programme():
    """Test that Horizon Europe does NOT have section 1.2 'Relation to the work programme'."""
    lines = ["1.2 Relation to the work programme"]
    pdf_path = Path("1_data/raw/proposals/Horizon_Europe/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should NOT find section 1.2 with this title in HEU (it's 1.2 Methodology)
    heu_section = next((s for s in sections if s.number == "1.2"), None)
    if heu_section:
        # If found, it should be Methodology, not Relation to work programme
        assert heu_section.title == "Methodology", f"Expected 'Methodology', got '{heu_section.title}'"


def test_horizon_europe_no_section_1_3():
    """Test that Horizon Europe does NOT have section 1.3."""
    lines = ["1.3 Concept and methodology"]
    pdf_path = Path("1_data/raw/proposals/Horizon_Europe/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should NOT find section 1.3 in HEU (it doesn't exist)
    heu_section = next((s for s in sections if s.number == "1.3"), None)
    assert heu_section is None, "Section 1.3 should NOT be found in Horizon Europe (doesn't exist)"


def test_horizon_europe_no_section_1_4():
    """Test that Horizon Europe does NOT have section 1.4."""
    lines = ["1.4 Ambition"]
    pdf_path = Path("1_data/raw/proposals/Horizon_Europe/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should NOT find section 1.4 in HEU (it doesn't exist)
    heu_section = next((s for s in sections if s.number == "1.4"), None)
    assert heu_section is None, "Section 1.4 should NOT be found in Horizon Europe (doesn't exist)"


def test_default_to_horizon_europe():
    """Test that parse_sections defaults to Horizon Europe when pdf_path is None."""
    lines = ["1.1 Objectives and ambition"]
    sections = parse_sections(lines)  # No pdf_path provided
    
    # Should use Horizon Europe config by default
    section = next((s for s in sections if s.number == "1.1"), None)
    assert section is not None, "Section 1.1 should be found"
    assert section.title == "Objectives and ambition", "Should use Horizon Europe config by default"


def test_h2020_expected_impacts():
    """Test that H2020 'Expected impacts' matches section 2.1."""
    lines = ["2.1 Expected impacts"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    h2020_section = next((s for s in sections if s.number == "2.1"), None)
    assert h2020_section is not None, "Section 2.1 should be found"
    assert h2020_section.title == "Expected impacts"


def test_h2020_alternative_title_work_plan():
    """Test that H2020 alternative title 'Work plan and resources' matches 3.1."""
    lines = ["3.1 Work plan and resources"]
    pdf_path = Path("1_data/raw/proposals/H2020/test.pdf")
    sections = parse_sections(lines, pdf_path=pdf_path)
    
    # Should match via alternative title
    h2020_section = next((s for s in sections if s.number == "3.1"), None)
    assert h2020_section is not None, "Section 3.1 should be found via alternative title"
    assert h2020_section.title == "Work plan"  # Canonical title from H2020 config
