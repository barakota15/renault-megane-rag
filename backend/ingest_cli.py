"""
Agent-Driven Multi-Document Knowledge Base Ingestion CLI (ZERO external API calls).
"""
import argparse
import json
from pathlib import Path

from backend.config import DOCUMENTS
from backend.database import init_db, upsert_page, record_batch, get_coverage_stats
from backend.embeddings import embed_pages
from backend.pdf_service import render_page_range, get_page_image_path


def cmd_render(args):
    res = render_page_range(args.start, args.end, dpi=args.dpi, force=args.force, doc_id=args.doc_id)
    print(json.dumps(res, indent=2))


def cmd_ingest_json(args):
    init_db()
    path = Path(args.file)
    payload = json.loads(path.read_text(encoding="utf-8"))
    doc_id = args.doc_id or payload.get("doc_id") or "mr312"
    doc_title = payload.get("doc_title") or DOCUMENTS.get(doc_id, {}).get("title", doc_id)
    batch_id = payload.get("batch_id") or path.stem
    chapter_default = payload.get("chapter_or_system", "")
    notes = payload.get("notes", "")
    pages = payload.get("pages", [])

    ingested_ids: list[int] = []
    ingested_numbers: list[int] = []
    for p in pages:
        pno = int(p["page_number"])
        p_doc_id = p.get("doc_id") or doc_id
        img_path = get_page_image_path(pno, hires=False, doc_id=p_doc_id)
        pid = upsert_page(
            page_number=pno,
            chapter_or_system=p.get("chapter_or_system", chapter_default),
            section_title=p.get("section_title", ""),
            transcribed_text=p.get("transcribed_text", ""),
            visual_description=p.get("visual_description", ""),
            component_codes=p.get("component_codes", ""),
            keywords=p.get("keywords", ""),
            has_wiring_diagram=bool(p.get("has_wiring_diagram", False)),
            has_illustration=bool(p.get("has_illustration", False)),
            batch_id=batch_id,
            image_path=str(img_path) if img_path.exists() else "",
            analyzed_by="antigravity-agent",
            doc_id=p_doc_id,
            doc_title=p.get("doc_title") or doc_title,
        )
        ingested_ids.append(pid)
        ingested_numbers.append(pno)

    if ingested_numbers:
        record_batch(
            batch_id=batch_id,
            chapter_or_system=chapter_default or (pages[0].get("chapter_or_system", "") if pages else ""),
            start_page=min(ingested_numbers),
            end_page=max(ingested_numbers),
            pages_count=len(ingested_numbers),
            notes=notes,
            status="completed",
            doc_id=doc_id,
        )

    embedded = 0
    if not args.skip_embed and ingested_ids:
        embedded = embed_pages(ingested_ids)

    stats = get_coverage_stats()
    print(
        json.dumps(
            {
                "doc_id": doc_id,
                "batch_id": batch_id,
                "ingested": len(ingested_numbers),
                "embedded": embedded,
                "total_analyzed": stats["analyzed_pages"],
                "total_relevant": stats["relevant_pages"],
                "coverage_percent": stats["coverage_percent"],
            },
            indent=2,
        )
    )


def cmd_embed_missing(args):
    init_db()
    n = embed_pages(None, doc_id=args.doc_id)
    print(json.dumps({"embedded": n, "doc_id": args.doc_id or "all"}))


def cmd_status(args):
    init_db()
    stats = get_coverage_stats()
    print(json.dumps(stats, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Mégane I Ph2 Multi-Doc Agent Ingestion CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_render = sub.add_parser("render")
    p_render.add_argument("--doc-id", type=str, default="mr312")
    p_render.add_argument("--start", type=int, required=True)
    p_render.add_argument("--end", type=int, required=True)
    p_render.add_argument("--dpi", type=int, default=150)
    p_render.add_argument("--force", action="store_true")
    p_render.set_defaults(func=cmd_render)

    p_ingest = sub.add_parser("ingest")
    p_ingest.add_argument("--file", type=str, required=True)
    p_ingest.add_argument("--doc-id", type=str, default=None)
    p_ingest.add_argument("--skip-embed", action="store_true")
    p_ingest.set_defaults(func=cmd_ingest_json)

    p_embed = sub.add_parser("embed")
    p_embed.add_argument("--doc-id", type=str, default=None)
    p_embed.set_defaults(func=cmd_embed_missing)

    p_status = sub.add_parser("status")
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
