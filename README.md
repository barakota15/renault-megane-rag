# Renault Mégane I Phase 2 (K4M · DP0) — Multimodal Repair Manual RAG

Local-first multimodal workshop & electrical schematic RAG web application for **Renault Mégane I Phase 2 (2001 · 1.6 16V K4M · Sirius 32 / 32N · Automatic DP0)**.

## Highlights
- **Multi-Document Knowledge Base (927 Visually Analyzed Pages across 8 Manuals)**:
  - `MR312` (527 shared chassis/ABS/HVAC/cluster/wiring pages; 1,965 irrelevant diesel/manual/AD4 pages skipped)
  - `DP0 23A` (36 pages — Official Section 23A DP0 Automatic Gearbox)
  - `DP0 Parts` (4 pages — Exploded clutches, brakes & solenoids catalogue)
  - `K4M NT3784A` (197 pages — Official K4M/K4J 16V Engine Workshop Manual)
  - `K4M Overhaul` (38 pages — K4M 1.6 16V Engine Overhaul)
  - `K4M Specs` (1 page — FS5840120 K4M-700 torque & timing sheet)
  - `K4M Wiring` (7 pages — K4M-700 Engine Management schematics)
  - `NT8145A` (117 pages — 1999 Mégane Electrical Wiring Diagrams)
- **3-Stage Retrieval Pipeline**: Fast LLM query rewriter & system router (Egyptian Arabic ↔ English ↔ French) → Hybrid SQLite FTS5 + offline local `fastembed` (`intfloat/multilingual-e5-small`) candidate retrieval → Strict LLM relevance reranking & filtering.
- **Native SSE Streaming**: Token-by-token streaming for **Google Gemini**, **OpenAI**, and **Groq** with live stage indicators, early source loading, and Stop Generating.
- **Carbon/Graphite macOS UI**: Full Arabic (RTL) & English (LTR) support, KaTeX math rendering, strict BiDi isolation, clickable `[DOC_LABEL · p.X]` citations, and a high-res pan/zoom/rotate/300 DPI schematic viewer.

## Quick Start (macOS Apple Silicon)

1. **Create Python 3.12 venv & install backend dependencies**:
   ```bash
   uv venv --python 3.12 .venv
   uv pip install --python .venv/bin/python -r requirements.txt
   ```
2. **Build frontend**:
   ```bash
   cd frontend && npm install && npm run build && cd ..
   ```
3. **Place your local PDFs** in `./data/manual.pdf` and `./data/supplements/`, then restore `manual.db` from `./data/batches/` + compute offline embeddings:
   ```bash
   for f in data/batches/*.json; do
     .venv/bin/python -m backend.ingest_cli ingest --file "$f" --skip-embed
   done
   .venv/bin/python -m backend.ingest_cli embed
   ```
4. **Launch**: Double-click `Start-App.command` (or run `.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8765`) and open `http://127.0.0.1:8765`. Paste your Gemini, OpenAI, or Groq API key in **Settings**.
