#!/usr/bin/env python3
"""Test that level-3 headings are attached to correct parent sections."""

import sys
from pathlib import Path

# Add 2_rag to path
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))
from pipeline import _attach_level3_headings

def test_level3_heading_attachment():
    """Test that level-3 headings are only attached to exact parent sections."""
    from level3_headings import Level3Heading
    from sections import Section
    
    # Create test sections
    section_1 = Section("1", "Excellence", 1)
    section_1_1 = Section("1.1", "Objectives and ambition", 2)
    section_1_2 = Section("1.2", "Methodology", 2)
    
    sections = [section_1, section_1_1, section_1_2]
    
    # Create level-3 headings with different parents
    heading_1_1_2 = Level3Heading(
        number="1.1.2",
        title="DE-CVE Ambition",
        section="1",
        parent="1.1",  # Parent is 1.1
        line_index=10,
        source_line="1.1.2 DE-CVE Ambition"
    )
    
    heading_1_2_3 = Level3Heading(
        number="1.2.3",
        title="Interdisciplinary approach",
        section="1",
        parent="1.2",  # Parent is 1.2
        line_index=20,
        source_line="1.2.3 Interdisciplinary approach"
    )
    
    level3_headings = [heading_1_1_2, heading_1_2_3]
    
    # Attach headings
    updated_sections = _attach_level3_headings(sections, level3_headings)
    
    # Create a map for easy lookup
    section_map = {s.number: s for s in updated_sections}
    
    # Verify: heading 1.1.2 should ONLY be in section 1.1, NOT in section 1
    assert len(section_map["1"].level3_headings) == 0, "Section 1 should not have level-3 headings"
    assert len(section_map["1.1"].level3_headings) == 1, "Section 1.1 should have 1 level-3 heading"
    assert section_map["1.1"].level3_headings[0].number == "1.1.2", "Section 1.1 should have heading 1.1.2"
    
    # Verify: heading 1.2.3 should ONLY be in section 1.2, NOT in section 1
    assert len(section_map["1.2"].level3_headings) == 1, "Section 1.2 should have 1 level-3 heading"
    assert section_map["1.2"].level3_headings[0].number == "1.2.3", "Section 1.2 should have heading 1.2.3"
    
    print("✓ Level-3 headings are correctly attached to exact parent sections only")
    print(f"  Section 1 has {len(section_map['1'].level3_headings)} level-3 headings (expected: 0)")
    print(f"  Section 1.1 has {len(section_map['1.1'].level3_headings)} level-3 headings (expected: 1)")
    print(f"  Section 1.2 has {len(section_map['1.2'].level3_headings)} level-3 headings (expected: 1)")
    return True

if __name__ == "__main__":
    print("Testing level-3 heading attachment...\n")
    try:
        test_level3_heading_attachment()
        print("\n✅ All tests passed!")
        sys.exit(0)
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
