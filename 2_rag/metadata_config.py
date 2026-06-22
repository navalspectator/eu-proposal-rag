"""Metadata configuration loader for proposal metadata.

Loads proposal metadata from YAML files in METADATA_DIR.
If YAML file is missing, logs warning and uses minimal defaults.
"""

import yaml
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config import DEFAULT_RAW_DIR_H2020, DEFAULT_RAW_DIR_HORIZON_EUROPE, METADATA_DIR, METADATA_TEMPLATE_FILE
from logging_setup import get_logger

logger = get_logger(__name__)


@dataclass
class ProposalMetadata:
    """Proposal metadata structure.
    
    Extended schema includes all fields from project overview.
    Fields are optional to support partial metadata files.
    Empty strings are used as placeholders for missing optional fields.
    """
    proposal_id: str
    proposal_name: str
    call_id: str = ""
    proposal_type: str = ""  # RIA, IA, CSA, WIDERA, etc.
    domain: str = ""  # digital, democracy, security, etc.
    project_acronym: str = ""
    project_title: str = ""
    program: str = ""  # horizon_europe, horizon_2020, etc.


def parse_front_matter(md_text: str) -> Tuple[Dict[str, Any], str]:
    """Parse YAML front matter from markdown content.
    
    Args:
        md_text: Full markdown content as string
        
    Returns:
        Tuple of (metadata_dict, markdown_body):
        - metadata_dict: Dictionary of front matter fields (empty if no front matter)
        - markdown_body: Markdown content with front matter stripped
        
    Note:
        Centralized here so chunking and vectorization reuse the same logic.
    """
    if not md_text.startswith("---\n"):
        return {}, md_text
    
    end_idx = md_text.find("\n---\n", 4)  # Start after first delimiter
    if end_idx == -1:
        return {}, md_text
    
    yaml_content = md_text[4:end_idx]  # Skip leading delimiter
    markdown_body = md_text[end_idx + 5:]  # Skip trailing delimiter
    
    try:
        metadata_dict = yaml.safe_load(yaml_content) or {}
        return metadata_dict, markdown_body
    except yaml.YAMLError as exc:
        logger.warning(f"Failed to parse front matter YAML: {exc}. Treating as no front matter.")
        return {}, md_text


def derive_metadata_from_path(pdf_path: Path) -> ProposalMetadata:
    """Derive proposal metadata from PDF file path.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        ProposalMetadata object with auto-detected values
    """
    proposal_id = pdf_path.stem
    proposal_name = pdf_path.stem
    
    # Detect program from directory
    program = ""
    try:
        pdf_abs = pdf_path.resolve()
        if DEFAULT_RAW_DIR_H2020.resolve() in pdf_abs.parents:
            program = "h2020"
        elif DEFAULT_RAW_DIR_HORIZON_EUROPE.resolve() in pdf_abs.parents:
            program = "horizon_europe"
    except Exception:
        pass  # If detection fails, leave as empty string
    
    return ProposalMetadata(
        proposal_id=proposal_id,
        proposal_name=proposal_name,
        call_id="",
        proposal_type="",
        domain="",
        project_acronym="",
        project_title="",
        program=program
    )


