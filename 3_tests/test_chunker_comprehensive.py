"""Comprehensive tests for chunker implementation and metadata attachment.

Tests cover:
- Tags assignment based on section definitions
- Program detection (H2020 vs Horizon Europe)
- Multiple sections chunking (1, 2, 3)
- Token counting accuracy
- JSONL export format
- Metadata merging with template fallback
- Edge cases
"""

import json
import tempfile
from pathlib import Path
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))

from chunker import (
    Chunk,
    SectionBlock,
    chunk_section,
    create_chunks,
    export_chunks_to_jsonl,
    parse_markdown_sections,
)
from metadata_config import ProposalMetadata


class TestTagsAssignment:
    """Test that tags are correctly assigned based on section definitions."""
    
    def test_tags_for_section_1_1_horizon_europe(self, tmp_path):
        """Test tags for section 1.1 in Horizon Europe."""
        md_content = """---
proposal_id: "test_he"
program: "horizon_europe"
---

# 1 Excellence

## 1.1 Objectives and ambition
This is content for objectives section.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test_he",
            proposal_name="Test HE",
            program="horizon_europe"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        # Section 1.1 should have PRJ-OBJ-PO tag
        section_1_1_chunks = [c for c in chunks if c.section_number == "1.1"]
        assert len(section_1_1_chunks) > 0
        assert "#@PRJ-OBJ-PO@#" in section_1_1_chunks[0].tags
    
    def test_tags_for_section_3_1_horizon_europe(self, tmp_path):
        """Test tags for section 3.1 (Work plan) in Horizon Europe."""
        md_content = """---
proposal_id: "test_he"
program: "horizon_europe"
---

# 3 Quality and efficiency of the implementation

## 3.1 Work plan and resources
This is work plan content with work packages.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test_he",
            proposal_name="Test HE",
            program="horizon_europe"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        # Section 3.1 should have WRK-PLA-WP tag
        section_3_1_chunks = [c for c in chunks if c.section_number == "3.1"]
        assert len(section_3_1_chunks) > 0
        assert "#@WRK-PLA-WP@#" in section_3_1_chunks[0].tags
    
    def test_tags_for_section_1_1_h2020(self, tmp_path):
        """Test tags for section 1.1 in H2020."""
        md_content = """---
proposal_id: "test_h2020"
program: "h2020"
---

# 1 Excellence

## 1.1 Objectives
This is content for objectives section.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test_h2020",
            proposal_name="Test H2020",
            program="h2020"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        # Section 1.1 should have PRJ-OBJ-PO tag in H2020 too
        section_1_1_chunks = [c for c in chunks if c.section_number == "1.1"]
        assert len(section_1_1_chunks) > 0
        assert "#@PRJ-OBJ-PO@#" in section_1_1_chunks[0].tags
    
    def test_tags_for_unknown_section(self, tmp_path):
        """Test that unknown sections get empty tags."""
        md_content = """# 99 Unknown Section
Content for unknown section.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test",
            proposal_name="Test"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        unknown_chunks = [c for c in chunks if c.section_number == "99"]
        assert len(unknown_chunks) > 0
        # Unknown sections should have empty tags list
        assert unknown_chunks[0].tags == []


class TestMultipleSectionsChunking:
    """Test chunking across multiple sections (1, 2, 3)."""
    
    def test_chunking_sections_1_2_3(self, tmp_path):
        """Test that chunks are created for sections 1, 2, and 3."""
        md_content = """---
proposal_id: "multi_section_test"
program: "horizon_europe"
---

# 1 Excellence

## 1.1 Objectives and ambition
This is content for section 1.1. It contains multiple sentences. Each sentence should be preserved.

## 1.2 Methodology
This is methodology content. It describes the approach used in the project.

# 2 Impact

## 2.1 Project's pathways towards impact
This section describes the impact pathways. It explains how the project will achieve impact.

# 3 Quality and efficiency of the implementation

## 3.1 Work plan and resources
This is the work plan section. It contains information about work packages and resources.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="multi_section_test",
            proposal_name="Multi Section Test",
            program="horizon_europe"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        # Should have chunks from multiple sections
        section_numbers = {chunk.section_number for chunk in chunks}
        assert "1.1" in section_numbers
        assert "1.2" in section_numbers
        assert "2.1" in section_numbers
        assert "3.1" in section_numbers
        
        # Verify each section has at least one chunk
        for section_num in ["1.1", "1.2", "2.1", "3.1"]:
            section_chunks = [c for c in chunks if c.section_number == section_num]
            assert len(section_chunks) > 0, f"Section {section_num} should have chunks"
    
    def test_chunk_order_across_sections(self, tmp_path):
        """Test that order_in_file is sequential across all sections."""
        md_content = """# 1 Excellence

## 1.1 Objectives
Content for 1.1.

## 1.2 Methodology
Content for 1.2.

# 2 Impact

## 2.1 Pathways
Content for 2.1.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test",
            proposal_name="Test"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        # order_in_file should be sequential
        orders = [chunk.order_in_file for chunk in chunks]
        assert orders == list(range(len(chunks)))
        
        # Verify sections appear in document order
        section_order = [chunk.section_number for chunk in chunks]
        # Should see 1.1, then 1.2, then 2.1 (in that order)
        assert section_order.index("1.1") < section_order.index("1.2")
        assert section_order.index("1.2") < section_order.index("2.1")


