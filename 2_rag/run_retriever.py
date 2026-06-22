#!/usr/bin/env python3
"""Startup script for retriever API server.

This script sets up the Python path correctly so all imports work
when running the FastAPI server via uvicorn.
"""

import sys
from pathlib import Path

# Add 2_rag directory to Python path so imports work
rag_dir = Path(__file__).parent
if str(rag_dir) not in sys.path:
    sys.path.insert(0, str(rag_dir))

if __name__ == "__main__":
    import uvicorn
    # Use import string format to enable reload
    uvicorn.run("retriever:app", host="0.0.0.0", port=8000, reload=True)

