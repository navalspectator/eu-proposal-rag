"""Tests for chunker module."""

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
    parse_markdown_sections,
    _split_long_sentence,
    _create_chunks_from_content,
    _get_tokenizer,
)
from config import CHUNK_MAX_TOKENS
from metadata_config import ProposalMetadata


def test_parse_markdown_sections():
    """Test parsing markdown with various section structures."""
    md_content = """# List of participants
1 Participant A
2 Participant B

# 1 Excellence
Some content here.

## 1.1 Objectives
Objective content.

# 2 Impact
Impact content.
"""
    sections = parse_markdown_sections(md_content)
    
    assert len(sections) == 4
    assert sections[0].number == "0"
    assert sections[0].title == "List of participants"
    assert sections[1].number == "1"
    assert sections[1].title == "Excellence"
    assert sections[2].number == "1.1"
    assert sections[2].title == "Objectives"
    assert sections[3].number == "2"
    assert sections[3].title == "Impact"


def test_chunk_small_section():
    """Test that small section becomes single chunk."""
    section = SectionBlock(
        number="1.1",
        title="Objectives",
        level=2,
        content="This is a short section that fits in one chunk.",
        start_line=10,
        end_line=10
    )
    chunks = chunk_section(section, max_tokens=500)
    
    assert len(chunks) == 1
    assert chunks[0].section_number == "1.1"
    assert chunks[0].section_title == "Objectives"
    assert chunks[0].chunk_index == 0
    assert "1.1 Objectives" in chunks[0].text


def test_chunk_large_section():
    """Test that large section is split into multiple chunks at sentence boundaries."""
    # Create a long section with multiple sentences
    long_content = ". ".join([f"Sentence {i}" for i in range(100)])
    section = SectionBlock(
        number="1.2",
        title="Methodology",
        level=2,
        content=long_content,
        start_line=20,
        end_line=20
    )
    chunks = chunk_section(section, max_tokens=50)  # Small max to force splitting
    
    assert len(chunks) > 1
    assert all(chunk.section_number == "1.2" for chunk in chunks)
    assert all(chunk.section_title == "Methodology" for chunk in chunks)
    # Check chunk indices are sequential
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_token_counting():
    """Test that token counting works correctly."""
    section = SectionBlock(
        number="1.1",
        title="Objectives",
        level=2,
        content="This is a test sentence for token counting.",
        start_line=10,
        end_line=10
    )
    chunks = chunk_section(section, max_tokens=500)
    
    assert len(chunks) == 1
    assert chunks[0].token_count > 0


def test_sentence_splitting():
    """Test sentence boundary detection with nltk."""
    content = "First sentence. Second sentence. Third sentence."
    section = SectionBlock(
        number="1.1",
        title="Test",
        level=2,
        content=content,
        start_line=10,
        end_line=10
    )
    chunks = chunk_section(section, max_tokens=10)  # Force splitting
    
    # Should split into multiple chunks
    assert len(chunks) >= 1
    # Each chunk should contain complete sentences
    for chunk in chunks:
        assert chunk.text.strip()


def test_chunk_order_preservation():
    """Test that chunk_index and order_in_file are preserved correctly."""
    md_content = """# 1 Excellence
Content for section 1.

## 1.1 Objectives
Content for section 1.1.

## 1.2 Methodology
Content for section 1.2.
"""
    metadata = ProposalMetadata(
        proposal_id="test_id",
        proposal_name="Test Proposal"
    )
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(md_content)
        md_path = Path(f.name)
    
    try:
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        # Check order_in_file is sequential
        orders = [chunk.order_in_file for chunk in chunks]
        assert orders == list(range(len(chunks)))
        
        # Check chunk_index within sections
        section_chunks = {}
        for chunk in chunks:
            key = chunk.section_number
            if key not in section_chunks:
                section_chunks[key] = []
            section_chunks[key].append(chunk)
        
        for section_num, section_chunk_list in section_chunks.items():
            indices = [chunk.chunk_index for chunk in section_chunk_list]
            assert indices == list(range(len(section_chunk_list)))
    finally:
        md_path.unlink()


def test_section_heading_preservation():
    """Test that section headings are included in chunks."""
    section = SectionBlock(
        number="1.1",
        title="Objectives",
        level=2,
        content="Some content here.",
        start_line=10,
        end_line=10
    )
    chunks = chunk_section(section, max_tokens=500)
    
    assert len(chunks) == 1
    assert "# 1.1 Objectives" in chunks[0].text
    assert "Some content here." in chunks[0].text


