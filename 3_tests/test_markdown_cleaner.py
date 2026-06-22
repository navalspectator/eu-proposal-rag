from markdown_cleaner import clean_markdown


def test_removes_part_b_page_footer_and_collapses_blank_lines():
    raw = "Content line\n\nPart B - Page 27 of 45\n\nAnother line\n"
    cleaned = clean_markdown(raw)
    assert "Part B" not in cleaned
    assert cleaned.count("\n\n") == 1


def test_removes_word_field_footer_variation():
    raw = "Part B - Page PAGE * Arabic * MERGEFORMAT 1 of NUMPAGES * Arabic * MERGEFORMAT 2\nKeep me"
    cleaned = clean_markdown(raw)
    assert "MERGEFORMAT" not in cleaned
    assert cleaned.startswith("Keep me")


def test_removes_call_topic_header():
    raw = "HORIZON-CL2-2025-01-DEMOCRACY-05: The autocratic appeal: nature, drivers and strategies\nBody"
    cleaned = clean_markdown(raw)
    assert "HORIZON-CL2" not in cleaned
    assert cleaned.strip() == "Body"


def test_removes_gibberish_but_keeps_headings():
    gibberish = "R[pS[\"sOYPILIyvIUIPPIDS|IIOIGORNSOUOSMCICpuOUJd[UoqoSQnWuepIoIlSOniOPeApIAU"
    heading = "## IMPACT OVERVIEW"
    raw = f"{gibberish}\n{heading}\nNormal text"
    cleaned = clean_markdown(raw)
    assert gibberish not in cleaned
    assert heading in cleaned


def test_removes_eu_metadata_and_dedups_title():
    raw = (
        "# List of participants\n"
        "Ref. Ares(2024)955537 - 08/02/2024\n"
        "EU Grants: Application form (HE RIA and IA): V3.2 — 15.11.2022\n"
        "EUROPEAN CITY\n"
        "List of participants\n"
        "Participant No. * | Participant organisation name Country\n"
    )
    cleaned = clean_markdown(raw)
    assert "Ref. Ares" not in cleaned
    assert "EU Grants" not in cleaned
    assert cleaned.startswith("# List of participants\nParticipant No.")
    assert cleaned.count("List of participants") == 1


def test_removes_tagged_notice_line():
    raw = "[This document is tagged. Do not delete the tags; they are needed for processing.]\nKeep me"
    cleaned = clean_markdown(raw)
    assert "tagged" not in cleaned.lower()
    assert cleaned.startswith("Keep me")


def test_promotes_numeric_section_to_heading():
    raw = "## 2.1 Project's pathways towards impact\n2.1.1, Introduction\nBody text"
    cleaned = clean_markdown(raw)
    assert "2.1.1, Introduction" not in cleaned
    assert "### 2.1.1 Introduction" in cleaned


def test_drops_dense_rotated_gibberish():
    gibberish = "R[pS[\"sOYPILIyvIUIPPIDS|IIOIGORNSOUOSMCICpuOUJd[UoqoSQnWuepIoIlSOniO" * 3
    raw = f"Text before\n{gibberish}\nText after"
    cleaned = clean_markdown(raw)
    assert gibberish not in cleaned
    assert "Text before" in cleaned and "Text after" in cleaned
