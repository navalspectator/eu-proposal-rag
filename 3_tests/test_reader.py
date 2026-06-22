from reader import (
    _inline_footnotes,
    _parse_footnotes,
    _split_trailing_footnotes,
    compute_common_lines,
    flatten_lines,
    extract_raw_lines,
)


def test_split_trailing_footnotes_detects_tail_block():
    lines = [
        "Main paragraph continues",
        "Second paragraph",
        "6 Footnote text",
        "https://example.com/footnote",
        "Part B - Page PAGE \\* Arabic \\* MERGEFORMAT 1 of NUMPAGES",
    ]
    body, foot = _split_trailing_footnotes(lines)
    assert body == ["Main paragraph continues", "Second paragraph"]
    assert len(foot) == 3


def test_parse_footnotes_groups_multiline_entries():
    foot = ["6 Footnote text", "https://example.com/footnote", "7 Another note"]
    notes = _parse_footnotes(foot)
    assert notes == [("6", "Footnote text https://example.com/footnote"), ("7", "Another note")]


def test_inline_footnotes_inserts_near_citation():
    body = ["Text with citation 6 in it."]
    notes = [("6", "Footnote text")]
    updated = _inline_footnotes(body, notes)
    assert "fn6: Footnote text" in updated[0]


def test_clean_line_strips_mergeformat_counter():
    from reader import _clean_line

    line = "Part B- Page PAGE \\* Arabic \\* MERGEFORMAT 1 of NUMPAGES \\* Arabic \\* MERGEFORMAT 2"
    assert _clean_line(line) == ""


def test_compute_common_lines_and_flatten_lines_remove_headers():
    pages = [
        ["Header", "Page 1 body", "Footer"],
        ["Header", "Page 2 body", "Footer"],
    ]
    common = compute_common_lines(pages, threshold=0.6)
    assert common == {"Header", "Footer"}

    flattened = flatten_lines(pages, common)
    assert flattened == ["Page 1 body", "Page 2 body"]


def test_reader_integration_handles_multipage_headers_and_footnotes(tmp_path):
    from pdf_fixtures import build_pipeline_fixture_pdf

    pdf_path = tmp_path / "reader_fixture.pdf"
    build_pipeline_fixture_pdf(pdf_path)

    pages = extract_raw_lines(pdf_path)
    assert len(pages) == 2
    assert any("(fn1:" in line for line in pages[0])

    common = compute_common_lines(pages)
    assert "Demo Header" in common

    flat = flatten_lines(pages, common)
    assert flat[0].startswith("1 Excellence")
    assert "Demo Header" not in flat
    assert flat[4].startswith("Objective statement continues 2 (fn2")
    assert flat[5] == "3 Quality and efficiency of the implementation"
