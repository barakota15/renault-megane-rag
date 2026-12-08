# PRODUCT.md — Mégane II Multimodal Repair Manual RAG

## Product Identity
- **Name**: Mégane II Workshop Intelligence (`Mégane RAG`)
- **Surface Mode**: `Operate` — a high-precision diagnostic and workshop reference tool for mechanics and owners working on Renault Mégane II (2,492-page factory repair & electrical wiring manual).
- **Audience**: Egyptian Arabic & English-speaking technicians, mechanics, and DIY enthusiasts diagnosing mechanical, electrical, UCH, K4M engine, DP0 gearbox, ABS/ESP, and wiring faults.
- **Platform**: Local macOS Apple Silicon (M1) web application served at `http://127.0.0.1:8765`, launched via 1-click `Start-App.command`.

## Core Capabilities
1. **Zero-API Local Indexing & Agent-Driven Knowledge Base**:
   - Every page of `./data/manual.pdf` is visually read and interpreted by the setup agent (text, torque specs, fault codes, connector pinouts, wire colors/numbers, exploded diagrams) and stored in `./data/manual.db` (SQLite + FTS5 + offline local embeddings).
   - Live Knowledge Base Coverage panel tracking `X / 2,492` analyzed pages, batch status, and resume protocol.
2. **Grounded Multimodal AI Mechanic Chat**:
   - Runtime multi-provider support (Google Gemini, OpenAI, Groq) using the user's own API key saved locally.
   - True persistent conversation memory (multi-thread SQLite history, context window meter, configurable token budget, automatic rolling summary).
   - Query expansion via Egyptian Arabic ↔ English ↔ French Renault glossary → Hybrid Search (FTS5 + local embeddings + chapter boost) → top 3–5 retrieved pages + high-res page images sent to the model.
   - Strict `[Page X]` citations linked directly to the schematic viewer.
3. **High-Res Schematic & Page Viewer**:
   - Interactive pan, zoom (with on-demand 300 DPI rendering), 90° rotate, retrieved pages strip, and direct jump-to-page navigation.

## Assumptions (inferred from brief)
- Primary usage is on desktop/laptop screens (1280px–1920px) in dim workshop or desk lighting, making a neutral carbon/graphite dark palette the natural default.
- Both Arabic (RTL) and English (LTR) layouts must be first-class, switchable instantaneously without page reload.