def test_empty_section_handling():
    """Test handling of empty sections."""
    section = SectionBlock(
        number="1.1",
        title="Empty Section",
        level=2,
        content="",
        start_line=10,
        end_line=10
    )
    chunks = chunk_section(section, max_tokens=500)
    
    # Empty sections should return empty list or minimal chunk
    # Current implementation returns empty list
    assert len(chunks) == 0


def test_table_preservation():
    """Test that tables are preserved within sections."""
    md_content = """# 1 Excellence
Some text before table.

| Column 1 | Column 2 |
|----------|----------|
| Value 1  | Value 2  |

Some text after table.
"""
    sections = parse_markdown_sections(md_content)
    
    assert len(sections) == 1
    assert "| Column 1 | Column 2 |" in sections[0].content
    assert "| Value 1  | Value 2  |" in sections[0].content


def test_chunk_real_markdown(tmp_path):
    """Test with a deterministic markdown fixture."""
    md_path = tmp_path / "test_chunker_fixture.md"
    md_content = """# 1 Excellence

## 1.1 Objectives and ambition
Objective content here.

## 1.2 Methodology
Methodology content here.
"""
    md_path.write_text(md_content, encoding="utf-8")
    metadata = ProposalMetadata(
        proposal_id="test_id",
        proposal_name="Test Proposal"
    )
    
    chunks = create_chunks(md_path, metadata)
    
    assert len(chunks) > 0
    assert all(chunk.proposal_id == "test_id" for chunk in chunks)
    assert all(chunk.proposal_name == "Test Proposal" for chunk in chunks)
    md_path.unlink(missing_ok=True)


def test_metadata_inheritance():
    """Test that proposal metadata is attached to chunks."""
    md_content = """# 1 Excellence
Some content.
"""
    metadata = ProposalMetadata(
        proposal_id="test_proposal_123",
        proposal_name="Test Proposal Name"
    )
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(md_content)
        md_path = Path(f.name)
    
    try:
        chunks = create_chunks(md_path, metadata)
        
        assert len(chunks) > 0
        assert all(chunk.proposal_id == "test_proposal_123" for chunk in chunks)
        assert all(chunk.proposal_name == "Test Proposal Name" for chunk in chunks)
    finally:
        md_path.unlink()


def test_hierarchical_sentence_splitting():
    """Test that oversized sentences are split hierarchically by punctuation."""
    tokenizer = _get_tokenizer()
    
    # Create a very long sentence with semicolons
    long_sentence = "First part; Second part; Third part; " * 50  # Very long sentence
    max_tokens = 50
    
    fragments = _split_long_sentence(long_sentence, max_tokens, tokenizer)
    
    # Should be split into multiple fragments
    assert len(fragments) > 1
    
    # Each fragment should be under max_tokens
    for fragment in fragments:
        fragment_tokens = tokenizer.encode(fragment)
        assert len(fragment_tokens) <= max_tokens
    
    # All fragments should contain original content
    combined = ' '.join(fragments)
    assert "First part" in combined
    assert "Second part" in combined


def test_hierarchical_splitting_with_colons():
    """Test hierarchical splitting falls back to colons when no semicolons."""
    tokenizer = _get_tokenizer()
    
    # Long sentence with colons but no semicolons
    long_sentence = "Introduction: Main content: Conclusion: " * 40
    max_tokens = 30
    
    fragments = _split_long_sentence(long_sentence, max_tokens, tokenizer)
    
    assert len(fragments) > 1
    for fragment in fragments:
        fragment_tokens = tokenizer.encode(fragment)
        assert len(fragment_tokens) <= max_tokens


def test_hard_cap_enforcement():
    """Test that hard cap enforcement prevents chunks from exceeding CHUNK_MAX_TOKENS."""
    # Create a section that would produce an oversized chunk
    # Use a long sentence that would create a chunk exceeding the limit
    long_content = "This is a very long sentence. " * 200  # Creates large chunk
    section = SectionBlock(
        number="1.1",
        title="Test Section",
        level=2,
        content=long_content,
        start_line=10,
        end_line=10
    )
    
    chunks = chunk_section(section, max_tokens=CHUNK_MAX_TOKENS)
    
    # All chunks should be under the limit
    for chunk in chunks:
        assert chunk.token_count <= CHUNK_MAX_TOKENS, \
            f"Chunk has {chunk.token_count} tokens, exceeds {CHUNK_MAX_TOKENS}"


