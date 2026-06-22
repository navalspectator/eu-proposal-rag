from pathlib import Path

from config import DEFAULT_OUTPUT_DIR, DEFAULT_RAW_DIR_H2020, DEFAULT_RAW_DIR_HORIZON_EUROPE, EXTRACTION_ENABLED, CHUNKING_ENABLED, CHUNKS_OUTPUT_DIR, METADATA_DIR, VECTORS_ENABLED, VECTOR_DB_PATH
from exceptions import PDFExtractionError, PDFReadError, MarkdownRenderingError
from logging_setup import setup_logging, get_logger
from markdown_cleaner import clean_markdown
from metadata_config import load_metadata_template, render_front_matter, resolve_metadata_from_pdf
from pipeline import run_pipeline


def main() -> None:
    """Entry point: setup logging, iterate PDFs, invoke pipeline, and write outputs."""
    # Set up logging explicitly when we need it
    log_file = setup_logging(console=True)
    logger = get_logger(__name__)

    if not EXTRACTION_ENABLED:
        logger.info("Extraction disabled via EXTRACTION_ENABLED flag")
        print("Extraction is disabled. Set EXTRACTION_ENABLED=True in config.py to enable.")
        return
    
    # Use program folders from config
    program_folders = [
        DEFAULT_RAW_DIR_HORIZON_EUROPE,
        DEFAULT_RAW_DIR_H2020,
    ]
    
    # Collect PDFs from all program folders
    pdf_files: list[Path] = []
    for folder in program_folders:
        if folder.exists():
            folder_pdfs = list(folder.glob("*.pdf"))
            pdf_files.extend(folder_pdfs)
            logger.info(f"Found {len(folder_pdfs)} PDF files in {folder}")
        else:
            logger.warning(f"Folder does not exist: {folder}")
    
    logger.info(f"Found {len(pdf_files)} PDF files total to process")

    if not pdf_files:
        logger.warning("No PDF files found in program folders")
        print("No PDF files found in program directories")
        return

    # Entry point: iterate PDFs, invoke pipeline, and write outputs.
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    if CHUNKING_ENABLED:
        CHUNKS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if VECTORS_ENABLED:
        VECTOR_DB_PATH.mkdir(parents=True, exist_ok=True)
    
    # Load template data once at start for use as fallback
    template_data = load_metadata_template()
    if template_data['by_id']:
        logger.info(f"Loaded metadata template with {len(template_data['by_id'])} proposals")

    for pdf_path in pdf_files:
        try:
            output_filename = pdf_path.stem + ".md"
            output_path = DEFAULT_OUTPUT_DIR / output_filename
            md, _, _ = run_pipeline(pdf_path)
            wrote_md = md is not None
            if wrote_md:
                try:
                    cleaned_md = clean_markdown(md)
                    
                    # Resolve metadata from PDF path with template fallback
                    final_metadata = resolve_metadata_from_pdf(pdf_path, template_data)
                    
                    # Prepend front matter to cleaned markdown
                    front_matter = render_front_matter(final_metadata)
                    final_md = front_matter + cleaned_md
                    
                    output_path.write_text(final_md, encoding="utf-8")
                    
                    # Run chunking if enabled
                    chunks = None
                    if CHUNKING_ENABLED:
                        try:
                            from chunker import create_chunks, export_chunks_to_jsonl
                            logger.info(f"Creating chunks for {output_path.name}")
                            chunks = create_chunks(output_path, final_metadata)
                            if chunks:
                                jsonl_path = CHUNKS_OUTPUT_DIR / f"{output_path.stem}_chunks.jsonl"
                                export_chunks_to_jsonl(chunks, jsonl_path)
                                logger.info(f"Exported {len(chunks)} chunks to {jsonl_path}")
                        except Exception as e:
                            logger.warning(f"Chunking failed for {output_path.name}: {e}", exc_info=True)
                            # Don't fail the entire extraction if chunking fails
                    
                    # Run vectorisation if enabled (use pre-created chunks if available)
                    if VECTORS_ENABLED:
                        try:
                            from vectoriser import vectorise_proposal
                            vectorise_proposal(output_path, final_metadata, chunks=chunks)
                        except Exception as e:
                            logger.warning(f"Vectorisation failed for {output_path.name}: {e}", exc_info=True)
                            # Don't fail the entire extraction if vectorisation fails
                except Exception as e:
                    raise MarkdownRenderingError(f"Failed to clean or write markdown: {e}", pdf_path=pdf_path) from e
            
            if wrote_md:
                print(f"✓ Processed: {pdf_path.name} -> {output_path.name}")
            else:
                print(f"✓ Processed: {pdf_path.name} (no Markdown file written)")
                
        except PDFReadError as exc:
            logger.error(f"PDF read error: {exc}")
            print(f"✗ Cannot read PDF {pdf_path.name}: {exc}")
        except MarkdownRenderingError as exc:
            logger.error(f"Markdown rendering error: {exc}")
            print(f"✗ Markdown processing failed for {pdf_path.name}: {exc}")
        except PDFExtractionError as exc:
            logger.error(f"PDF extraction error: {exc}", exc_info=True)
            print(f"✗ Extraction failed for {pdf_path.name}: {exc}")
        except Exception as exc:
            # Only truly unexpected errors should reach here
            logger.error(f"Unexpected error processing {pdf_path}: {exc}", exc_info=True)
            print(f"✗ Unexpected error processing {pdf_path.name}: {exc}")

    logger.info(f"Processing complete. Processed {len(pdf_files)} files.")
    print(f"\nProcessing complete. Check logs at: {log_file}")


if __name__ == "__main__":
    main()
