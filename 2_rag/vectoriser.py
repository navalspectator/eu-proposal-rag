"""Vectorization and LanceDB storage for proposal chunks.

Generates embeddings using sentence-transformers and stores in LanceDB.
"""

import numpy as np
import pyarrow as pa
from pathlib import Path
from typing import List, Optional, Sequence

try:
    import lancedb  # type: ignore
except ImportError:  # pragma: no cover - exercised via tests that skip when missing
    lancedb = None

try:
    from sentence_transformers import SentenceTransformer
except ImportError:  # pragma: no cover - exercised via tests that skip when missing
    SentenceTransformer = None

from config import (
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_DEVICE,
    EMBEDDING_MODEL,
    VECTOR_DB_PATH,
    CHUNKING_ENABLED,
    VECTORS_ENABLED,
)
from chunker import Chunk
from logging_setup import get_logger

logger = get_logger(__name__)

# Global model instance
_model: Optional[SentenceTransformer] = None


def _normalize_embeddings(embeddings: Sequence[Sequence[float]]) -> np.ndarray:
    """Normalize embeddings into a 2D float32 numpy array with consistent dimensions."""
    arr = np.asarray(embeddings)
    if arr.ndim != 2 or arr.dtype == object:
        raise ValueError("Embeddings must be a 2D array with consistent vector lengths")
    return arr.astype(np.float32, copy=False)


def initialize_model(
    model_name: str = EMBEDDING_MODEL,
    device: str = EMBEDDING_DEVICE,
) -> SentenceTransformer:
    """Initialize or get the embedding model.
    
    Args:
        model_name: Name of the sentence-transformers model
        
    Returns:
        SentenceTransformer instance
    """
    if SentenceTransformer is None:
        raise ImportError(
            "sentence-transformers is required for embedding generation. Install sentence-transformers to enable embeddings."
        )

    global _model
    if _model is None:
        logger.info(f"Loading embedding model: {model_name} (device={device})")
        _model = SentenceTransformer(model_name, trust_remote_code=True, device=device)
        logger.info(f"Model loaded. Embedding dimension: {_model.get_sentence_embedding_dimension()}")
    return _model


def generate_embeddings(chunks: List[Chunk], batch_size: int = EMBEDDING_BATCH_SIZE) -> np.ndarray:
    """Generate embeddings for chunks in batches.
    
    Args:
        chunks: List of Chunk objects
        batch_size: Batch size for embedding generation
        
    Returns:
        List of numpy arrays (embeddings)
    """
    if not chunks:
        return []
    
    model = initialize_model()
    texts = [chunk.text for chunk in chunks]
    
    logger.info(f"Generating embeddings for {len(chunks)} chunks (batch_size={batch_size})")
    
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=True,
        convert_to_numpy=True
    )
    
    embeddings = _normalize_embeddings(embeddings)
    logger.info(f"Generated {embeddings.shape[0]} embeddings with dimension {embeddings.shape[1]}")
    return embeddings


