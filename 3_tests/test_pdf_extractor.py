from unittest.mock import patch

from level3_headings import Level3Heading
from sections import Section, TableCaption, parse_sections
from tables import RectTable, _infer_orientation
from section_processors.section_3_1 import (
    TABLE_DEFS,
    TABLE_LABEL_REGEX,
    TableContent,
    TableLocation,
    collect_section_3_1_tables,
)
from render import render_markdown, render_tables_only


def test_tag_first_mapping_prefers_tags_over_numbers():
    lines = ["#@REL-EVA-RE@#", "1 Something else"]
    sections = parse_sections(lines)
    assert sections[0].number == "1"  # Excellence from tag
    assert sections[0].title == "Excellence"
    assert "Something else" in sections[0].lines[-1]


def test_heading_match_is_case_insensitive_and_normalized_quotes():
    # Test with regular apostrophe (U+0027) - normalization handles smart quotes too
    lines = ["2.1 Project's pathways towards impact"]
    sections = parse_sections(lines)
    assert sections[-1].number == "2.1"
    assert "pathways towards impact" in sections[-1].title.lower()


def test_table_caption_detection_captures_known_labels():
    lines = ["Table 3.1e Critical risks for implementation"]
    sections = parse_sections(lines, table_defs=TABLE_DEFS, table_label_regex=TABLE_LABEL_REGEX)
    # Table captions should always be in section 3.1
    section_3_1 = next((s for s in sections if s.number == "3.1"), None)
    assert section_3_1 is not None, "Section 3.1 should be created for table captions"
    assert section_3_1.tables, "Table caption should be captured"
    table = section_3_1.tables[0]
    assert table.label == "3.1e"
    assert "Critical risks" in table.title


def test_render_tables_only_outputs_table_headings():
    location = TableLocation(label="3.1b", caption_idx=5, start_idx=6, end_idx=8)
    content = TableContent(location=location, lines=["Header", "Row1"], wp_blocks=None)
    md = render_tables_only({"3.1b": content}, table_defs=TABLE_DEFS)
    assert "Table 3.1b" in md
    assert "Header" in md


def test_render_markdown_includes_third_level_headings():
    section = Section("1.1", "Objectives and ambition", 2)
    section.level3_headings.append(
        Level3Heading(
            number="1.1.1",
            title="Ambition of the Project",
            section="1",
            parent="1.1",
            line_index=10,
            source_line="1.1.1 Ambition of the Project",
        )
    )

    md = render_markdown([section])
    assert "## 1.1 Objectives and ambition" in md
    assert "### 1.1.1 Ambition of the Project" in md


def test_table_lines_escape_leading_hash_characters():
    location = TableLocation(label="3.1a", caption_idx=1, start_idx=2, end_idx=4)
    content = TableContent(location=location, lines=["# Work Package Title", "Row1"], wp_blocks=None)
    md = render_tables_only({"3.1a": content}, table_defs=TABLE_DEFS)
    assert "\\# Work Package Title" in md
    assert "\n# Work Package Title" not in md


def test_level2_heading_variants_match_without_commas():
    lines = ["2.2 Measures to maximise impact - Dissemination, exploitation and communication"]
    sections = parse_sections(lines, table_defs=TABLE_DEFS, table_label_regex=TABLE_LABEL_REGEX)
    assert sections[0].number == "2.2"


def test_render_filters_embedded_level3_heading_lines():
    section = Section("2.1", "Project's pathways towards impact", 2)
    section.lines = ["Intro text", "2.1.2 Alignment with Call Objectives", "More text"]
    section.level3_headings = [
        Level3Heading(
            number="2.1.2",
            title="Alignment with Call Objectives",
            section="2",
            parent="2.1",
            line_index=1,
            source_line="2.1.2 Alignment with Call Objectives",
        )
    ]
    md = render_markdown([section], include_section_content=True)
    assert "Intro text" in md and "More text" in md
    assert "2.1.2 Alignment with Call Objectives" in md
    # Ensure the heading appears before the trailing text (not buried in the body)
    assert md.index("2.1.2 Alignment with Call Objectives") < md.index("More text")


def test_find_section_span_skips_numbered_lists_and_wp_rows():
    lines = [
        "Preamble",
        "3.1 Work plan and resources",
        "Body",
        "4. To design experiments",  # numbered list, not a heading boundary
        "4 WP4 Integration activities",  # table-like row, not a heading boundary
        "4.2 Measures to maximise impact",  # real heading boundary
        "Trailing",
    ]
    from section_processors.section_3_1.detect import find_section_span

    start, end = find_section_span(lines, "3.1")
    assert start == 1
    assert end == 5  # stops at 4.2, ignoring numbered list and WP row


def test_render_markdown_orders_and_dedupes_section_3_1_tables():
    section = Section("3.1", "Work plan and resources", 2)
    section.tables.append(TableCaption(label="3.1b", title=TABLE_DEFS["3.1b"], source_line=""))

    location_a = TableLocation(label="3.1a", caption_idx=2, start_idx=3, end_idx=5)
    location_b = TableLocation(label="3.1b", caption_idx=5, start_idx=6, end_idx=8)
    contents = {
        "3.1a": TableContent(location=location_a, lines=["A header"], wp_blocks=None),
        "3.1b": TableContent(location=location_b, lines=["B header"], wp_blocks=None),
    }

    md = render_markdown([section], table_contents=contents, table_defs=TABLE_DEFS)
    assert md.count("## Table 3.1b") == 1
    assert md.index("## Table 3.1a") < md.index("## Table 3.1b")


