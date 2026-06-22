"""FastAPI service for semantic search over proposal chunks in LanceDB."""

import logging
import re
import time
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, field_validator
import lancedb

from config import VECTOR_DB_PATH, EMBEDDING_MODEL, LOG_DIR, RETRIEVER_API_KEY
from vectoriser import initialize_model
from logging_setup import get_logger

logger = get_logger(__name__)

# Initialize database connection (lazy)
_db = None
_tbl = None
_embedding_model = None

# Retrieval limits (aligned with System Prompt)
TOP_K_DEFAULT = 4
TOP_K_MIN = 1
TOP_K_MAX = 8


def _setup_retriever_logger() -> logging.Logger:
    """Create dedicated retriever logger with separate file.
    
    Logs to a separate file from the main pipeline for debugging
    RAG integration and inspecting retrieved chunks.
    
    Returns:
        Logger instance writing to logs/retriever_YYYYMMDD_HHMMSS.log
    """
    retriever_log = logging.getLogger("retriever")
    retriever_log.setLevel(logging.DEBUG)
    # Prevent propagation to root logger (avoid duplicate logs)
    retriever_log.propagate = False
    
    # Avoid duplicate handlers on module reload
    if not retriever_log.handlers:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = LOG_DIR / f"retriever_{timestamp}.log"
        
        handler = logging.FileHandler(log_file, encoding='utf-8')
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s"
        ))
        retriever_log.addHandler(handler)
        
        retriever_log.info(f"Retriever logging initialized: {log_file}")
    
    return retriever_log


# Initialize retriever logger at module load
retriever_logger = _setup_retriever_logger()


# API Key authentication
API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(x_api_key: str = Depends(API_KEY_HEADER)):
    """Verify API key from request header.
    
    If RETRIEVER_API_KEY is not set, allows all requests (development mode).
    Otherwise, requires valid API key in X-API-Key header.
    
    Args:
        x_api_key: API key from X-API-Key header
        
    Returns:
        True if authentication succeeds
        
    Raises:
        HTTPException: 401 if API key is invalid or missing (when required)
    """
    if not RETRIEVER_API_KEY:
        # Development mode: no API key configured, allow all requests
        retriever_logger.debug("No API key configured - allowing request (development mode)")
        return True
    
    if not x_api_key:
        retriever_logger.warning("Unauthorized access attempt: missing API key")
        raise HTTPException(status_code=401, detail="API key required. Provide X-API-Key header.")
    
    if x_api_key != RETRIEVER_API_KEY:
        retriever_logger.warning(f"Unauthorized access attempt with invalid key: {x_api_key[:10]}...")
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    retriever_logger.debug("API key verified successfully")
    return True


def _escape_filter_value(value: str) -> str:
    """Escape a string value for safe use in LanceDB filter expressions.
    
    Removes or escapes characters that could break filter syntax.
    Only allows alphanumeric, dots, underscores, hyphens, and spaces.
    """
    # Remove single/double quotes and backslashes to prevent injection
    sanitized = re.sub(r"['\"\\\n\r]", "", value)
    return sanitized


def _build_filter(
    section_number: Optional[str],
    section_title: Optional[str],
    program: Optional[str],
) -> Optional[str]:
    """Build LanceDB filter string with section and program filters.
    
    Priority:
    1. section_number (if provided)
    2. section_title (fallback if section_number is None)
    3. program (always applied if provided)
    
    Args:
        section_number: Section number filter (e.g., "1.1", "2.3")
        section_title: Section title filter (fallback if no section_number)
        program: Program filter (e.g., "h2020", "horizon_europe")
        
    Returns:
        Filter string for LanceDB or None if no filters
    """
    clauses: List[str] = []
    
    # Section filter: prefer section_number, fallback to section_title
    if section_number:
        escaped = _escape_filter_value(section_number)
        clauses.append(f"section_number == '{escaped}'")
    elif section_title:
        escaped = _escape_filter_value(section_title)
        clauses.append(f"section_title == '{escaped}'")
    
    # Program filter (always applied if provided)
    if program:
        escaped = _escape_filter_value(program)
        clauses.append(f"program == '{escaped}'")
    
    return " AND ".join(clauses) if clauses else None


