# eu-proposal-rag

A reusable, local-first method for turning **EU funding proposals (PDF) into a
queryable retrieval system** — extraction, structuring, chunking, embedding, and
a small retrieval API you can wire to a Custom GPT.

The repository ships the **patterns and pipeline code**, not anyone's proposal data. It is designed to be pointed at *your own* Horizon Europe / Horizon 2020
proposals.

> **Experimental pipeline, use at your own risk.** Developed at BeHorizon to query previous proposals during new proposal writing. Local-first by design — documents stay on your machine. Not production-hardened; read the code before relying on it.

---

## What it does

End-to-end flow, all local:

```
PDF → reader → sections → tables → render → markdown_cleaner   (extraction)
    → chunker → vectoriser (LanceDB)                            (indexing)
    → retriever (FastAPI /search)                               (retrieval)
```

1. **Extraction** — reads proposal PDFs with `pdfplumber`, removes
   headers/footers, inlines footnotes, detects canonical Horizon section
   headings (1.x / 2.x / 3.x) and Table 3.1a–j (including work-package tables
   when captions are missing), and emits clean Markdown.
2. **Indexing** — chunks the Markdown section-aware, embeds with
   `sentence-transformers`, stores vectors + metadata in **LanceDB**.
3. **Retrieval** — a FastAPI service exposes `POST /search` with deterministic
   metadata filters, suitable for a Custom GPT Action (see
   [`docs/custom-gpt-guide.md`](docs/custom-gpt-guide.md)).

MVP programme scope: **Horizon Europe** and **Horizon 2020** (they share a stable
Part B structure). Other programmes (AMIF/CERV/ISF…) can be added later as
distinct programme metadata values.

---

## Repository layout

```
2_rag/                      all pipeline code
  main.py                   extraction CLI entrypoint (PDF → Markdown)
  pipeline.py               orchestrates reader → sections → tables → render
  reader.py                 pdfplumber I/O, header/footer/footnote handling
  sections.py               canonical Horizon/H2020 section defs + program detect
  tables.py                 table extraction from PDF geometry
  section_processors/       Section 3.1 + work-package detection
  level3_headings.py        third-level headings under Sections 1 & 2
  render.py                 sections/tables → Markdown
  markdown_cleaner.py       boilerplate/noise removal
  chunker.py                section-aware + sentence-first chunking
  vectoriser.py             sentence-transformers → LanceDB
  chunk_and_vectorise.py    chunk + embed entrypoint
  retriever.py              FastAPI /search service
  run_retriever.py          uvicorn launcher (port 8000)
  config.py                 all toggles/paths/thresholds (env-overridable)
3_tests/                    pytest suite (synthetic fixtures; no real data)
4_docs/
  chunking_and_retrieval_strategy.md   detailed chunking/retrieval reference
docs/
  custom-gpt-guide.md       how to connect a Custom GPT
  openapi.yaml              OpenAPI schema for the /search Action
System_Prompt.md            ready-to-paste Custom GPT system prompt
AGENTS.md                   rules for coding agents working in this repo
```

`1_data/` folder structure is tracked; contents are git-ignored (except the
synthetic DEMOPROJECT example). Add your own proposal PDFs to `1_data/raw/proposals/Horizon_Europe/`. The pipeline writes
outputs to `1_data/processed/` (Markdown, chunks, vectors, metadata).

---

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**1. Extract** — drop proposal PDFs into the program-specific input folders
(`1_data/raw/proposals/Horizon_Europe/`; configurable in
`config.py`), then:

```bash
python 2_rag/main.py        # → 1_data/processed/pdf_to_md/<name>.md  + logs/
```

The programme (H2020 vs Horizon Europe) is auto-detected from the input folder.

**2. Index** — chunk + embed into LanceDB:

```bash
python 2_rag/chunk_and_vectorise.py   # → 1_data/processed/chunks/ + vector store
```

**3. Retrieve** — start the API:

```bash
export RETRIEVER_API_KEY="choose-your-own-key"   # see Configuration
python 2_rag/run_retriever.py                    # http://localhost:8000
```

To connect a Custom GPT to this API, see
[`docs/custom-gpt-guide.md`](docs/custom-gpt-guide.md).

---

## Design decisions (the *why*)

These are deliberate, defensible choices — useful if you adapt the method.

