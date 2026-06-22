"""Single-PDF Horizon Europe extractor.

Runs the standard PDF -> Markdown pipeline for exactly one Horizon Europe PDF.
Enforces Horizon Europe input location and writes output to the configured
pdf_to_md directory only.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from config import DEFAULT_OUTPUT_DIR, DEFAULT_RAW_DIR_HORIZON_EUROPE, REPO_ROOT
from exceptions import PDFExtractionError, PDFReadError, MarkdownRenderingError
from logging_setup import setup_logging, get_logger
from markdown_cleaner import clean_markdown
from metadata_config import load_metadata_template, render_front_matter, resolve_metadata_from_pdf
from pipeline import run_pipeline


def _path_is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _validate_pdf_path(pdf_path: Path) -> None:
    if not pdf_path.exists():
        raise ValueError(f"PDF not found: {pdf_path}")
    if not pdf_path.is_file():
        raise ValueError(f"PDF path is not a file: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Input must be a .pdf file: {pdf_path}")

    if not _path_is_within(pdf_path, DEFAULT_RAW_DIR_HORIZON_EUROPE):
        raise ValueError(
            "PDF must be located under the Horizon Europe raw directory: "
            f"{DEFAULT_RAW_DIR_HORIZON_EUROPE}"
        )


def _validate_output_dir(output_dir: Path) -> None:
    allowed_root = (REPO_ROOT / "1_data" / "processed" / "pdf_to_md").resolve()
    output_resolved = output_dir.resolve()
    if output_resolved != allowed_root and not _path_is_within(output_resolved, allowed_root):
        raise ValueError(
            "Output directory must be within the allowed pdf_to_md folder: "
            f"{allowed_root}"
        )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract a single Horizon Europe PDF to Markdown."
    )
    parser.add_argument(
        "pdf",
        type=str,
        help="Path to one Horizon Europe PDF (must be under the Horizon Europe raw dir).",
    )
    parser.add_argument(
        "--output-name",
        type=str,
        default="",
        help="Optional output filename (defaults to <pdf_stem>.md).",
    )
    parser.add_argument(
        "--console-log",
        action="store_true",
        help="Also log to console.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    log_file = setup_logging(console=args.console_log)
    logger = get_logger(__name__)

    pdf_path = Path(args.pdf).expanduser()

    try:
        _validate_pdf_path(pdf_path)
        _validate_output_dir(DEFAULT_OUTPUT_DIR)

        DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        output_name = args.output_name.strip() or f"{pdf_path.stem}.md"
        output_path = DEFAULT_OUTPUT_DIR / output_name

        template_data = load_metadata_template()
        if template_data["by_id"]:
            logger.info("Loaded metadata template with %s proposals", len(template_data["by_id"]))

        md, _, _ = run_pipeline(pdf_path)
        if md is None:
            logger.warning("Pipeline returned no Markdown for %s", pdf_path.name)
            print(f"OK: {pdf_path.name} (no Markdown written)")
            print(f"Log: {log_file}")
            return 0

        cleaned_md = clean_markdown(md)
        final_metadata = resolve_metadata_from_pdf(pdf_path, template_data)
        front_matter = render_front_matter(final_metadata)
        final_md = front_matter + cleaned_md

        output_path.write_text(final_md, encoding="utf-8")
        logger.info("Wrote Markdown to %s", output_path)
        print(f"OK: {pdf_path.name} -> {output_path.name}")
        print(f"Log: {log_file}")
        return 0

    except (ValueError, PDFReadError, MarkdownRenderingError, PDFExtractionError) as exc:
        logger.error("Extraction failed: %s", exc, exc_info=True)
        print(f"ERROR: {exc}")
        print(f"Log: {log_file}")
        return 1
    except Exception as exc:  # pylint: disable=broad-except
        logger.error("Unexpected error: %s", exc, exc_info=True)
        print(f"ERROR: Unexpected error: {exc}")
        print(f"Log: {log_file}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
