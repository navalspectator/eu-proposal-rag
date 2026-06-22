"""Tests for chunker front matter parsing and WP overrides."""

import tempfile
from pathlib import Path
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))

from chunker import (
    Chunk,
    create_chunks,
)
from metadata_config import ProposalMetadata, parse_front_matter, resolve_metadata_from_markdown


def test_parse_front_matter_with_yaml():
    """Test parsing YAML front matter from markdown."""
    md_content = """---
proposal_id: "test_id"
call_id: "HORIZON-CL2-2024-DEMOCRACY-01"
program: "horizon_europe"
---

# 1 Excellence

## 1.1 Objectives
Some content here.
"""
    metadata_dict, md_body = parse_front_matter(md_content)
    
    assert metadata_dict["proposal_id"] == "test_id"
    assert metadata_dict["call_id"] == "HORIZON-CL2-2024-DEMOCRACY-01"
    assert metadata_dict["program"] == "horizon_europe"
    assert "# 1 Excellence" in md_body
    assert "---" not in md_body


def test_parse_front_matter_without_yaml():
    """Test parsing markdown without front matter."""
    md_content = """# 1 Excellence

## 1.1 Objectives
Some content here.
"""
    metadata_dict, md_body = parse_front_matter(md_content)
    
    assert metadata_dict == {}
    assert md_body == md_content


def test_parse_front_matter_malformed_yaml():
    """Test parsing markdown with malformed YAML front matter."""
    md_content = """---
proposal_id: "test_id"
invalid: yaml: content: [unclosed
---

# 1 Excellence
"""
    metadata_dict, md_body = parse_front_matter(md_content)
    
    # Should return empty dict and original content on error
    assert metadata_dict == {}
    assert md_body == md_content


def test_create_chunks_with_front_matter(tmp_path):
    """Test creating chunks from markdown with front matter."""
    md_content = """---
proposal_id: "front_matter_id"
proposal_name: "Front Matter Proposal"
program: "horizon_europe"
---

# 1 Excellence

## 1.1 Objectives and ambition
This is some content for section 1.1.
"""
    md_path = tmp_path / "test.md"
    md_path.write_text(md_content, encoding='utf-8')
    
    # Resolve metadata using the centralized resolver
    metadata, md_body = resolve_metadata_from_markdown(md_path)
    
    chunks = create_chunks(md_path, metadata, md_body)
    
    # Resolved metadata should reflect front matter values
    assert len(chunks) > 0
    assert chunks[0].proposal_id == "front_matter_id"
    assert chunks[0].proposal_name == "Front Matter Proposal"


def test_create_chunks_use_resolved_metadata(tmp_path):
    """Chunker should use pre-resolved metadata without altering it."""
    md_content = """---
proposal_id: "front_matter_id"
call_id: "HORIZON-CL2-2024-DEMOCRACY-01"
---

# 1 Excellence

## 1.1 Objectives
Content here.
"""
    md_path = tmp_path / "test.md"
    md_path.write_text(md_content, encoding='utf-8')
    
    resolved_metadata, md_body = resolve_metadata_from_markdown(md_path)
    chunks = create_chunks(md_path, resolved_metadata, md_body)
    
    # Chunker should simply attach the resolved metadata
    assert len(chunks) > 0
    assert chunks[0].proposal_id == "front_matter_id"
    assert chunks[0].proposal_name == md_path.stem  # Falls back to filename when name is absent