def merge_metadata(
    auto: ProposalMetadata, 
    manual: dict, 
    template_data: Optional[Dict[str, Dict[str, dict]]] = None
) -> ProposalMetadata:
    """Merge auto-derived metadata with manual overrides and template fallback.
    
    Args:
        auto: Auto-derived ProposalMetadata
        manual: Dictionary of manual overrides from YAML file
        template_data: Optional template lookup dict with 'by_id' and 'by_name' keys
        
    Returns:
        Merged ProposalMetadata with priority: manual > auto > template > empty defaults
        
    Note:
        Template values are only used if current field is empty string.
        Matching tries proposal_id first, then proposal_name.
    """
    # Start with merged auto + manual
    merged = ProposalMetadata(
        proposal_id=manual.get("proposal_id", auto.proposal_id),
        proposal_name=manual.get("proposal_name", auto.proposal_name),
        call_id=manual.get("call_id", auto.call_id) or "",
        proposal_type=manual.get("proposal_type", auto.proposal_type) or "",
        domain=manual.get("domain", auto.domain) or "",
        project_acronym=manual.get("project_acronym", auto.project_acronym) or "",
        project_title=manual.get("project_title", auto.project_title) or "",
        program=manual.get("program", auto.program) or ""
    )
    
    # Apply template fallback if template_data is provided
    if template_data:
        template_entry = None
        
        # Try to find template entry by proposal_id first
        if merged.proposal_id and template_data.get('by_id'):
            template_entry = template_data['by_id'].get(merged.proposal_id)
        
        # Fall back to proposal_name if not found
        if not template_entry and merged.proposal_name and template_data.get('by_name'):
            template_entry = template_data['by_name'].get(merged.proposal_name)
        
        # Apply template values only for empty fields
        if template_entry:
            # Use template value only if current value is empty string
            merged = ProposalMetadata(
                proposal_id=merged.proposal_id,
                proposal_name=merged.proposal_name,
                call_id=merged.call_id if merged.call_id else (template_entry.get("call_id", "") or ""),
                proposal_type=merged.proposal_type if merged.proposal_type else (template_entry.get("proposal_type", "") or ""),
                domain=merged.domain if merged.domain else (template_entry.get("domain", "") or ""),
                project_acronym=merged.project_acronym if merged.project_acronym else (template_entry.get("project_acronym", "") or ""),
                project_title=merged.project_title if merged.project_title else (template_entry.get("project_title", "") or ""),
                program=merged.program if merged.program else (template_entry.get("program", "") or "")
            )
    
    return merged


def _apply_template_fallback(
    metadata: ProposalMetadata,
    template_data: Optional[Dict[str, Dict[str, dict]]],
    extra_keys: Optional[List[str]] = None,
) -> ProposalMetadata:
    """Fill empty metadata fields using template lookup with additional keys.
    
    Args:
        metadata: Partially filled ProposalMetadata
        template_data: Optional template lookup dict with 'by_id' and 'by_name' keys
        extra_keys: Optional list of additional keys to try for template matching
                   (e.g., file stem when proposal_id/name have been overridden)
    
    Returns:
        ProposalMetadata with template values filling empty fields
    """
    if not template_data:
        return metadata
    
    # Build list of keys to try (proposal_id, proposal_name, then extra_keys)
    keys: List[str] = []
    if metadata.proposal_id:
        keys.append(metadata.proposal_id)
    if metadata.proposal_name and metadata.proposal_name != metadata.proposal_id:
        keys.append(metadata.proposal_name)
    if extra_keys:
        keys.extend(extra_keys)
    
    # Remove duplicates while preserving order
    keys = list(dict.fromkeys(keys))
    
    by_id = template_data.get("by_id", {})
    by_name = template_data.get("by_name", {})
    
    # Try to find template entry by_id first
    template_entry = None
    for key in keys:
        if key in by_id:
            template_entry = by_id[key]
            break
    
    # Fall back to by_name if not found
    if not template_entry:
        for key in keys:
            if key in by_name:
                template_entry = by_name[key]
                break
    
    if not template_entry:
        return metadata
    
    # Fill only empty fields from template
    return ProposalMetadata(
        proposal_id=metadata.proposal_id,
        proposal_name=metadata.proposal_name,
        call_id=metadata.call_id if metadata.call_id else (template_entry.get("call_id", "") or ""),
        proposal_type=metadata.proposal_type if metadata.proposal_type else (template_entry.get("proposal_type", "") or ""),
        domain=metadata.domain if metadata.domain else (template_entry.get("domain", "") or ""),
        project_acronym=metadata.project_acronym if metadata.project_acronym else (template_entry.get("project_acronym", "") or ""),
        project_title=metadata.project_title if metadata.project_title else (template_entry.get("project_title", "") or ""),
        program=metadata.program if metadata.program else (template_entry.get("program", "") or ""),
    )


def load_metadata(md_path: Path, template_data: Optional[Dict[str, Dict[str, dict]]] = None) -> ProposalMetadata:
    """Backwards-compatible loader that delegates to resolve_metadata_from_markdown."""
    metadata, _ = resolve_metadata_from_markdown(md_path, template_data)
    return metadata


