"""Tests for vectoriser module."""
import tempfile
from pathlib import Path
from unittest.mock import MagicMock
import pytest
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "2_rag"))

import vectoriser as vectoriser_module

try:
    import lancedb  # type: ignore
except ImportError:
    lancedb = None

from chunker import Chunk
from vectoriser import (
    create_lancedb_table,
    generate_embeddings,
    initialize_model,
    vectorise_proposal,
)
from metadata_config import ProposalMetadata


@pytest.fixture(autouse=True)
def mock_embedding_model(monkeypatch):
    """Provide a lightweight fake embedding model to avoid network downloads."""
    fake_model = MagicMock()
    fake_model.get_sentence_embedding_dimension.return_value = 3

    def _fake_encode(texts, batch_size=None, show_progress_bar=None, convert_to_numpy=None):
        return np.array([[0.1, 0.2, 0.3] for _ in texts])

    fake_model.encode.side_effect = _fake_encode
    monkeypatch.setattr("vectoriser.initialize_model", lambda model_name=None: fake_model)
    monkeypatch.setattr(sys.modules[__name__], "initialize_model", lambda model_name=None: fake_model)
    return fake_model


def test_embedding_generation():
    """Test generating embeddings for sample chunks."""
    chunks = [
        Chunk(
            text="This is a test chunk.",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=0,
            tags=[],
            token_count=10
        ),
        Chunk(
            text="This is another test chunk.",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="1.2",
            section_title="Methodology",
            chunk_index=0,
            order_in_file=1,
            tags=[],
            token_count=10
        ),
    ]
    
    embeddings = generate_embeddings(chunks, batch_size=2)
    
    assert isinstance(embeddings, np.ndarray)
    assert embeddings.shape[0] == len(chunks)
    assert embeddings.shape[1] > 0


def test_batch_processing():
    """Test that batch embedding works correctly."""
    # Create many chunks to test batching
    chunks = [
        Chunk(
            text=f"This is test chunk number {i}.",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=i,
            order_in_file=i,
            tags=[],
            token_count=10
        )
        for i in range(10)
    ]
    
    embeddings = generate_embeddings(chunks, batch_size=3)
    
    assert isinstance(embeddings, np.ndarray)
    assert embeddings.shape[0] == len(chunks)
    assert embeddings.shape[1] > 0


@pytest.mark.skipif(lancedb is None, reason="lancedb not installed")
def test_lancedb_table_creation():
    """Test creating LanceDB table with metadata."""
    chunks = [
        Chunk(
            text="Test chunk 1",
            proposal_name="Test Proposal",
            proposal_id="test_1",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=0,
            tags=["#@PRJ-OBJ-PO@#"],
            token_count=10
        ),
        Chunk(
            text="Test chunk 2",
            proposal_name="Test Proposal",
            proposal_id="test_1",
            section_number="1.2",
            section_title="Methodology",
            chunk_index=0,
            order_in_file=1,
            tags=["#@CON-MET-CM@#"],
            token_count=10
        ),
    ]
    
    embeddings = generate_embeddings(chunks)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        table_path = Path(temp_dir) / "test_vectors"
        table_path.mkdir(parents=True)
        
        create_lancedb_table(table_path, chunks, embeddings)

        # Verify table was created
        db = lancedb.connect(str(table_path))
        table = db.open_table("proposal_chunks")
        
        # Query table
        results = table.search().limit(10).to_pandas()
        assert len(results) == len(chunks)
        assert "proposal_id" in results.columns
        assert "section_number" in results.columns
        assert "text" in results.columns


@pytest.mark.skipif(lancedb is None, reason="lancedb not installed")
def test_metadata_filtering():
    """Test querying by section_number, proposal_name, etc."""
    chunks = [
        Chunk(
            text="Chunk from section 1.1",
            proposal_name="Proposal A",
            proposal_id="prop_a",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=0,
            tags=[],
            token_count=10
        ),
        Chunk(
            text="Chunk from section 1.2",
            proposal_name="Proposal A",
            proposal_id="prop_a",
            section_number="1.2",
            section_title="Methodology",
            chunk_index=0,
            order_in_file=1,
            tags=[],
            token_count=10
        ),
        Chunk(
            text="Chunk from proposal B",
            proposal_name="Proposal B",
            proposal_id="prop_b",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=2,
            tags=[],
            token_count=10
        ),
    ]
    
    embeddings = generate_embeddings(chunks)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        table_path = Path(temp_dir) / "test_vectors"
        table_path.mkdir(parents=True)
        
        create_lancedb_table(table_path, chunks, embeddings)

        db = lancedb.connect(str(table_path))
        table = db.open_table("proposal_chunks")
        
        # Filter by section_number
        results = table.search().where("section_number = '1.1'").limit(10).to_pandas()
        assert len(results) == 2
        assert all(results["section_number"] == "1.1")
        
        # Filter by proposal_id
        results = table.search().where("proposal_id = 'prop_a'").limit(10).to_pandas()
        assert len(results) == 2
        assert all(results["proposal_id"] == "prop_a")