- **Section-aware + sentence-first chunking.** Headings (`# 1 Excellence`,
  `## 1.1 Objectives`) are logical containers; **chunk boundaries never cross a
  section**. Inside a section, text is split sentence-first (NLTK punkt) up to
  `CHUNK_MAX_TOKENS` (default 1250, tiktoken `cl100k_base`), with hierarchical
  fallback splitting (`;` → `:` → comma-before-capital → word-boundary midpoint).
  Each chunk carries its `# {section_number} {section_title}` prefix. This keeps
  retrieval aligned to EC proposal structure even across messy PDFs.
- **Rich chunk metadata.** Each chunk stores `proposal_id`, `proposal_name`,
  `section_number`, `section_title`, `program`, `chunk_index` (per-section),
  `order_in_file` (global), `tags`, `token_count` — enabling precise
  section-based and cross-project retrieval.
- **Deterministic retrieval priority.** Filter precedence is
  **`section_number` → `section_title` (fallback) → `program`**, then embedding
  similarity for ranking. Same input → same filters and `top_k`.
- **LanceDB** as the vector store: fast metadata filtering + vector search, low
  memory, strong on Apple Silicon, suitable for the ~40–50-proposal /
  10k–15k-chunk scale, with a clean path to cloud later.

Full detail in [`4_docs/chunking_and_retrieval_strategy.md`](4_docs/chunking_and_retrieval_strategy.md).

---

## Configuration

All toggles, paths, and thresholds live in `2_rag/config.py` and are overridable
via environment variables.

### Pipeline stage flags

`config.py` has three flags that switch each stage on/off, so you can run the
pipeline one stage at a time instead of end to end:

```python
EXTRACTION_ENABLED = True    # PDF → Markdown
CHUNKING_ENABLED   = False   # Markdown → chunks (JSONL)
VECTORS_ENABLED    = False   # chunks → embeddings → LanceDB
```

Typical use:

- **Extract only** — `EXTRACTION_ENABLED=True`, others `False`. Produces Markdown
  you can inspect/clean before indexing.
- **Chunk + vectorise only** (Markdown already extracted) — `EXTRACTION_ENABLED=False`,
  `CHUNKING_ENABLED=True`, `VECTORS_ENABLED=True`.
- **Re-vectorise only** (chunks already exist) — only `VECTORS_ENABLED=True`.

Note: `VECTORS_ENABLED` needs chunks present (run chunking first or in the same
pass), and chunking needs extracted Markdown.

### Extraction feature flags

Finer control over what the extractor emits useful for debugging (all default `True`):
`USE_HEADINGS`, `USE_3_1_TABLE_CAPTIONS`, `USE_SECTION_3_TABLES`,
`DETECT_WP_TABLES` (requires `USE_SECTION_3_TABLES`), `INCLUDE_SECTION_CONTENT`,
`USE_LEVEL3_SECTION_1_HEADINGS`, `USE_LEVEL3_SECTION_2_HEADINGS`.

### Other notable settings

- `RETRIEVER_API_KEY` — auth for the retrieval API. **Set your own value.** The
  code default `EXAMPLE_YOUR_API_KEY` is a placeholder, not a working key.
  Clients send it as the `x-api-key` header. If unset, the placeholder is used —
  do not expose the service publicly without setting a real key.
- `EMBEDDING_MODEL` / `EMBEDDING_DEVICE` / `EMBEDDING_BATCH_SIZE` — embedding
  config (default model `nomic-ai/nomic-embed-text-v1.5`, CPU).
- `CHUNK_MAX_TOKENS`, `VECTOR_DB_PATH`, the `PDF_RAW_DIR_*` input folders, and
  the section/table/WP feature flags (`USE_HEADINGS`, `USE_SECTION_3_TABLES`,
  `DETECT_WP_TABLES`, …).

---

## Included extraction examples

Three annotated NCP templates ship in `1_data/raw/proposals/Horizon_Europe/` as
extraction smoke-tests — official National Contact Point guidance documents
that follow the real Part B structure (RVO v5.0, CARE4BIO, Bridge2HE).

> **These are not real proposals.** Prose is instructional guidance, not
> proposal content — not suitable for RAG retrieval. For meaningful retrieval,
> load your own real funded Horizon Europe proposals.

## Tests

```bash
pytest 3_tests/
```

Tests use **synthetic fixtures only** — they pass without any `1_data/` present.

---

## Notes

- The published repo intentionally contains **no vector store**; `POST /search`
  needs you to run extraction + indexing on your own PDFs first.
- Coding agents working in this repo should read [`AGENTS.md`](AGENTS.md).