def resolve_metadata_from_pdf(
    pdf_path: Path,
    template_data: Optional[Dict[str, Dict[str, dict]]] = None,
) -> ProposalMetadata:
    """Resolve metadata from a PDF path with manual YAML and template fallback.
    
    Precedence: manual YAML > auto-derived from path > template > empty defaults.
    """
    auto_metadata = derive_metadata_from_path(pdf_path)
    logger.debug(
        "Derived metadata from path: proposal_id=%s, program=%s",
        auto_metadata.proposal_id,
        auto_metadata.program,
    )
    
    manual_metadata: Dict[str, Any] = {}
    yaml_path = METADATA_DIR / (pdf_path.stem + ".yaml")
    if yaml_path.exists():
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                manual_metadata = yaml.safe_load(f) or {}
            logger.debug("Loaded manual metadata from %s", yaml_path)
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning("Failed to load manual metadata from %s: %s", yaml_path, exc)
    else:
        logger.debug("No manual metadata file found: %s", yaml_path)
    
    merged = merge_metadata(auto_metadata, manual_metadata, None)
    final_metadata = _apply_template_fallback(merged, template_data, extra_keys=[pdf_path.stem])
    
    sources_used = []
    if manual_metadata:
        sources_used.append("manual YAML")
    sources_used.append("path-derived")
    if template_data and (template_data.get("by_id") or template_data.get("by_name")):
        sources_used.append("template fallback")
    logger.info("Resolved metadata for %s from: %s", pdf_path.name, ", ".join(sources_used))
    
    return final_metadata


def resolve_metadata_from_markdown(
    md_path: Path,
    template_data: Optional[Dict[str, Dict[str, dict]]] = None,
) -> Tuple[ProposalMetadata, str]:
    """Resolve metadata from markdown with front matter, YAML, and template fallback.
    
    Precedence: front matter > manual YAML > template > filename-derived defaults.
    Returns both the resolved metadata and the markdown body (front matter stripped).
    """
    md_content = md_path.read_text(encoding="utf-8")
    front_matter_dict, md_body = parse_front_matter(md_content)
    
    base_metadata = ProposalMetadata(
        proposal_id=md_path.stem,
        proposal_name=md_path.stem,
        call_id="",
        proposal_type="",
        domain="",
        project_acronym="",
        project_title="",
        program="",
    )
    
    manual_metadata: Dict[str, Any] = {}
    yaml_path = METADATA_DIR / (md_path.stem + ".yaml")
    if yaml_path.exists():
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                manual_metadata = yaml.safe_load(f) or {}
            logger.debug("Loaded manual metadata from %s", yaml_path)
        except Exception as exc:  # pylint: disable=broad-except
            logger.warning("Failed to load manual metadata from %s: %s", yaml_path, exc)
    
    # Apply precedence: defaults -> manual YAML -> front matter -> template fills blanks
    merged = merge_metadata(base_metadata, manual_metadata, None)
    if front_matter_dict:
        merged = merge_metadata(merged, front_matter_dict, None)
    
    final_metadata = _apply_template_fallback(merged, template_data, extra_keys=[md_path.stem])
    
    sources_used = []
    if front_matter_dict:
        sources_used.append("front matter")
    if manual_metadata:
        sources_used.append("manual YAML")
    sources_used.append("filename defaults")
    if template_data and (template_data.get("by_id") or template_data.get("by_name")):
        sources_used.append("template fallback")
    logger.info("Resolved metadata for %s from: %s", md_path.name, ", ".join(sources_used))
    
    return final_metadata, md_body


def render_front_matter(metadata: ProposalMetadata) -> str:
    """Render YAML front matter from ProposalMetadata."""
    front_matter_dict = {
        "proposal_id": metadata.proposal_id,
        "proposal_name": metadata.proposal_name,
        "call_id": metadata.call_id or "",
        "proposal_type": metadata.proposal_type or "",
        "domain": metadata.domain or "",
        "project_acronym": metadata.project_acronym or "",
        "project_title": metadata.project_title or "",
        "program": metadata.program or "",
    }
    
    yaml_content = yaml.dump(
        front_matter_dict,
        default_flow_style=False,
        sort_keys=False,
        allow_unicode=True,
    )
    return f"---\n{yaml_content}---\n"


