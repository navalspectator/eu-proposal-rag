"""Tests for YAML metadata loading and merging."""

import tempfile
from pathlib import Path
import pytest
import yaml

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))

from metadata_config import (
    ProposalMetadata,
    derive_metadata_from_path,
    load_metadata,
    merge_metadata,
    resolve_metadata_from_markdown,
    resolve_metadata_from_pdf,
)


def test_derive_metadata_from_path_h2020(tmp_path):
    """Test deriving metadata from H2020 PDF path."""
    # Create a mock H2020 directory structure
    h2020_dir = tmp_path / "H2020"
    h2020_dir.mkdir()
    pdf_path = h2020_dir / "test_proposal.pdf"
    pdf_path.touch()
    
    # Mock the config paths
    import metadata_config
    original_h2020 = metadata_config.DEFAULT_RAW_DIR_H2020
    metadata_config.DEFAULT_RAW_DIR_H2020 = h2020_dir
    
    try:
        metadata = derive_metadata_from_path(pdf_path)
        assert metadata.proposal_id == "test_proposal"
        assert metadata.proposal_name == "test_proposal"
        assert metadata.program == "h2020"
        assert metadata.call_id == ""
        assert metadata.proposal_type == ""
    finally:
        metadata_config.DEFAULT_RAW_DIR_H2020 = original_h2020


def test_derive_metadata_from_path_horizon_europe(tmp_path):
    """Test deriving metadata from Horizon Europe PDF path."""
    # Create a mock Horizon Europe directory structure
    he_dir = tmp_path / "Horizon_Europe"
    he_dir.mkdir()
    pdf_path = he_dir / "test_proposal.pdf"
    pdf_path.touch()
    
    # Mock the config paths
    import metadata_config
    original_he = metadata_config.DEFAULT_RAW_DIR_HORIZON_EUROPE
    metadata_config.DEFAULT_RAW_DIR_HORIZON_EUROPE = he_dir
    
    try:
        metadata = derive_metadata_from_path(pdf_path)
        assert metadata.proposal_id == "test_proposal"
        assert metadata.program == "horizon_europe"
    finally:
        metadata_config.DEFAULT_RAW_DIR_HORIZON_EUROPE = original_he


def test_merge_metadata():
    """Test merging auto and manual metadata."""
    auto = ProposalMetadata(
        proposal_id="auto_id",
        proposal_name="auto_name",
        call_id="",
        program="h2020"
    )
    
    manual = {
        "proposal_id": "manual_id",
        "call_id": "HORIZON-CL2-2024-DEMOCRACY-01",
        "proposal_type": "RIA"
    }
    
    merged = merge_metadata(auto, manual)
    assert merged.proposal_id == "manual_id"  # Manual takes precedence
    assert merged.proposal_name == "auto_name"  # Auto value kept
    assert merged.call_id == "HORIZON-CL2-2024-DEMOCRACY-01"
    assert merged.proposal_type == "RIA"
    assert merged.program == "h2020"


def test_load_metadata_yaml_exists(tmp_path):
    """Test loading metadata from existing YAML file."""
    # Create metadata directory and YAML file
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    yaml_path = metadata_dir / "test_proposal.yaml"
    
    yaml_content = {
        "proposal_id": "test_id",
        "proposal_name": "Test Proposal",
        "call_id": "HORIZON-CL2-2024-DEMOCRACY-01",
        "proposal_type": "RIA",
        "program": "horizon_europe"
    }
    
    with open(yaml_path, 'w', encoding='utf-8') as f:
        yaml.dump(yaml_content, f)
    
    # Create markdown file
    md_path = tmp_path / "test_proposal.md"
    md_path.write_text("# Test\n")
    
    # Mock METADATA_DIR
    import metadata_config
    original_dir = metadata_config.METADATA_DIR
    metadata_config.METADATA_DIR = metadata_dir
    
    try:
        metadata = load_metadata(md_path)
        assert metadata.proposal_id == "test_id"
        assert metadata.proposal_name == "Test Proposal"
        assert metadata.call_id == "HORIZON-CL2-2024-DEMOCRACY-01"
        assert metadata.proposal_type == "RIA"
        assert metadata.program == "horizon_europe"
    finally:
        metadata_config.METADATA_DIR = original_dir