class TestTokenCounting:
    """Test token counting accuracy."""
    
    def test_token_count_includes_heading(self):
        """Test that token count includes the section heading."""
        section = SectionBlock(
            number="1.1",
            title="Objectives",
            level=2,
            content="This is test content.",
            start_line=10,
            end_line=10
        )
        chunks = chunk_section(section, max_tokens=500)
        
        assert len(chunks) == 1
        # Token count should include heading prefix
        assert chunks[0].token_count > 0
        # Should be at least the heading tokens
        assert chunks[0].token_count >= 5  # "# 1.1 Objectives\n\n" has tokens
    
    def test_token_count_matches_actual_tokens(self):
        """Test that token_count matches actual encoded tokens."""
        from chunker import _get_tokenizer
        
        section = SectionBlock(
            number="1.1",
            title="Test Section",
            level=2,
            content="This is a test sentence with multiple words.",
            start_line=10,
            end_line=10
        )
        chunks = chunk_section(section, max_tokens=500)
        
        assert len(chunks) == 1
        tokenizer = _get_tokenizer()
        actual_tokens = tokenizer.encode(chunks[0].text)
        # Token count should match actual encoded tokens
        assert chunks[0].token_count == len(actual_tokens)
    
    def test_token_count_respects_max_tokens(self):
        """Test that chunks respect max_tokens limit."""
        # Create a long section
        long_content = ". ".join([f"Sentence number {i} with multiple words" for i in range(50)])
        section = SectionBlock(
            number="1.1",
            title="Long Section",
            level=2,
            content=long_content,
            start_line=10,
            end_line=10
        )
        
        max_tokens = 100
        chunks = chunk_section(section, max_tokens=max_tokens)
        
        # All chunks should respect max_tokens (accounting for heading)
        for chunk in chunks:
            assert chunk.token_count <= max_tokens + 20  # Allow some margin for heading