def test_section_zero_defaults_to_list_of_participants_when_tables_first():
    lines = ["Table 3.1a List of work packages", "Row A"]
    sections = parse_sections(lines, table_defs=TABLE_DEFS, table_label_regex=TABLE_LABEL_REGEX)
    # Section 0 should exist for non-table content
    section_0 = next((s for s in sections if s.number == "0"), None)
    assert section_0 is not None
    assert section_0.title == "List of participants"
    # Table captions should always go to section 3.1, not section 0
    section_3_1 = next((s for s in sections if s.number == "3.1"), None)
    assert section_3_1 is not None, "Section 3.1 should be created for table captions"
    assert section_3_1.tables and section_3_1.tables[0].label == "3.1a"


@patch("section_processors.section_3_1.detect.USE_SECTION_3_TABLES", True)
@patch("section_processors.section_3_1.detect.DETECT_WP_TABLES", True)
def test_collect_section_3_1_tables_builds_wp_blocks_from_captions():
    lines = [
        "3.1 Work plan and resources",
        "Table 3.1a List of work packages",
        "Row A",
        "Table 3.1b Work package description",
        "Work package number 1",
        "Work package title: Demo",
        "Objectives:",
        "Task 1.1 Kick-off",
        "Table 3.1c List of deliverables",
        "Trailing text",
    ]
    section_span, table_contents = collect_section_3_1_tables(lines)

    assert section_span == (0, len(lines))
    assert {"3.1a", "3.1b", "3.1c"}.issubset(table_contents.keys())

    wp_content = table_contents["3.1b"]
    assert wp_content.location.caption_idx == 3
    assert wp_content.location.start_idx == 4
    assert wp_content.location.end_idx == 8
    assert wp_content.wp_blocks and wp_content.wp_blocks[0].wp_no == 1
    assert "Work package title: Demo" in wp_content.lines


@patch("section_processors.section_3_1.detect.USE_SECTION_3_TABLES", True)
@patch("section_processors.section_3_1.detect.DETECT_WP_TABLES", True)
def test_collect_section_3_1_tables_synthesizes_wp_from_rect_tables_when_no_captions():
    lines = ["3.1 Work plan and resources", "Intro"]
    rect_table = RectTable(
        page_num=1,
        rows=[
            ["WP#", "Lead beneficiary", "Start month", "End month"],
            ["WP1", "Org1", "1", "6"],
            ["WP2", "Org2", "7", "12"],
        ],
    )

    section_span, table_contents = collect_section_3_1_tables(lines, rect_tables=[rect_table])

    assert section_span[0] == 0
    assert "3.1b" in table_contents
    wp_content = table_contents["3.1b"]
    assert wp_content.location.caption_idx is None
    assert wp_content.wp_blocks and len(wp_content.wp_blocks) >= 1
    all_rows = " ".join(wp_content.lines).lower()
    assert "wp1" in all_rows and "wp2" in all_rows


def test_infer_orientation_marks_landscape_table_on_portrait_page():
    bbox = (0, 0, 800, 300)  # wide box
    orientation = _infer_orientation(bbox, page_width=600, page_height=800)
    assert orientation == "landscape"


def test_infer_orientation_marks_portrait_on_landscape_page_when_tall():
    bbox = (0, 0, 200, 600)  # tall box
    orientation = _infer_orientation(bbox, page_width=800, page_height=600)
    assert orientation == "portrait"


def test_extract_tables_preserves_orientation_and_cells(tmp_path):
    from pdf_fixtures import build_table_orientation_pdf
    from tables import extract_tables

    pdf_path = tmp_path / "table_orientation.pdf"
    build_table_orientation_pdf(pdf_path)

    rect_tables = extract_tables(pdf_path)
    orientations = [table.orientation for table in rect_tables]

    assert "portrait" in orientations and "landscape" in orientations
    portrait = next(table for table in rect_tables if table.orientation == "portrait")
    landscape = next(table for table in rect_tables if table.orientation == "landscape")

    assert portrait.rows[0] == ["Header A", "Header B"]
    assert landscape.rows[0][:2] == ["WP#", "Lead beneficiary"]
    assert ["WP1", "Org1", "6"] in landscape.rows


def test_generic_table_rendering_outputs_markdown():
    from render import _render_table_generic

    lines = [
        "No  Name  Description  WP  Leader",
        "1   D1.1  Management Plan 1  EIS",
        "2   D1.2  Data Plan 1  EIS",
    ]
    md = _render_table_generic(lines)
    assert md is not None
    markdown = "\n".join(md)
    assert markdown.startswith("| No | Name | Description | WP | Leader |")
    assert "| 1 | D1.1 | Management Plan 1 | EIS |" in markdown