def test_load_metadata_yaml_missing(tmp_path):
    """Test loading metadata when YAML file is missing."""
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    
    md_path = tmp_path / "test_proposal.md"
    md_path.write_text("# Test\n")
    
    # Mock METADATA_DIR
    import metadata_config
    original_dir = metadata_config.METADATA_DIR
    metadata_config.METADATA_DIR = metadata_dir
    
    try:
        metadata = load_metadata(md_path)
        assert metadata.proposal_id == "test_proposal"
        assert metadata.proposal_name == "test_proposal"
        assert metadata.call_id == ""
        assert metadata.proposal_type == ""
    finally:
        metadata_config.METADATA_DIR = original_dir


def test_load_metadata_empty_placeholders():
    """Test that missing optional fields return empty strings."""
    auto = ProposalMetadata(
        proposal_id="test",
        proposal_name="test"
    )
    
    assert auto.call_id == ""
    assert auto.proposal_type == ""
    assert auto.domain == ""
    assert auto.program == ""


def test_resolve_metadata_from_markdown_precedence(tmp_path):
    """Front matter should override YAML, with template filling empty fields."""
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    
    md_path = tmp_path / "test_proposal.md"
    md_path.write_text(
        """---
proposal_id: "fm_id"
call_id: "FM_CALL"
---

# Body
""",
        encoding="utf-8",
    )
    
    # Manual YAML overrides (lower precedence than front matter)
    yaml_path = metadata_dir / "test_proposal.yaml"
    yaml_path.write_text(
        yaml.dump({"proposal_id": "yaml_id", "proposal_type": "YAML_TYPE"}),
        encoding="utf-8",
    )
    
    template_data = {
        "by_id": {
            "test_proposal": {
                "domain": "TEMPLATE_DOMAIN",
                "program": "template_program",
            }
        },
        "by_name": {},
    }
    
    import metadata_config
    original_dir = metadata_config.METADATA_DIR
    metadata_config.METADATA_DIR = metadata_dir
    try:
        resolved, md_body = resolve_metadata_from_markdown(md_path, template_data)
    finally:
        metadata_config.METADATA_DIR = original_dir
    
    assert resolved.proposal_id == "fm_id"  # front matter wins
    assert resolved.call_id == "FM_CALL"  # front matter wins
    assert resolved.proposal_type == "YAML_TYPE"  # from manual YAML
    assert resolved.domain == "TEMPLATE_DOMAIN"  # template fills missing
    assert resolved.program == "template_program"  # template fills missing
    assert md_body.strip().startswith("# Body")  # front matter stripped


def test_resolve_metadata_from_pdf_precedence(tmp_path):
    """Manual YAML should override path-derived metadata, with template fallback."""
    h2020_dir = tmp_path / "H2020"
    h2020_dir.mkdir()
    pdf_path = h2020_dir / "proposal.pdf"
    pdf_path.touch()
    
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    yaml_path = metadata_dir / "proposal.yaml"
    yaml_path.write_text(
        yaml.dump({"proposal_id": "manual_id", "program": "manual_program"}),
        encoding="utf-8",
    )
    
    template_data = {
        "by_id": {
            "proposal": {"domain": "TEMPLATE_DOMAIN"}
        },
        "by_name": {},
    }
    
    import metadata_config
    original_h2020 = metadata_config.DEFAULT_RAW_DIR_H2020
    original_dir = metadata_config.METADATA_DIR
    metadata_config.DEFAULT_RAW_DIR_H2020 = h2020_dir
    metadata_config.METADATA_DIR = metadata_dir
    try:
        resolved = resolve_metadata_from_pdf(pdf_path, template_data)
    finally:
        metadata_config.DEFAULT_RAW_DIR_H2020 = original_h2020
        metadata_config.METADATA_DIR = original_dir
    
    assert resolved.proposal_id == "manual_id"  # manual overrides path
    assert resolved.program == "manual_program"  # manual overrides auto-detected program
    assert resolved.domain == "TEMPLATE_DOMAIN"  # template fills missing field