class TestJSONLExport:
    """Test JSONL export format."""
    
    def test_export_chunks_to_jsonl(self, tmp_path):
        """Test that chunks are exported correctly to JSONL."""
        chunks = [
            Chunk(
                text="# 1.1 Objectives\n\nTest content.",
                proposal_name="Test Proposal",
                proposal_id="test_123",
                section_number="1.1",
                section_title="Objectives",
                chunk_index=0,
                order_in_file=0,
                tags=["#@PRJ-OBJ-PO@#"],
                token_count=15
            ),
            Chunk(
                text="# 1.2 Methodology\n\nMethodology content.",
                proposal_name="Test Proposal",
                proposal_id="test_123",
                section_number="1.2",
                section_title="Methodology",
                chunk_index=0,
                order_in_file=1,
                tags=["#@CON-MET-CM@#"],
                token_count=18
            )
        ]
        
        jsonl_path = tmp_path / "test_chunks.jsonl"
        export_chunks_to_jsonl(chunks, jsonl_path)
        
        assert jsonl_path.exists()
        
        # Read and verify JSONL content
        with open(jsonl_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        assert len(lines) == 2
        
        # Parse first line
        chunk1 = json.loads(lines[0])
        assert chunk1["proposal_id"] == "test_123"
        assert chunk1["proposal_name"] == "Test Proposal"
        assert chunk1["section_number"] == "1.1"
        assert chunk1["section_title"] == "Objectives"
        assert chunk1["chunk_index"] == 0
        assert chunk1["order_in_file"] == 0
        assert chunk1["tags"] == ["#@PRJ-OBJ-PO@#"]
        assert chunk1["token_count"] == 15
        assert "# 1.1 Objectives" in chunk1["text"]
        
        # Parse second line
        chunk2 = json.loads(lines[1])
        assert chunk2["section_number"] == "1.2"
        assert chunk2["order_in_file"] == 1


class TestMetadataMerging:
    """Test metadata merging with template fallback."""
    
    def test_metadata_from_provided_metadata(self, tmp_path):
        """Test that provided metadata is used when no front matter."""
        md_content = """# 1 Excellence

## 1.1 Objectives
Content here.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="provided_id",
            proposal_name="Provided Name",
            program="horizon_europe"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        assert all(chunk.proposal_id == "provided_id" for chunk in chunks)
        assert all(chunk.proposal_name == "Provided Name" for chunk in chunks)
    
    def test_metadata_from_front_matter_overrides(self, tmp_path):
        """Test that front matter overrides provided metadata."""
        md_content = """---
proposal_id: "front_matter_id"
proposal_name: "Front Matter Name"
---

# 1 Excellence

## 1.1 Objectives
Content here.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="provided_id",
            proposal_name="Provided Name"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        # Front matter should override
        assert all(chunk.proposal_id == "front_matter_id" for chunk in chunks)
        assert all(chunk.proposal_name == "Front Matter Name" for chunk in chunks)
    
    def test_program_detection_from_metadata(self, tmp_path):
        """Test that program is detected from metadata for tag assignment."""
        md_content = """---
proposal_id: "test"
program: "h2020"
---

# 1 Excellence

## 1.1 Objectives
Content here.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test",
            proposal_name="Test"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        # Should use H2020 section definitions (which also have PRJ-OBJ-PO for 1.1)
        section_1_1_chunks = [c for c in chunks if c.section_number == "1.1"]
        assert len(section_1_1_chunks) > 0


class TestEdgeCases:
    """Test edge cases and special scenarios."""
    
    def test_section_with_special_characters(self):
        """Test chunking section with special characters."""
        section = SectionBlock(
            number="1.1",
            title="Objectives & Ambition",
            level=2,
            content="Content with special chars: @#$%^&*() and unicode: 中文 العربية",
            start_line=10,
            end_line=10
        )
        chunks = chunk_section(section, max_tokens=500)
        
        assert len(chunks) > 0
        assert "Objectives & Ambition" in chunks[0].text
        assert "special chars" in chunks[0].text
    
    def test_very_large_section_splitting(self):
        """Test that very large sections are split correctly."""
        # Create a very long section
        sentences = [f"This is sentence number {i} with multiple words to make it longer." for i in range(200)]
        long_content = ". ".join(sentences) + "."
        
        section = SectionBlock(
            number="1.1",
            title="Very Long Section",
            level=2,
            content=long_content,
            start_line=10,
            end_line=10
        )
        
        max_tokens = 50
        chunks = chunk_section(section, max_tokens=max_tokens)
        
        # Should be split into multiple chunks
        assert len(chunks) > 1
        
        # Each chunk should respect max_tokens
        for chunk in chunks:
            # Allow some margin for heading
            assert chunk.token_count <= max_tokens + 30
    
    def test_section_with_only_heading(self):
        """Test section with no content (only heading)."""
        section = SectionBlock(
            number="1.1",
            title="Empty Section",
            level=2,
            content="",
            start_line=10,
            end_line=10
        )
        chunks = chunk_section(section, max_tokens=500)
        
        # Empty sections should return no chunks
        assert len(chunks) == 0
    
    def test_section_with_whitespace_only(self):
        """Test section with only whitespace."""
        section = SectionBlock(
            number="1.1",
            title="Whitespace Section",
            level=2,
            content="   \n\t  \n  ",
            start_line=10,
            end_line=10
        )
        chunks = chunk_section(section, max_tokens=500)
        
        # Whitespace-only sections should return no chunks
        assert len(chunks) == 0
    
    def test_chunk_index_within_section(self, tmp_path):
        """Test that chunk_index is sequential within each section."""
        md_content = """# 1 Excellence

## 1.1 Objectives
First sentence. Second sentence. Third sentence. Fourth sentence. Fifth sentence.
"""
        md_path = tmp_path / "test.md"
        md_path.write_text(md_content, encoding='utf-8')
        
        metadata = ProposalMetadata(
            proposal_id="test",
            proposal_name="Test"
        )
        
        chunks = create_chunks(md_path, metadata)
        
        # Get chunks for section 1.1
        section_1_1_chunks = [c for c in chunks if c.section_number == "1.1"]
        
        if len(section_1_1_chunks) > 1:
            # If split into multiple chunks, indices should be sequential
            indices = [c.chunk_index for c in section_1_1_chunks]
            assert indices == list(range(len(section_1_1_chunks)))


class TestSectionParsing:
    """Test markdown section parsing edge cases."""
    
    def test_parse_sections_with_list_of_participants(self):
        """Test parsing with 'List of participants' section."""
        md_content = """# List of participants
Participant 1
Participant 2

# 1 Excellence
Content here.
"""
        sections = parse_markdown_sections(md_content)
        
        assert len(sections) >= 2
        assert sections[0].number == "0"
        assert sections[0].title == "List of participants"
        assert "Participant 1" in sections[0].content
    
    def test_parse_sections_with_nested_headings(self):
        """Test parsing with nested heading levels."""
        md_content = """# 1 Excellence

## 1.1 Objectives

### 1.1.1 Sub-objective
Sub-content here.

## 1.2 Methodology
Methodology content.
"""
        sections = parse_markdown_sections(md_content)
        
        # Should parse all heading levels
        section_numbers = {s.number for s in sections}
        assert "1" in section_numbers
        assert "1.1" in section_numbers
        assert "1.2" in section_numbers
        # Note: 1.1.1 might be parsed as "1.1.1" or included in 1.1 content
        # depending on implementation
    
    def test_parse_sections_preserves_content(self):
        """Test that section content is preserved correctly."""
        md_content = """# 1 Excellence
This is content for section 1.

Some more content here.

## 1.1 Objectives
Objective content.
"""
        sections = parse_markdown_sections(md_content)
        
        section_1 = next((s for s in sections if s.number == "1"), None)
        assert section_1 is not None
        assert "This is content for section 1" in section_1.content
        assert "Some more content here" in section_1.content
        
        section_1_1 = next((s for s in sections if s.number == "1.1"), None)
        assert section_1_1 is not None
        assert "Objective content" in section_1_1.content

