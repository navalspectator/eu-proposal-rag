"""CLI entry point for chunking and vectorization.

Processes markdown files: loads metadata, creates chunks, generates embeddings, stores in LanceDB.
"""

from config import CHUNKS_OUTPUT_DIR, DEFAULT_OUTPUT_DIR, VECTOR_DB_PATH, CHUNKING_ENABLED, VECTORS_ENABLED
from logging_setup import setup_logging, get_logger
from metadata_config import load_metadata_template, resolve_metadata_from_markdown
from chunker import create_chunks, export_chunks_to_jsonl
from vectoriser import vectorise_proposal


def main() -> None:
    """Entry point: iterate markdown files, chunk and vectorize."""
    log_file = setup_logging(console=True)
    logger = get_logger(__name__)
    
    # Ensure directories exist
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    VECTOR_DB_PATH.mkdir(parents=True, exist_ok=True)
    CHUNKS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Check if chunking or vectorization is enabled
    if not CHUNKING_ENABLED and not VECTORS_ENABLED:
        logger.info("Both chunking and vectorization are disabled via feature flags")
        print("Both chunking and vectorization are disabled. Set CHUNKING_ENABLED=True or VECTORS_ENABLED=True in config.py to enable.")
        return
    
    # Find all markdown files
    md_files = list(DEFAULT_OUTPUT_DIR.glob("*.md"))
    logger.info(f"Found {len(md_files)} markdown files to process")
    
    if not md_files:
        logger.warning(f"No markdown files found in {DEFAULT_OUTPUT_DIR}")
        print(f"No markdown files found in {DEFAULT_OUTPUT_DIR}")
        return
    
    processed = 0
    failed = 0
    
    # Load template once for the session
    template_data = load_metadata_template()
    
    for md_path in md_files:
        try:
            logger.info(f"Processing: {md_path.name}")
            
            # Load metadata
            metadata, md_body = resolve_metadata_from_markdown(md_path, template_data)
            logger.info(f"Resolved metadata: proposal_id={metadata.proposal_id}, proposal_name={metadata.proposal_name}")
            
            # Create chunks if chunking is enabled
            chunks = None
            if CHUNKING_ENABLED:
                chunks = create_chunks(md_path, metadata, md_body)
                if chunks:
                    # Export to JSONL
                    jsonl_path = CHUNKS_OUTPUT_DIR / f"{md_path.stem}_chunks.jsonl"
                    export_chunks_to_jsonl(chunks, jsonl_path)
                    logger.info(f"Exported {len(chunks)} chunks to {jsonl_path}")
            
            # Vectorize proposal (use pre-created chunks if available)
            vectorise_proposal(md_path, metadata, chunks=chunks)
            
            processed += 1
            print(f"✓ Processed: {md_path.name}")
            
        except Exception as exc:
            failed += 1
            logger.error(f"Failed to process {md_path.name}: {exc}", exc_info=True)
            print(f"✗ Failed: {md_path.name}: {exc}")
    
    logger.info(f"Processing complete. Processed: {processed}, Failed: {failed}")
    print(f"\nProcessing complete. Processed: {processed}, Failed: {failed}")
    print(f"Check logs at: {log_file}")


if __name__ == "__main__":
    main()
