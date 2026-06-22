"""Pure configuration constants - no side effects.

This module contains only configuration values and can be safely imported
without triggering any side effects like logging setup or directory creation.
"""

import os
from pathlib import Path
from typing import Dict

from utils import RegexPatterns

# Base paths - can be overridden by environment variables
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = Path(os.getenv("PDF_OUTPUT_DIR", str(REPO_ROOT / "1_data" / "processed" / "pdf_to_md")))

# Program-specific raw directories
PROPOSALS_BASE = REPO_ROOT / "1_data" / "raw" / "proposals"
DEFAULT_RAW_DIR_H2020 = Path(os.getenv("PDF_RAW_DIR_H2020", str(PROPOSALS_BASE / "H2020")))
DEFAULT_RAW_DIR_HORIZON_EUROPE = Path(os.getenv("PDF_RAW_DIR_HORIZON_EUROPE", str(PROPOSALS_BASE / "Horizon_Europe")))

# Backward compatibility - deprecated, use program-specific dirs instead
DEFAULT_RAW_DIR = Path(os.getenv("PDF_RAW_DIR", str(PROPOSALS_BASE)))

# Feature flags
USE_HEADINGS = True
USE_3_1_TABLE_CAPTIONS = True  # Controls table caption detection/writing (headings only)
USE_SECTION_3_TABLES = True  # Controls actual table content extraction from section 3
DETECT_WP_TABLES = True  # Controls WP detection/extraction (requires USE_SECTION_3_TABLES = True)
INCLUDE_SECTION_CONTENT = True
USE_LEVEL3_SECTION_1_HEADINGS = True
USE_LEVEL3_SECTION_2_HEADINGS = True

# Pipeline stage feature flags
EXTRACTION_ENABLED = True
CHUNKING_ENABLED = False
VECTORS_ENABLED = False

# Detection thresholds - can be overridden by environment variables
COMMON_LINE_THRESHOLD = float(os.getenv("COMMON_LINE_THRESHOLD", "0.6"))
WP_LOOKAHEAD_LIMIT = int(os.getenv("WP_LOOKAHEAD_LIMIT", "12"))

# Work package detection confidence thresholds
WP_DETECTION_CONFIDENCE: Dict[str, float] = {
    "caption": 0.98,
    "table_structure": 0.85,
    "semantic_block": 0.75,
    "semantic_header": 0.72,
}

# Backward compatibility - expose commonly used patterns
TABLE_3_1_CAPTION_RE = RegexPatterns.TABLE_3_1_CAPTION

# Logging configuration (values only - no setup)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_DIR = Path(os.getenv("LOG_DIR", str(REPO_ROOT / "logs")))

# Chunking configuration
CHUNK_MAX_TOKENS = int(os.getenv("CHUNK_MAX_TOKENS", "1250"))
CHUNK_MIN_TOKENS = int(os.getenv("CHUNK_MIN_TOKENS", "50"))  # Avoid tiny fragments

# Vectorization configuration
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-ai/nomic-embed-text-v1.5")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "2"))
VECTOR_DB_PATH = Path(os.getenv("VECTOR_DB_PATH", str(REPO_ROOT / "1_data" / "processed" / "vectors")))

# Metadata configuration
METADATA_DIR = Path(os.getenv("METADATA_DIR", str(REPO_ROOT / "1_data" / "processed" / "metadata")))
METADATA_TEMPLATE_FILE = METADATA_DIR / "proposals_metadata.yaml"

# Chunks output directory
CHUNKS_OUTPUT_DIR = Path(os.getenv("CHUNKS_OUTPUT_DIR", str(REPO_ROOT / "1_data" / "processed" / "chunks")))

# Token counting
TOKEN_ENCODING = "cl100k_base"  # For tiktoken (GPT-4 compatible)

# Retriever API Authentication
RETRIEVER_API_KEY = os.getenv("RETRIEVER_API_KEY", "EXAMPLE_YOUR_API_KEY")