def create_lancedb_table(table_path: Path, chunks: List[Chunk], embeddings: Sequence[Sequence[float]]) -> None:
    """Create or update LanceDB table with chunks and embeddings.
    
    Args:
        table_path: Path to LanceDB table directory
        chunks: List of Chunk objects
        embeddings: List of embedding arrays
    """
    if lancedb is None:
        raise ImportError("lancedb is required for vector storage. Install lancedb to enable LanceDB output.")

    if not chunks or embeddings.size == 0:
        logger.warning("No chunks or embeddings to store")
        return
    
    embeddings = _normalize_embeddings(embeddings)
    if len(chunks) != embeddings.shape[0]:
        raise ValueError(f"Mismatch: {len(chunks)} chunks but {embeddings.shape[0]} embeddings")
    
    # Ensure directory exists
    table_path.mkdir(parents=True, exist_ok=True)
    
    # Get embedding dimension
    embedding_dim = embeddings.shape[1]
    
    # Create schema
    schema = pa.schema([
        pa.field("vector", pa.list_(pa.float32(), embedding_dim)),
        pa.field("text", pa.string()),
        pa.field("proposal_name", pa.string()),
        pa.field("proposal_id", pa.string()),
        pa.field("section_number", pa.string()),
        pa.field("section_title", pa.string()),
        pa.field("program", pa.string()),
        pa.field("chunk_index", pa.int32()),
        pa.field("order_in_file", pa.int32()),
        pa.field("tags", pa.list_(pa.string())),
        pa.field("token_count", pa.int32()),
    ])
    
    # Prepare data
    data = []
    for chunk, embedding in zip(chunks, embeddings):
        data.append({
            "vector": embedding.tolist(),
            "text": chunk.text,
            "proposal_name": chunk.proposal_name,
            "proposal_id": chunk.proposal_id,
            "section_number": chunk.section_number,
            "section_title": chunk.section_title,
            "program": chunk.program,
            "chunk_index": chunk.chunk_index,
            "order_in_file": chunk.order_in_file,
            "tags": chunk.tags,
            "token_count": chunk.token_count,
        })
    
    # Connect to LanceDB
    db = lancedb.connect(str(table_path))
    table_name = "proposal_chunks"
    
    # Check if table exists
    if table_name in db.table_names():
        table = db.open_table(table_name)
        logger.info(f"Table {table_name} exists, checking for existing chunks...")

        existing_schema = table.schema
        vector_field = existing_schema.field("vector")
        existing_dim = (
            vector_field.type.list_size
            if pa.types.is_fixed_size_list(vector_field.type)
            else None
        )
        if existing_dim is not None and existing_dim != embedding_dim:
            raise ValueError(
                "Embedding dimension mismatch with existing table: "
                f"expected {existing_dim}, got {embedding_dim}. "
                "Rebuild the table or use the same embedding model."
            )
        
        # Get unique proposal_ids in new data
        new_proposal_ids = {chunk.proposal_id for chunk in chunks}
        
        # Delete existing chunks for these proposals (re-chunking scenario)
        for proposal_id in new_proposal_ids:
            table.delete(f"proposal_id = '{proposal_id}'")
            logger.info(f"Deleted existing chunks for proposal_id: {proposal_id}")
        
        # Insert new chunks
        table.add(data)
        logger.info(f"Added {len(data)} chunks to existing table")
    else:
        # Table doesn't exist, create it
        logger.info(f"Creating new table: {table_name}")
        db.create_table(table_name, data, schema=schema)
        logger.info(f"Created table with {len(data)} chunks")


def vectorise_proposal(md_path: Path, metadata, chunks: Optional[List[Chunk]] = None) -> None:
    """Vectorize a proposal markdown file.
    
    Args:
        md_path: Path to markdown file
        metadata: ProposalMetadata object
        chunks: Optional pre-created chunks. If None, chunks will be created from md_path.
    """
    from chunker import create_chunks
    
    logger.info(f"Processing proposal: {md_path}")
    
    if chunks is None:
        # Check chunking flag
        if not CHUNKING_ENABLED:
            logger.info(f"Chunking disabled via CHUNKING_ENABLED flag. Skipping chunk creation and vectorization for {md_path}")
            return
        
        # Create chunks
        logger.info(f"Creating chunks for {md_path}")
        chunks = create_chunks(md_path, metadata)
        
        if not chunks:
            logger.warning(f"No chunks created from {md_path}")
            return
        
        logger.info(f"Created {len(chunks)} chunks from {md_path}")
    else:
        logger.info(f"Using {len(chunks)} pre-created chunks for {md_path}")
    
    # Check vectorization flag
    if not VECTORS_ENABLED:
        logger.info(f"Vectorization disabled via VECTORS_ENABLED flag. Skipping embedding generation and storage for {md_path}")
        return

    if lancedb is None:
        raise ImportError("lancedb is required for vector storage. Install lancedb to enable LanceDB output.")
    
    # Generate embeddings
    logger.info(f"Generating embeddings for {md_path}")
    embeddings = generate_embeddings(chunks)
    
    # Store in LanceDB
    create_lancedb_table(VECTOR_DB_PATH, chunks, embeddings)
    
    logger.info(f"Successfully vectorized proposal: {md_path} ({len(chunks)} chunks)")
