import sys
from pathlib import Path

# Ensure the 2_rag modules are importable when running tests from repo root.
RAG_DIR = Path(__file__).resolve().parents[1] / "2_rag"
if str(RAG_DIR) not in sys.path:
    sys.path.insert(0, str(RAG_DIR))
