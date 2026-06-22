"""Integration tests for chunker with real markdown files.

Tests chunking behavior with actual extracted markdown files.
"""

import json
from pathlib import Path
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))

from chunker import create_chunks, export_chunks_to_jsonl
from config import DEFAULT_OUTPUT_DIR, CHUNKS_OUTPUT_DIR
from metadata_config import ProposalMetadata, load_metadata


class TestRealMarkdownFiles:
    """Test chunking with real markdown files from the pipeline."""
    
    def test_chunk_real_h2020_file(self):
        """Test chunking a real H2020 markdown file."""
        md_file = DEFAULT_OUTPUT_DIR / "H2020_EUROSEL.md"
        
        if not md_file.exists():
            pytest.skip(f"Test file {md_file} does not exist")
        
        # Load metadata
        metadata = load_metadata(md_file)
        
        # Create chunks
        chunks = create_chunks(md_file, metadata)
        
        # Basic assertions
        assert len(chunks) > 0, "Should create at least one chunk"
        
        # Verify all chunks have required metadata
        for chunk in chunks:
            assert chunk.proposal_id, "Chunk should have proposal_id"
            assert chunk.proposal_name, "Chunk should have proposal_name"
            assert chunk.section_number, "Chunk should have section_number"
            assert chunk.section_title, "Chunk should have section_title"
            assert chunk.text, "Chunk should have text"
            assert chunk.token_count > 0, "Chunk should have token_count > 0"
            assert isinstance(chunk.tags, list), "Chunk tags should be a list"
            assert chunk.order_in_file >= 0, "Chunk should have order_in_file"
            assert chunk.chunk_index >= 0, "Chunk should have chunk_index"
        
        # Verify order_in_file is sequential
        orders = [chunk.order_in_file for chunk in chunks]
        assert orders == list(range(len(chunks))), "order_in_file should be sequential"
        
        # Verify sections are present
        section_numbers = {chunk.section_number for chunk in chunks}
        assert len(section_numbers) > 0, "Should have chunks from multiple sections"
        
        # Verify metadata is consistent
        proposal_ids = {chunk.proposal_id for chunk in chunks}
        assert len(proposal_ids) == 1, "All chunks should have same proposal_id"
        
        proposal_names = {chunk.proposal_name for chunk in chunks}
        assert len(proposal_names) == 1, "All chunks should have same proposal_name"
    
    def test_chunk_real_horizon_europe_file(self):
        """Test chunking a real Horizon Europe markdown file."""
        # Find a Horizon Europe file
        md_files = list(DEFAULT_OUTPUT_DIR.glob("*.md"))
        he_file = None
        
        for md_file in md_files:
            metadata = load_metadata(md_file)
            if metadata.program == "horizon_europe":
                he_file = md_file
                break
        
        if not he_file or not he_file.exists():
            pytest.skip("No Horizon Europe markdown file found for testing")
        
        # Load metadata
        metadata = load_metadata(he_file)
        
        # Create chunks
        chunks = create_chunks(he_file, metadata)
        
        # Basic assertions
        assert len(chunks) > 0, "Should create at least one chunk"
        
        # Verify chunks have correct program tags
        # Section 3.1 should have WRK-PLA-WP tag
        section_3_1_chunks = [c for c in chunks if c.section_number == "3.1"]
        if section_3_1_chunks:
            assert "#@WRK-PLA-WP@#" in section_3_1_chunks[0].tags, \
                "Section 3.1 should have WRK-PLA-WP tag"
        
        # Section 1.1 should have PRJ-OBJ-PO tag
        section_1_1_chunks = [c for c in chunks if c.section_number == "1.1"]
        if section_1_1_chunks:
            assert "#@PRJ-OBJ-PO@#" in section_1_1_chunks[0].tags, \
                "Section 1.1 should have PRJ-OBJ-PO tag"
    
    def test_export_and_verify_jsonl(self, tmp_path):
        """Test exporting chunks to JSONL and verifying format."""
        md_file = DEFAULT_OUTPUT_DIR / "H2020_EUROSEL.md"
        
        if not md_file.exists():
            pytest.skip(f"Test file {md_file} does not exist")
        
        # Load metadata and create chunks
        metadata = load_metadata(md_file)
        chunks = create_chunks(md_file, metadata)
        
        if len(chunks) == 0:
            pytest.skip("No chunks created from test file")
        
        # Export to JSONL
        jsonl_path = tmp_path / "test_chunks.jsonl"
        export_chunks_to_jsonl(chunks, jsonl_path)
        
        assert jsonl_path.exists(), "JSONL file should be created"
        
        # Read and verify JSONL
        with open(jsonl_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        assert len(lines) == len(chunks), "JSONL should have one line per chunk"
        
        # Verify each line is valid JSON
        for i, line in enumerate(lines):
            chunk_dict = json.loads(line)
            
            # Verify required fields
            assert "text" in chunk_dict
            assert "proposal_id" in chunk_dict
            assert "proposal_name" in chunk_dict
            assert "section_number" in chunk_dict
            assert "section_title" in chunk_dict
            assert "chunk_index" in chunk_dict
            assert "order_in_file" in chunk_dict
            assert "tags" in chunk_dict
            assert "token_count" in chunk_dict
            
            # Verify types
            assert isinstance(chunk_dict["text"], str)
            assert isinstance(chunk_dict["proposal_id"], str)
            assert isinstance(chunk_dict["proposal_name"], str)
            assert isinstance(chunk_dict["section_number"], str)
            assert isinstance(chunk_dict["section_title"], str)
            assert isinstance(chunk_dict["chunk_index"], int)
            assert isinstance(chunk_dict["order_in_file"], int)
            assert isinstance(chunk_dict["tags"], list)
            assert isinstance(chunk_dict["token_count"], int)
            
            # Verify it matches original chunk
            original_chunk = chunks[i]
            assert chunk_dict["proposal_id"] == original_chunk.proposal_id
            assert chunk_dict["proposal_name"] == original_chunk.proposal_name
            assert chunk_dict["section_number"] == original_chunk.section_number
            assert chunk_dict["section_title"] == original_chunk.section_title
            assert chunk_dict["chunk_index"] == original_chunk.chunk_index
            assert chunk_dict["order_in_file"] == original_chunk.order_in_file
            assert chunk_dict["tags"] == original_chunk.tags
            assert chunk_dict["token_count"] == original_chunk.token_count
    
    def test_chunk_consistency_across_runs(self):
        """Test that chunking produces consistent results across multiple runs."""
        md_file = DEFAULT_OUTPUT_DIR / "H2020_EUROSEL.md"
        
        if not md_file.exists():
            pytest.skip(f"Test file {md_file} does not exist")
        
        metadata = load_metadata(md_file)
        
        # Run chunking twice
        chunks1 = create_chunks(md_file, metadata)
        chunks2 = create_chunks(md_file, metadata)
        
        # Should produce same number of chunks
        assert len(chunks1) == len(chunks2), "Should produce same number of chunks"
        
        # Should produce same chunks (compare key fields)
        for c1, c2 in zip(chunks1, chunks2):
            assert c1.section_number == c2.section_number
            assert c1.section_title == c2.section_title
            assert c1.chunk_index == c2.chunk_index
            assert c1.order_in_file == c2.order_in_file
            assert c1.token_count == c2.token_count
            assert c1.tags == c2.tags
    
    def test_chunk_section_coverage(self):
        """Test that chunks cover all sections with content."""
        md_file = DEFAULT_OUTPUT_DIR / "H2020_EUROSEL.md"
        
        if not md_file.exists():
            pytest.skip(f"Test file {md_file} does not exist")
        
        metadata = load_metadata(md_file)
        chunks = create_chunks(md_file, metadata)
        
        if len(chunks) == 0:
            pytest.skip("No chunks created from test file")
        
        # Get unique sections
        sections = {chunk.section_number for chunk in chunks}
        
        # Should have chunks from multiple sections
        assert len(sections) > 1, "Should have chunks from multiple sections"
        
        # Verify section 3.1 has chunks (should always have content)
        section_3_1_chunks = [c for c in chunks if c.section_number == "3.1"]
        # Note: This might be empty if INCLUDE_SECTION_CONTENT=False
        # But if it exists, it should have proper tags
        if section_3_1_chunks:
            assert len(section_3_1_chunks) > 0
            assert "#@WRK-PLA-WP@#" in section_3_1_chunks[0].tags

