# Connect a Custom GPT to this retriever

This pipeline is built to be driven by an **OpenAI Custom GPT**. The GPT calls a
**GPT Action** over HTTPS; the Action hits the local FastAPI retriever
(`2_rag/retriever.py`), which runs on *your* machine and is exposed publicly
through a **Cloudflare Tunnel**.

```
Custom GPT  ──(GPT Action, HTTPS)──▶  Cloudflare Tunnel  ──▶  localhost:8000  (FastAPI /search → LanceDB)
```

Everything stays on your machine except the single HTTPS endpoint the tunnel
publishes. Your proposal data never leaves your disk.

---

## Prerequisites

- You have run extraction + indexing on your own PDFs, so a LanceDB vector store
  exists (see the main [README](../README.md) — steps 1 and 2). Without it,
  `/search` returns errors.
- `cloudflared` installed (`brew install cloudflared`).
- A Custom GPT (ChatGPT → **Explore GPTs** → **Create**).

---

## Step 1 — Set an API key and run the retriever

The retriever authenticates every `/search` call with an `x-api-key` header.
Choose your own key and export it before launching:

```bash
export RETRIEVER_API_KEY="pick-a-long-random-string"
python 2_rag/run_retriever.py        # serves on http://localhost:8000
```

> The code default is the placeholder `EXAMPLE_YOUR_API_KEY` — replace it. Do not
> expose the tunnel publicly without setting a real key.

Sanity check (in another terminal):

```bash
curl -s http://localhost:8000/                       # health
curl -s -X POST http://localhost:8000/search \
  -H "x-api-key: $RETRIEVER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query":"impact pathways for a security research project","top_k":3}'
```

---

## Step 2 — Expose it with a Cloudflare Tunnel

Quickest (ephemeral URL, good for testing):

```bash
cloudflared tunnel --url http://localhost:8000
```

`cloudflared` prints a public `https://<random>.trycloudflare.com` URL. For a
stable custom domain (e.g. `https://rag.yourdomain.org`), set up a **named
tunnel** with a DNS route — see Cloudflare's tunnel docs. Either way, you get one
HTTPS URL that forwards to `localhost:8000`.

---

## Step 3 — Add the Action to your Custom GPT

1. In the GPT editor → **Configure** → **Actions** → **Create new action**.
2. **Import the schema:** paste the contents of [`openapi.yaml`](openapi.yaml).
3. Edit the `servers[0].url` in the schema to **your tunnel URL** from Step 2.
4. **Authentication** → **API Key**:
   - Auth type: **API Key**
   - Header name: `x-api-key`
   - Key: the same value you set as `RETRIEVER_API_KEY`
5. Save. The GPT now has a `searchProposalChunks` tool calling `POST /search`.

---

## Step 4 — Paste the system prompt

Copy [`System_Prompt.md`](../System_Prompt.md) into the GPT's **Instructions**.
It encodes the retrieval discipline this pipeline expects:

- map the user's request to a `section_number` (or `section_title` fallback)
  **before** retrieving;
- issue exactly one retrieval call with deterministic filters;
- keep `top_k` small (default 4, never above 8);
- synthesise from retrieved chunks as exemplars — never copy raw chunk text.

---

## Step 5 — Test the loop

In the GPT, ask something that should trigger retrieval, e.g.:

> "Draft a 1.1 Objectives section for a Horizon Europe security project on
> maritime situational awareness, using prior proposals as exemplars."

The GPT should call the Action once with `section_number: "1.1"` (and a
programme/domain-rich query), receive chunks, and synthesise — not paste them.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `401` from the Action | `x-api-key` value in the Action ≠ `RETRIEVER_API_KEY` on the server. |
| `500 Search failed` | No vector store yet — run extraction + indexing first. |
| Empty `results` | Filters too strict (wrong `section_number`/`program`) or query too short — use ≥10 meaningful tokens. |
| Action can't reach the server | Tunnel down, or `servers.url` in the schema doesn't match the live tunnel URL. |

See [`../4_docs/chunking_and_retrieval_strategy.md`](../4_docs/chunking_and_retrieval_strategy.md)
for the full retrieval contract.
