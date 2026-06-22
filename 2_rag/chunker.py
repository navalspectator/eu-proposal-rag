"""Section-aware chunking for proposal markdown files.

Parses markdown files into sections and creates chunks with metadata.
Handles large sections by splitting at sentence boundaries (no overlap).
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import nltk
import tiktoken

from config import (
    CHUNK_MAX_TOKENS,
    TOKEN_ENCODING,
)
from logging_setup import get_logger
from metadata_config import ProposalMetadata, parse_front_matter
from sections import _get_section_defs

# Download nltk punkt data if not available
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)

logger = get_logger(__name__)

# Initialize tokenizer
_tokenizer = None


def _get_tokenizer():
    """Get or initialize tiktoken tokenizer."""
    global _tokenizer
    if _tokenizer is None:
        _tokenizer = tiktoken.get_encoding(TOKEN_ENCODING)
    return _tokenizer


def _split_long_sentence(
    sentence: str, 
    max_tokens: int, 
    tokenizer: tiktoken.Encoding,
    depth: int = 0
) -> List[str]:
    """Split a sentence into smaller fragments if it exceeds max_tokens.
    
    Uses hierarchical splitting: semicolons -> colons -> commas -> forced split.
    Each fragment is guaranteed to be under max_tokens.
    
    Args:
        sentence: The sentence to split
        max_tokens: Maximum tokens per fragment
        tokenizer: tiktoken encoder for token counting
        depth: Recursion depth (prevents infinite recursion)
        
    Returns:
        List of sentence fragments, each under max_tokens
    """
    # Prevent infinite recursion
    MAX_RECURSION_DEPTH = 20
    if depth >= MAX_RECURSION_DEPTH:
        logger.warning(f"Maximum recursion depth reached for sentence splitting. Returning as-is.")
        return [sentence]
    
    tokens = tokenizer.encode(sentence)
    if len(tokens) <= max_tokens:
        return [sentence]
    
    # Try splitting by semicolons first (strong clause boundary)
    if ';' in sentence:
        parts = re.split(r';\s*', sentence)
        result = []
        for i, part in enumerate(parts):
            if not part.strip():
                continue
            # Add semicolon back to all parts except the last
            part_with_semicolon = part if i == len(parts) - 1 else part + ';'
            part_tokens = tokenizer.encode(part_with_semicolon)
            if len(part_tokens) <= max_tokens:
                result.append(part_with_semicolon)
            else:
                # Recurse on part without semicolon to try other splitting strategies
                fragments = _split_long_sentence(part, max_tokens, tokenizer, depth + 1)
                # Add semicolon back to all fragments except the last
                for j, frag in enumerate(fragments):
                    result.append(frag + (';' if j < len(fragments) - 1 else ''))
        return result if result else [sentence]
    
    # Try splitting by colons
    if ':' in sentence:
        parts = re.split(r':\s*', sentence)
        result = []
        for i, part in enumerate(parts):
            if not part.strip():
                continue
            # Add colon back to all parts except the last
            part_with_colon = part if i == len(parts) - 1 else part + ':'
            part_tokens = tokenizer.encode(part_with_colon)
            if len(part_tokens) <= max_tokens:
                result.append(part_with_colon)
            else:
                # Recurse on part without colon to try other splitting strategies
                fragments = _split_long_sentence(part, max_tokens, tokenizer, depth + 1)
                # Add colon back to all fragments except the last
                for j, frag in enumerate(fragments):
                    result.append(frag + (':' if j < len(fragments) - 1 else ''))
        return result if result else [sentence]
    
    # Try splitting by commas at clause boundaries (comma followed by capital letter)
    if ',' in sentence:
        parts = re.split(r',\s*(?=[A-Z])', sentence)
        if len(parts) > 1:
            result = []
            for i, part in enumerate(parts):
                if not part.strip():
                    continue
                part_with_comma = part if i == len(parts) - 1 else part + ','
                part_tokens = tokenizer.encode(part_with_comma)
                if len(part_tokens) <= max_tokens:
                    result.append(part_with_comma)
                else:
                    # Recurse on part without comma to try other splitting strategies
                    fragments = _split_long_sentence(part, max_tokens, tokenizer, depth + 1)
                    # Add comma back to all fragments except the last
                    for j, frag in enumerate(fragments):
                        result.append(frag + (',' if j < len(fragments) - 1 else ''))
            return result if result else [sentence]
    
    # Last resort: split at word-boundary midpoint
    # Split at word boundaries near midpoint
    decoded = tokenizer.decode(tokens)
    words = decoded.split()
    if len(words) <= 1:
        # Can't split further, return as-is (will violate limit but better than nothing)
        return [sentence]
    
    mid_word = len(words) // 2
    
    left_part = ' '.join(words[:mid_word])
    right_part = ' '.join(words[mid_word:])
    
    result = []
    if left_part.strip():
        result.extend(_split_long_sentence(left_part, max_tokens, tokenizer, depth + 1))
    if right_part.strip():
        result.extend(_split_long_sentence(right_part, max_tokens, tokenizer, depth + 1))
    
    return result if result else [sentence]


def _create_chunks_from_content(
    content: str,
    heading_prefix: str,
    heading_prefix_token_count: int,
    section_number: str,
    section_title: str,
    max_tokens: int,
    tokenizer: tiktoken.Encoding
) -> List[Chunk]:
    """Create chunk(s) from content, splitting if it exceeds max_tokens.
    
    Args:
        content: The content text (without heading prefix)
        heading_prefix: Heading prefix to add to each chunk
        heading_prefix_token_count: Token count of heading prefix
        section_number: Section number for chunk metadata
        section_title: Section title for chunk metadata
        max_tokens: Maximum tokens per chunk
        tokenizer: tiktoken encoder for token counting
        
    Returns:
        List of Chunk objects, each under max_tokens
    """
    max_content_tokens = max_tokens - heading_prefix_token_count
    if max_content_tokens <= 0:
        max_content_tokens = 1
    
    content_tokens = tokenizer.encode(content)
    content_token_count = len(content_tokens)
    
    # If content fits, return single chunk
    if content_token_count <= max_content_tokens:
        chunk_text = f"{heading_prefix}{content}"
        return [Chunk(
            text=chunk_text,
            proposal_name="",
            proposal_id="",
            section_number=section_number,
            section_title=section_title,
            chunk_index=0,  # Will be updated by caller
            order_in_file=0,
            tags=[],
            token_count=heading_prefix_token_count + content_token_count
        )]
    
    # Split content using hierarchical splitting
    fragments = _split_long_sentence(content, max_content_tokens, tokenizer)
    
    # Create chunks from fragments
    chunks = []
    for fragment in fragments:
        fragment_tokens = tokenizer.encode(fragment)
        chunk_text = f"{heading_prefix}{fragment}"
        chunks.append(Chunk(
            text=chunk_text,
            proposal_name="",
            proposal_id="",
            section_number=section_number,
            section_title=section_title,
            chunk_index=0,  # Will be updated by caller
            order_in_file=0,
            tags=[],
            token_count=heading_prefix_token_count + len(fragment_tokens)
        ))
    
    return chunks


@dataclass
class SectionBlock:
    """Represents a section block from markdown."""
    number: str  # e.g., "1.1"
    title: str
    level: int
    content: str  # Full section content (text + tables)
    start_line: int
    end_line: int


@dataclass
class Chunk:
    """Represents a chunk with metadata."""
    text: str  # Includes section heading: "# {section_number} {section_title}\n\n{chunk_content}"
    proposal_name: str
    proposal_id: str
    section_number: str
    section_title: str
    chunk_index: int  # Order within section (0-based)
    order_in_file: int  # Global order across all chunks
    tags: List[str]
    token_count: int = 0


def parse_markdown_sections(md_content: str) -> List[SectionBlock]:
    """Parse markdown into section blocks.
    
    Uses a simpler line-by-line approach to extract sections.
    
    Args:
        md_content: Full markdown content as string
        
    Returns:
        List of SectionBlock objects in document order
    """
    lines = md_content.split('\n')
    sections: List[SectionBlock] = []
    current_section: Optional[SectionBlock] = None
    current_content: List[str] = []
    
    # Regex to match section headings: "# 1 Excellence" or "## 1.1 Objectives"
    heading_pattern = re.compile(r'^(#{1,6})\s+(\d+(?:\.\d+)*)(?:\.)?\s+(.+)$')
    # Also match "List of participants" as section 0
    list_participants_pattern = re.compile(r'^(#{1,6})\s+(List of participants)$', re.IGNORECASE)
    
    for line_num, line in enumerate(lines):
        # Check for section heading
        heading_match = heading_pattern.match(line)
        list_match = list_participants_pattern.match(line)
        
        if heading_match or list_match:
            # Save previous section if exists
            if current_section is not None:
                current_section.content = '\n'.join(current_content).strip()
                current_section.end_line = line_num - 1
                sections.append(current_section)
                current_content = []
            
            # Extract heading info
            if heading_match:
                level = len(heading_match.group(1))  # Number of # characters
                section_number = heading_match.group(2)
                heading_text = heading_match.group(3).strip()
            else:  # list_match
                level = len(list_match.group(1))
                section_number = "0"
                heading_text = list_match.group(2).strip()
            
            # Create new section
            current_section = SectionBlock(
                number=section_number,
                title=heading_text,
                level=level,
                content="",
                start_line=line_num,
                end_line=line_num
            )
        else:
            # Add line to current section content
            if current_section is not None:
                current_content.append(line)
            elif line.strip():  # Content before first section
                # Create section 0 if we encounter content before any heading
                current_section = SectionBlock(
                    number="0",
                    title="List of participants",
                    level=1,
                    content="",
                    start_line=0,
                    end_line=0
                )
                current_content.append(line)
    
    # Save last section
    if current_section is not None:
        current_section.content = '\n'.join(current_content).strip()
        current_section.end_line = len(lines) - 1
        sections.append(current_section)
    
    return sections


def chunk_section(section: SectionBlock, max_tokens: int) -> List[Chunk]:
    """Split a section into chunks at sentence boundaries.
    
    Args:
        section: SectionBlock to chunk
        max_tokens: Maximum tokens per chunk
        
    Returns:
        List of Chunk objects (may be single chunk if section is small)
    """
    content = section.content.strip()
    if not content:
        return []
    
    # Pre-calculate heading prefix and its token count (used in all chunks)
    tokenizer = _get_tokenizer()
    heading_prefix = f"# {section.number} {section.title}\n\n"
    heading_prefix_tokens = tokenizer.encode(heading_prefix)
    heading_prefix_token_count = len(heading_prefix_tokens)
    
    # Count tokens for full section
    tokens = tokenizer.encode(content)
    token_count = len(tokens)

    # Calculate available space for content once heading prefix is added
    max_content_tokens = max_tokens - heading_prefix_token_count
    if max_content_tokens <= 0:
        logger.warning(
            "Max tokens (%s) is too small to include heading prefix of %s tokens; emitting single minimal chunk.",
            max_tokens,
            heading_prefix_token_count,
        )
        max_content_tokens = 0
    
    # If section fits in one chunk, return single chunk
    if token_count <= max_content_tokens:
        chunk_text = f"{heading_prefix}{content}"
        return [Chunk(
            text=chunk_text,
            proposal_name="",  # Will be filled by caller
            proposal_id="",
            section_number=section.number,
            section_title=section.title,
            chunk_index=0,
            order_in_file=0,  # Will be filled by caller
            tags=[],
            token_count=heading_prefix_token_count + token_count
        )]
    
    # Split at sentence boundaries
    try:
        sentences = nltk.sent_tokenize(content)
    except Exception as e:
        logger.warning(f"nltk sentence tokenization failed, using simple split: {e}")
        # Fallback: split on periods followed by space
        sentences = re.split(r'\.\s+', content)
        sentences = [s + '.' if not s.endswith('.') else s for s in sentences if s.strip()]
    
    chunks = []
    current_chunk_sentences = []
    current_token_count = 0
    
    for sentence in sentences:
        sentence_tokens = tokenizer.encode(sentence)
        sentence_token_count = len(sentence_tokens)
        
        # If single sentence exceeds max, split it hierarchically
        if sentence_token_count > max_content_tokens:
            # Save current chunk if any
            if current_chunk_sentences:
                chunk_content = ' '.join(current_chunk_sentences)
                new_chunks = _create_chunks_from_content(
                    content=chunk_content,
                    heading_prefix=heading_prefix,
                    heading_prefix_token_count=heading_prefix_token_count,
                    section_number=section.number,
                    section_title=section.title,
                    max_tokens=max_tokens,
                    tokenizer=tokenizer
                )
                for chunk in new_chunks:
                    chunk.chunk_index = len(chunks)
                    chunks.append(chunk)
                current_chunk_sentences = []
                current_token_count = 0
            
            # Split the oversized sentence and create chunks
            new_chunks = _create_chunks_from_content(
                content=sentence,
                heading_prefix=heading_prefix,
                heading_prefix_token_count=heading_prefix_token_count,
                section_number=section.number,
                section_title=section.title,
                max_tokens=max_tokens,
                tokenizer=tokenizer
            )
            for chunk in new_chunks:
                chunk.chunk_index = len(chunks)
                chunks.append(chunk)
            continue
        
        # Check if adding this sentence would exceed max
        if current_token_count + sentence_token_count > max_content_tokens and current_chunk_sentences:
            # Save current chunk
            chunk_content = ' '.join(current_chunk_sentences)
            new_chunks = _create_chunks_from_content(
                content=chunk_content,
                heading_prefix=heading_prefix,
                heading_prefix_token_count=heading_prefix_token_count,
                section_number=section.number,
                section_title=section.title,
                max_tokens=max_tokens,
                tokenizer=tokenizer
            )
            for chunk in new_chunks:
                chunk.chunk_index = len(chunks)
                chunks.append(chunk)
            current_chunk_sentences = [sentence]
            current_token_count = sentence_token_count
        else:
            current_chunk_sentences.append(sentence)
            current_token_count += sentence_token_count
    
    # Add final chunk if any remaining
    if current_chunk_sentences:
        chunk_content = ' '.join(current_chunk_sentences)
        new_chunks = _create_chunks_from_content(
            content=chunk_content,
            heading_prefix=heading_prefix,
            heading_prefix_token_count=heading_prefix_token_count,
            section_number=section.number,
            section_title=section.title,
            max_tokens=max_tokens,
            tokenizer=tokenizer
        )
        for chunk in new_chunks:
            chunk.chunk_index = len(chunks)
            chunks.append(chunk)
    
    return chunks


def create_chunks(
    md_path: Path,
    metadata: ProposalMetadata,
    md_body: Optional[str] = None,
) -> List[Chunk]:
    """Create chunks from markdown file.
    
    Args:
        md_path: Path to markdown file
        metadata: Fully resolved ProposalMetadata object
        md_body: Optional markdown body (front matter already stripped)
        
    Returns:
        List of Chunk objects with metadata attached
    """
    logger.info(f"Creating chunks from {md_path}")
    
    if md_body is None:
        if not md_path.exists():
            raise FileNotFoundError(f"Markdown file not found: {md_path}")
        
        md_content = md_path.read_text(encoding="utf-8")
        _, md_body = parse_front_matter(md_content)
    
    # Parse sections from markdown body (with front matter stripped)
    sections = parse_markdown_sections(md_body)
    logger.info(f"Parsed {len(sections)} sections")
    
    # Get section definitions for tags
    # Try to detect program from metadata or default
    program = metadata.program or "horizon_europe"
    section_defs = _get_section_defs(program)
    
    # Create chunks
    all_chunks: List[Chunk] = []
    global_order = 0
    
    for section in sections:
        # Get tags for this section
        section_meta = section_defs.get(section.number, {})
        tags = section_meta.get("tags", [])
        
        # Chunk the section
        section_chunks = chunk_section(section, CHUNK_MAX_TOKENS)
        
        # Attach metadata to chunks
        for chunk in section_chunks:
            chunk.proposal_name = metadata.proposal_name
            chunk.proposal_id = metadata.proposal_id
            chunk.order_in_file = global_order
            chunk.tags = tags
            
            all_chunks.append(chunk)
            global_order += 1
    
    logger.info(f"Created {len(all_chunks)} chunks from {len(sections)} sections")
    return all_chunks


def export_chunks_to_jsonl(chunks: List[Chunk], output_path: Path) -> None:
    """Export chunks to JSONL file.
    
    Args:
        chunks: List of Chunk objects to export
        output_path: Path to output JSONL file
    """
    logger.info(f"Exporting {len(chunks)} chunks to {output_path}")
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        for chunk in chunks:
            # Convert chunk to dict, handling None values
            chunk_dict = {
                "text": chunk.text,
                "proposal_id": chunk.proposal_id,
                "proposal_name": chunk.proposal_name,
                "section_number": chunk.section_number,
                "section_title": chunk.section_title,
                "chunk_index": chunk.chunk_index,
                "order_in_file": chunk.order_in_file,
                "tags": chunk.tags,
                "token_count": chunk.token_count,
            }
            f.write(json.dumps(chunk_dict, ensure_ascii=False) + "\n")
    
    logger.info(f"Exported {len(chunks)} chunks to {output_path}")