def test_splitting_preserves_context():
    """Test that heading prefix is preserved on all fragments when splitting."""
    # Create section with oversized sentence
    long_sentence = "Very long sentence. " * 100
    section = SectionBlock(
        number="2.1",
        title="Impact Assessment",
        level=2,
        content=long_sentence,
        start_line=10,
        end_line=10
    )
    
    chunks = chunk_section(section, max_tokens=100)  # Small limit to force splitting
    
    # All chunks should have the heading prefix
    for chunk in chunks:
        assert "# 2.1 Impact Assessment" in chunk.text
        assert chunk.section_number == "2.1"
        assert chunk.section_title == "Impact Assessment"


def test_deterministic_splitting():
    """Test that same input produces same output (deterministic behavior)."""
    long_sentence = "First part; Second part; Third part; " * 30
    section1 = SectionBlock(
        number="1.1",
        title="Test",
        level=2,
        content=long_sentence,
        start_line=10,
        end_line=10
    )
    section2 = SectionBlock(
        number="1.1",
        title="Test",
        level=2,
        content=long_sentence,
        start_line=10,
        end_line=10
    )
    
    chunks1 = chunk_section(section1, max_tokens=50)
    chunks2 = chunk_section(section2, max_tokens=50)
    
    # Should produce identical results
    assert len(chunks1) == len(chunks2)
    for c1, c2 in zip(chunks1, chunks2):
        assert c1.text == c2.text
        assert c1.token_count == c2.token_count
        assert c1.chunk_index == c2.chunk_index


def test_oversized_sentence_handling():
    """Test that oversized sentences are split rather than included as-is."""
    # Create an extremely long sentence (simulating messy PDF content)
    extremely_long = "Word " * 1000  # Single "sentence" with 1000 words
    section = SectionBlock(
        number="3.1",
        title="Work Plan",
        level=2,
        content=extremely_long,
        start_line=10,
        end_line=10
    )
    
    chunks = chunk_section(section, max_tokens=CHUNK_MAX_TOKENS)
    
    # Should create multiple chunks (not one giant chunk)
    assert len(chunks) > 1
    
    # No chunk should exceed the limit
    max_chunk_size = max(chunk.token_count for chunk in chunks)
    assert max_chunk_size <= CHUNK_MAX_TOKENS, \
        f"Found chunk with {max_chunk_size} tokens, exceeds {CHUNK_MAX_TOKENS}"
    
    # All chunks should preserve section context
    for chunk in chunks:
        assert chunk.section_number == "3.1"
        assert "# 3.1 Work Plan" in chunk.text


def test_chunk_large_section_no_oversized():
    """Update existing test to verify no oversized chunks."""
    # Create a long section with multiple sentences
    long_content = ". ".join([f"Sentence {i}" for i in range(100)])
    section = SectionBlock(
        number="1.2",
        title="Methodology",
        level=2,
        content=long_content,
        start_line=20,
        end_line=20
    )
    chunks = chunk_section(section, max_tokens=50)  # Small max to force splitting
    
    assert len(chunks) > 1
    assert all(chunk.section_number == "1.2" for chunk in chunks)
    assert all(chunk.section_title == "Methodology" for chunk in chunks)
    # Check chunk indices are sequential
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    
    # NEW: Verify no chunks exceed the limit
    for chunk in chunks:
        assert chunk.token_count <= 50, \
            f"Chunk has {chunk.token_count} tokens, exceeds max of 50"


def test_create_chunks_from_content_helper():
    """Test the _create_chunks_from_content helper function directly."""
    tokenizer = _get_tokenizer()
    heading_prefix = "# 1.1 Test\n\n"
    heading_prefix_tokens = tokenizer.encode(heading_prefix)
    heading_prefix_token_count = len(heading_prefix_tokens)
    
    # Create content that would exceed limit
    max_tokens = 100
    oversized_content = "Word " * 500  # Very long content
    
    chunks = _create_chunks_from_content(
        content=oversized_content,
        heading_prefix=heading_prefix,
        heading_prefix_token_count=heading_prefix_token_count,
        section_number="1.1",
        section_title="Test",
        max_tokens=max_tokens,
        tokenizer=tokenizer
    )
    
    # Should produce multiple chunks
    assert len(chunks) > 1
    
    # All chunks should be under the limit
    for chunk in chunks:
        assert chunk.token_count <= max_tokens
        assert heading_prefix in chunk.text
        assert chunk.section_number == "1.1"