def generate_metadata_template() -> None:
    """Generate a YAML template file with all PDF proposals.
    
    Scans all PDFs in DEFAULT_RAW_DIR_H2020 and DEFAULT_RAW_DIR_HORIZON_EUROPE,
    creates template entries for each, and writes to METADATA_TEMPLATE_FILE.
    
    Template file can be manually edited to fill in metadata values.
    Generation is idempotent - can be run multiple times safely.
    """
    logger.info("Generating metadata template file")
    
    # Ensure metadata directory exists
    METADATA_DIR.mkdir(parents=True, exist_ok=True)
    
    # Collect all PDF files
    pdf_files: list[Path] = []
    program_folders = [
        DEFAULT_RAW_DIR_HORIZON_EUROPE,
        DEFAULT_RAW_DIR_H2020,
    ]
    
    for folder in program_folders:
        if folder.exists():
            folder_pdfs = list(folder.glob("*.pdf"))
            pdf_files.extend(folder_pdfs)
            logger.info(f"Found {len(folder_pdfs)} PDF files in {folder}")
        else:
            logger.warning(f"Folder does not exist: {folder}")
    
    if not pdf_files:
        logger.warning("No PDF files found to generate template")
        return
    
    # Generate metadata entries for each PDF
    proposals_dict = {}
    for pdf_path in sorted(pdf_files):
        metadata = derive_metadata_from_path(pdf_path)
        
        # Create entry dict
        proposal_entry = {
            "proposal_id": metadata.proposal_id,
            "proposal_name": metadata.proposal_name,
            "program": metadata.program or "",
            "call_id": "",
            "proposal_type": "",
            "domain": "",
            "project_acronym": "",
            "project_title": ""
        }
        
        proposals_dict[metadata.proposal_id] = proposal_entry
    
    # Create final structure
    template_data = {
        "proposals": proposals_dict
    }
    
    # Write to file
    try:
        with open(METADATA_TEMPLATE_FILE, 'w', encoding='utf-8') as f:
            yaml.dump(template_data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        logger.info(f"Generated metadata template with {len(proposals_dict)} proposals: {METADATA_TEMPLATE_FILE}")
    except Exception as e:
        logger.error(f"Failed to write metadata template file: {e}")
        raise


def load_metadata_template() -> Dict[str, Dict[str, dict]]:
    """Load metadata template file and return lookup dictionaries.
    
    Returns:
        Dictionary with 'by_id' and 'by_name' keys, each containing
        a dict mapping proposal_id/name to metadata dict.
        Returns {'by_id': {}, 'by_name': {}} if file doesn't exist.
        
    Example:
        {
            'by_id': {'DECVE_Application_Form_Part_B': {...}, ...},
            'by_name': {'DECVE_Application_Form_Part_B': {...}, ...}
        }
    """
    if not METADATA_TEMPLATE_FILE.exists():
        logger.debug(f"Metadata template file not found: {METADATA_TEMPLATE_FILE}")
        return {'by_id': {}, 'by_name': {}}
    
    try:
        with open(METADATA_TEMPLATE_FILE, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
        
        proposals = data.get("proposals", {})
        
        # Build lookup dictionaries
        by_id = {}
        by_name = {}
        
        for proposal_id, proposal_data in proposals.items():
            by_id[proposal_id] = proposal_data
            # Also index by proposal_name if different from proposal_id
            proposal_name = proposal_data.get("proposal_name", proposal_id)
            if proposal_name and proposal_name != proposal_id:
                by_name[proposal_name] = proposal_data
            # Always include by name using proposal_id as key too (for exact matches)
            by_name[proposal_id] = proposal_data
        
        logger.debug(f"Loaded metadata template with {len(by_id)} proposals")
        return {'by_id': by_id, 'by_name': by_name}
        
    except yaml.YAMLError as e:
        logger.error(f"Failed to parse metadata template file {METADATA_TEMPLATE_FILE}: {e}")
        return {'by_id': {}, 'by_name': {}}
    except Exception as e:
        logger.error(f"Error loading metadata template from {METADATA_TEMPLATE_FILE}: {e}")
        return {'by_id': {}, 'by_name': {}}