@pytest.mark.skipif(
    vectoriser_module.SentenceTransformer is None,
    reason="sentence-transformers not installed",
)
def test_vector_dimension():
    """Test that embedding dimensions match model."""
    model = initialize_model()
    expected_dim = model.get_sentence_embedding_dimension()
    
    chunks = [
        Chunk(
            text="Test chunk",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=0,
            tags=[],
            token_count=10
        ),
    ]
    
    embeddings = generate_embeddings(chunks)
    
    assert embeddings.shape == (1, expected_dim)


@pytest.mark.skipif(lancedb is None, reason="lancedb not installed")
def test_end_to_end_vectorisation(tmp_path, monkeypatch):
    """Test full pipeline: chunks → embeddings → storage."""
    md_content = """# 1 Excellence
Some content for testing.

## 1.1 Objectives
Objective content here.
"""
    metadata = ProposalMetadata(
        proposal_id="test_e2e",
        proposal_name="E2E Test Proposal"
    )

    # Ensure pipeline features are enabled and outputs stay within tmp_path
    vectors_root = tmp_path / "vectors"
    table_path = vectors_root
    monkeypatch.setattr("vectoriser.CHUNKING_ENABLED", True)
    monkeypatch.setattr("vectoriser.VECTORS_ENABLED", True)
    monkeypatch.setattr("vectoriser.VECTOR_DB_PATH", table_path)

    md_path = tmp_path / "test.md"
    md_path.write_text(md_content)

    from metadata_config import load_metadata

    metadata_loaded = load_metadata(md_path)
    vectorise_proposal(md_path, metadata_loaded)

    db = lancedb.connect(str(vectors_root))
    table = db.open_table("proposal_chunks")
    results = table.search().limit(10).to_pandas()
    assert len(results) > 0


@pytest.mark.skipif(lancedb is None, reason="lancedb not installed")
def test_retrieval_by_section():
    """Test retrieving chunks filtered by section."""
    chunks = [
        Chunk(
            text="Section 1.1 content",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=0,
            tags=[],
            token_count=10
        ),
        Chunk(
            text="Section 2.1 content",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="2.1",
            section_title="Impact",
            chunk_index=0,
            order_in_file=1,
            tags=[],
            token_count=10
        ),
    ]
    
    embeddings = generate_embeddings(chunks)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        table_path = Path(temp_dir) / "test_vectors"
        table_path.mkdir(parents=True)
        
        create_lancedb_table(table_path, chunks, embeddings)

        db = lancedb.connect(str(table_path))
        table = db.open_table("proposal_chunks")
        
        # Retrieve only section 1.1
        results = table.search().where("section_number = '1.1'").limit(10).to_pandas()
        assert len(results) == 1
        assert results.iloc[0]["section_number"] == "1.1"
        assert "Section 1.1 content" in results.iloc[0]["text"]


@pytest.mark.skipif(lancedb is None, reason="lancedb not installed")
def test_re_chunking():
    """Test handling re-chunking (delete old, insert new)."""
    chunks1 = [
        Chunk(
            text="Original chunk",
            proposal_name="Test",
            proposal_id="test_1",
            section_number="1.1",
            section_title="Objectives",
            chunk_index=0,
            order_in_file=0,
            tags=[],
            token_count=10
        ),
    ]
    
    embeddings1 = generate_embeddings(chunks1)
    
    with tempfile.TemporaryDirectory() as temp_dir:
        table_path = Path(temp_dir) / "test_vectors"
        table_path.mkdir(parents=True)
        
        # First insertion
        create_lancedb_table(table_path, chunks1, embeddings1)

        db = lancedb.connect(str(table_path))
        table = db.open_table("proposal_chunks")
        
        # Verify first insertion
        results = table.search().where("proposal_id = 'test_1'").limit(10).to_pandas()
        assert len(results) == 1
        
        # Re-chunk with new chunks
        chunks2 = [
            Chunk(
                text="Updated chunk 1",
                proposal_name="Test",
                proposal_id="test_1",
                section_number="1.1",
                section_title="Objectives",
                chunk_index=0,
                order_in_file=0,
                tags=[],
                token_count=10
            ),
            Chunk(
                text="Updated chunk 2",
                proposal_name="Test",
                proposal_id="test_1",
                section_number="1.1",
                section_title="Objectives",
                chunk_index=1,
                order_in_file=1,
                tags=[],
                token_count=10
            ),
        ]
        
        embeddings2 = generate_embeddings(chunks2)
        
        # Re-insert (should delete old and insert new)
        create_lancedb_table(table_path, chunks2, embeddings2)
        
        # Verify re-chunking
        results = table.search().where("proposal_id = 'test_1'").limit(10).to_pandas()
        assert len(results) == 2
        assert all("Updated chunk" in text for text in results["text"])
