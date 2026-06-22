import level3_headings


def test_extracts_numeric_and_alpha_third_level_headings():
    lines = [
        "Intro text",
        "1.1.1 Ambition of the Project",
        "random",
        "1.a.2 - Complementary Measures",
        "3.1.1 Should be ignored",
    ]

    headings, _ = level3_headings.extract_level3_headings(lines)
    numbers = [h.number for h in headings]

    assert numbers == ["1.1.1", "1.a.2"]
    assert headings[0].parent == "1.1"
    assert headings[1].parent == "1.a"
    assert all(h.section in {"1", "2"} for h in headings)


def test_section_flag_controls_section_two_detection(monkeypatch):
    lines = ["2.1.1 Exploitation roadmap"]

    monkeypatch.setattr(level3_headings, "USE_LEVEL3_SECTION_2_HEADINGS", False, raising=False)
    headings, _ = level3_headings.extract_level3_headings(lines)
    assert headings == []

    monkeypatch.setattr(level3_headings, "USE_LEVEL3_SECTION_2_HEADINGS", True, raising=False)
    headings, _ = level3_headings.extract_level3_headings(lines)
    assert headings and headings[0].number == "2.1.1"


def test_truncates_title_at_sentence_boundary(monkeypatch):
    """Test that long titles with paragraph text are truncated to max 100 characters."""
    # Enable level3 headings for section 1
    monkeypatch.setattr(level3_headings, "USE_LEVEL3_SECTION_1_HEADINGS", True, raising=False)
    
    # Simulate a line where heading and paragraph are on the same line
    line = "1.2.2 Scientific Methodology. The complexity and the many cultural, political, technological and institutional factors we expect to encounter in the baseline state of the art we will draw from makes for a challenging environment."
    
    headings, _ = level3_headings.extract_level3_headings([line])
    
    assert len(headings) == 1
    assert headings[0].number == "1.2.2"
    # Title should be truncated to max 100 characters
    assert len(headings[0].title) <= 100
    assert headings[0].title.startswith("Scientific Methodology")


def test_short_titles_not_truncated(monkeypatch):
    """Test that short titles are not truncated."""
    # Enable level3 headings for section 1
    monkeypatch.setattr(level3_headings, "USE_LEVEL3_SECTION_1_HEADINGS", True, raising=False)
    
    line = "1.2.2 Scientific Methodology"
    
    headings, _ = level3_headings.extract_level3_headings([line])
    
    assert len(headings) == 1
    assert headings[0].title == "Scientific Methodology"
