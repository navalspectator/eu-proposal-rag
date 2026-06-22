from tables import RectTable
from section_processors.section_3_1.wp_detector import detect_work_package_header, extract_work_package_blocks


def _section_span(lines):
    return (0, len(lines))


def test_stage_one_caption_detection():
    lines = [
        "3.1 Work plan and resources",
        "Table 3.1b Work package description",
        "Row 1",
    ]
    detection = detect_work_package_header(lines, _section_span(lines), [])
    assert detection is not None
    assert detection.stage == "caption"
    assert detection.caption_idx == 1


def test_stage_two_table_structure_detection():
    lines = ["3.1 Work plan and resources"]
    table = RectTable(
        page_num=2,
        rows=[
            ["Work package number", "Work package title", "Lead participant"],
            ["WP1", "Management", "Org1"],
        ],
    )
    detection = detect_work_package_header(lines, _section_span(lines), [table])
    assert detection is not None
    assert detection.stage == "table_structure"
    assert detection.table is table


def test_stage_three_semantic_block_detection():
    lines = [
        "3.1 Work plan and resources",
        "Work package number: 1",
        "Work package title: Management",
        "Objectives:",
        "- Ensure smooth execution",
        "Description of work",
        "Task 1.1 Kick-off",
        "",
        "3.1c Next heading",
    ]
    detection = detect_work_package_header(lines, _section_span(lines), [])
    assert detection is not None
    assert detection.stage == "semantic"
    assert detection.line_span is not None
    start, end = detection.line_span
    assert lines[start].lower().startswith("work package number")
    assert end > start


def test_extract_work_package_blocks_splits_multiple_packages():
    lines = [
        "Intro",
        "Work package number 1",
        "Work package title: Alpha",
        "Lead beneficiary: Org1",
        "Objectives:",
        "Task 1.1",
        "Work package number 2",
        "Work package title: Beta",
        "Lead participant: Org2",
        "Task 2.1",
        "Tail",
    ]
    blocks = extract_work_package_blocks(lines, 0, len(lines))
    assert [b.wp_no for b in blocks] == [1, 2]
    assert blocks[0].start_idx == 1
    assert blocks[0].end_idx == 6
    assert blocks[1].start_idx == 6
    assert blocks[1].end_idx == len(lines)