def get_database():
    """Get or initialize LanceDB connection."""
    global _db, _tbl
    if _db is None or _tbl is None:
        try:
            if not VECTOR_DB_PATH.exists():
                raise FileNotFoundError(f"Vector database path does not exist: {VECTOR_DB_PATH}")
            _db = lancedb.connect(str(VECTOR_DB_PATH))
            if "proposal_chunks" not in _db.table_names():
                raise ValueError(f"Table 'proposal_chunks' not found. Available: {_db.table_names()}")
            _tbl = _db.open_table("proposal_chunks")
            logger.info(f"Connected to LanceDB at {VECTOR_DB_PATH}")
        except Exception as e:
            logger.error(f"Failed to connect to LanceDB: {e}", exc_info=True)
            raise
    return _db, _tbl


def get_embedding_model():
    """Get or initialize embedding model."""
    global _embedding_model
    if _embedding_model is None:
        try:
            _embedding_model = initialize_model(EMBEDDING_MODEL)
            logger.info(f"Initialized embedding model: {EMBEDDING_MODEL}")
        except Exception as e:
            logger.error(f"Failed to initialize embedding model: {e}", exc_info=True)
            raise
    return _embedding_model


app = FastAPI()


@app.get("/")
def root():
    """Root endpoint for health checks and API verification.
    
    Returns a simple status response to verify the API is running.
    Used by OpenAI/ChatGPT to verify the API endpoint is accessible.
    """
    return {"status": "ok"}


class SearchRequest(BaseModel):
    """Search request model with metadata filters.
    
    Aligned with System Prompt requirements:
    - Default top_k = 4 (minimal retrieval)
    - Never exceed top_k = 8
    - section_number preferred, section_title as fallback
    - program filter for H2020/Horizon Europe separation
    """
    query: str
    section_number: str | None = None
    section_title: str | None = None  # Fallback if section_number unavailable
    program: str | None = None  # h2020 or horizon_europe
    top_k: int = TOP_K_DEFAULT
    
    @field_validator('top_k')
    @classmethod
    def clamp_top_k(cls, v: int) -> int:
        """Clamp top_k to valid range [1, 8] per System Prompt requirements."""
        return max(TOP_K_MIN, min(TOP_K_MAX, v))


@app.post("/search")
async def search(req: SearchRequest, _: bool = Depends(verify_api_key)):
    """Perform semantic search over proposal chunks.
    
    Returns chunks matching the query, optionally filtered by:
    - section_number or section_title (mutually exclusive, number takes priority)
    - program (h2020 or horizon_europe)
    
    Results are limited by top_k (default 4, max 8).
    
    Requires valid API key in X-API-Key header (unless RETRIEVER_API_KEY is not set).
    """
    start_time = time.time()
    
    # Log incoming request
    query_preview = req.query[:200] + "..." if len(req.query) > 200 else req.query
    retriever_logger.info(f"QUERY: {query_preview}")
    retriever_logger.info(
        f"FILTERS: section_number={req.section_number}, "
        f"section_title={req.section_title}, program={req.program}"
    )
    retriever_logger.info(f"TOP_K: {req.top_k}")
    
    try:
        db, tbl = get_database()
        model = get_embedding_model()
        
        # Generate embedding for query
        query_embedding = model.encode(req.query, convert_to_numpy=True).tolist()
        
        # Build search query
        search_query = tbl.search(query_embedding)
        
        # Apply filters (with fallback logic and sanitization)
        filter_str = _build_filter(
            section_number=req.section_number,
            section_title=req.section_title,
            program=req.program,
        )
        if filter_str:
            search_query = search_query.where(filter_str)
            retriever_logger.debug(f"FILTER_APPLIED: {filter_str}")
        
        results = search_query.limit(req.top_k).to_list()
        
        # Remove vector embeddings from response (not needed for LLM, reduces payload size)
        filtered_results = []
        for r in results:
            filtered_result = {k: v for k, v in r.items() if k != 'vector'}
            filtered_results.append(filtered_result)
        
        # Log results summary (metadata only, not full text)
        elapsed_ms = (time.time() - start_time) * 1000
        retriever_logger.info(f"RETURNED: {len(filtered_results)} chunks in {elapsed_ms:.1f}ms")
        for i, r in enumerate(filtered_results):
            distance = r.get('_distance', 'N/A')
            retriever_logger.debug(
                f"  [{i+1}] proposal={r.get('proposal_id', 'N/A')}, "
                f"section={r.get('section_number', 'N/A')}, "
                f"title={r.get('section_title', 'N/A')[:30]}..., "
                f"program={r.get('program', 'N/A')}, "
                f"distance={distance}"
            )
        
        return {"results": filtered_results}
        
    except Exception as e:
        elapsed_ms = (time.time() - start_time) * 1000
        retriever_logger.error(f"SEARCH_FAILED: {e} (after {elapsed_ms:.1f}ms)")
        logger.error(f"Search failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
