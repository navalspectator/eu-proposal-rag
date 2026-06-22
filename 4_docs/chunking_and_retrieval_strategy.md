# Chunking and Retrieval Strategy

This document describes how the extracted proposal Markdown is chunked, vectorized, and retrieved for RAG.

## Data flow

1. PDF extraction produces Markdown in `1_data/processed/pdf_to_md/` (see `README.md` for the extraction pipeline).
2. Chunking + vectorization run via `python3 2_rag/chunk_and_vectorise.py`.
3. Retrieval runs as a FastAPI service via `python3 2_rag/run_retriever.py`.

## Inputs and metadata

- The chunker consumes Markdown files with optional YAML front matter.
- Metadata resolution order: front matter > manual YAML in `1_data/processed/metadata/<stem>.yaml` > template fallback > filename defaults.
- `program` (e.g., `h2020`, `horizon_europe`) influences section tags attached to chunks.

## Chunking strategy

- Section-aware parsing: headings like `# 1 Excellence` or `## 1.1 Objectives` are detected with a numeric section prefix. "List of participants" is treated as section `0`.
- Each chunk embeds its section heading as a prefix: `# {section_number} {section_title}\n\n`.
- Token counting uses tiktoken with `TOKEN_ENCODING` (default `cl100k_base`).
- Size limit: `CHUNK_MAX_TOKENS` (default `1250`). The heading prefix counts toward this limit.
- No overlap between chunks.
- Sentence-first splitting (NLTK punkt). If a sentence exceeds the token budget, it is split hierarchically:
  - semicolons (`;`)
  - colons (`:`)
  - commas followed by a capital letter
  - word-boundary midpoint as a last resort (recursion capped).
- Tags come from `2_rag/sections.py` via `_get_section_defs` and are stored with each chunk.
- Ordering: `chunk_index` is per section; `order_in_file` is global across the document.

Note: `CHUNK_MIN_TOKENS` exists in `2_rag/config.py` but is not enforced by the current chunker.

## Chunk output

Chunks are exported to JSONL at `1_data/processed/chunks/<stem>_chunks.jsonl` with fields:

- `text`
- `proposal_id`
- `proposal_name`
- `section_number`
- `section_title`
- `program`
- `chunk_index`
- `order_in_file`
- `tags`
- `token_count`

## Vectorization and storage

- Embeddings are generated with `sentence-transformers` using `EMBEDDING_MODEL`, `EMBEDDING_DEVICE`, and `EMBEDDING_BATCH_SIZE`.
- Embeddings are computed from `chunk.text`, normalized to float32, and stored in LanceDB at `VECTOR_DB_PATH`.
- Table name: `proposal_chunks`. Schema includes the embedding vector plus all chunk metadata.
- Re-chunking behavior: existing rows for a `proposal_id` are deleted before new rows are added.
- The embedding dimension must match the existing table; mismatches raise an error.

## Retrieval API

- FastAPI service in `2_rag/retriever.py`, started via `2_rag/run_retriever.py`.
- Endpoint: `POST /search`
  - Required: `query` (use rich semantic queries with >=10 tokens; include programme and domain terms)
  - Optional filters: `section_number`, `section_title` (fallback if number is missing), `program`
  - `top_k` defaults to 4 and is clamped to `[1, 8]`
- Filter precedence: `section_number` > `section_title` > `program`.
- The response excludes embedding vectors and returns only metadata plus `_distance` (lower is more similar).
- Retriever logs are written to `logs/retriever_YYYYMMDD_HHMMSS.log`.

## OpenAPI reference

- Server: `https://<your-tunnel-host>` (your own Cloudflare Tunnel URL — see `docs/custom-gpt-guide.md`)
- Security: `X-API-Key` header (required)
- Request schema: `query`, `section_number`, `section_title`, `program` (`h2020` or `horizon_europe`), `top_k`
- Response schema: `results[]` with chunk metadata and `_distance`

## Client retrieval guidance (System Prompt v3)

- Deterministic retrieval: same input -> same filters, `top_k`, and output structure.
- Use retrieval for drafting, major improvements, brainstorming, or comparisons; skip for minor edits or when user says no retrieval.
- Query construction: include programme, section, and domain terms; avoid short queries and use >=10 meaningful tokens.
- `top_k` policy: default 4; brainstorming 5; cross-project comparison 6; concept note 7; follow-up refinement 2-3; max 8.
- Retrieved chunks are exemplars; synthesize and avoid copying or stitching chunk text.

## Determinism and logging

- Chunking is deterministic for a given Markdown input and config.
- No randomization is introduced by the pipeline code; embedding determinism depends on the model implementation.
- Chunking/vectorization use the standard logging setup and write to `logs/`.
