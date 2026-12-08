import re
from typing import Any, Optional

from backend.config import DOCUMENTS
from backend.database import db_session
from backend.embeddings import semantic_search
from backend.glossary import expand_query


def _sanitize_fts_query(text: str) -> str:
    tokens = re.findall(r"[\w\u0600-\u06FF]+", text)
    # Prefer informative tokens (>=2 chars)
    stop = {"the", "and", "for", "with", "from", "into", "that", "this", "are", "how", "what", "why", "في", "من", "على", "عن", "مش", "هل"}
    tokens = [t for t in tokens if len(t) >= 2 and t.lower() not in stop][:22]
    if not tokens:
        return ""
    return " OR ".join(f'"{t}"' for t in tokens)


def _system_matches(chapter_or_system: str, section_title: str, doc_id: str, sys_tag: str) -> bool:
    hay = f"{chapter_or_system} {section_title} {doc_id}".lower()
    tag = sys_tag.lower().strip()
    if not tag:
        return False
    if tag in hay:
        return True
    parts = [p.strip() for p in re.split(r"[/,&\- ]+", tag) if len(p.strip()) >= 3]
    return any(p in hay for p in parts)


def hybrid_search(
    query: str,
    top_k: int = 5,
    chapter_filter: Optional[str] = None,
    doc_filter: Optional[str] = None,
    extra_queries: Optional[list[str]] = None,
    target_systems: Optional[list[str]] = None,
    excluded_systems: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Stage 2 — Broad Multi-Document Hybrid Candidate Retrieval:
    1. Expand query via Egyptian Arabic <-> EN <-> FR glossary (plus optional Stage 1 LLM rewritten queries).
    2. Run SQLite FTS5 BM25 across rewritten English/French/original queries.
    3. Run local offline FastEmbed cosine search over the English/French/original query.
    4. Fuse with RRF + strong target_systems boost & excluded_systems penalty.
    """
    expansion = expand_query(query)

    # Combine glossary + LLM rewritten queries
    search_queries: list[str] = []
    if extra_queries:
        search_queries.extend([q.strip() for q in extra_queries if q and q.strip()])
    if expansion["english_terms"]:
        search_queries.append(" ".join(expansion["english_terms"][:8]))
    if expansion["french_terms"]:
        search_queries.append(" ".join(expansion["french_terms"][:4]))

    combined_en_fr = " ".join(search_queries).strip()
    semantic_query = combined_en_fr if combined_en_fr else expansion["expanded_query"]
    fts_source = f"{combined_en_fr} {query}".strip() if combined_en_fr else expansion["expanded_query"]

    boosted_systems = list(dict.fromkeys((target_systems or []) + expansion["boosted_systems"]))
    penalized_systems = [
        s
        for s in dict.fromkeys((excluded_systems or []) + expansion["excluded_systems"])
        if s.lower() not in {b.lower() for b in boosted_systems}
    ]

    fts_ranks: dict[int, int] = {}
    fts_query = _sanitize_fts_query(fts_source)

    with db_session() as conn:
        if fts_query:
            try:
                sql = """
                    SELECT p.id, bm25(pages_fts, 1.0, 1.5, 2.2, 2.4, 1.0, 1.3, 2.5, 2.0) AS score
                    FROM pages_fts
                    JOIN pages p ON p.id = pages_fts.rowid
                    WHERE pages_fts MATCH ?
                """
                params: list[Any] = [fts_query]
                if chapter_filter:
                    sql += " AND lower(p.chapter_or_system) LIKE ?"
                    params.append(f"%{chapter_filter.lower()}%")
                if doc_filter:
                    sql += " AND p.doc_id = ?"
                    params.append(doc_filter)
                sql += " ORDER BY score ASC LIMIT 45"
                rows = conn.execute(sql, params).fetchall()
                for rank, r in enumerate(rows, start=1):
                    fts_ranks[int(r["id"])] = rank
            except Exception:
                pass

    # Local offline embedding search (prefer clean English/French rewritten query when available)
    sem_ranks: dict[int, int] = {}
    sem_sims: dict[int, float] = {}
    try:
        sem_hits = semantic_search(semantic_query, limit=45, doc_id=doc_filter)
        for rank, (pid, sim) in enumerate(sem_hits, start=1):
            sem_ranks[pid] = rank
            sem_sims[pid] = sim
    except Exception:
        pass

    candidate_ids = set(fts_ranks.keys()) | set(sem_ranks.keys())
    if not candidate_ids:
        return {"expansion": expansion, "results": []}

    with db_session() as conn:
        placeholders = ",".join("?" for _ in candidate_ids)
        rows = conn.execute(
            f"SELECT * FROM pages WHERE id IN ({placeholders})",
            list(candidate_ids),
        ).fetchall()

    full_q_lower = f"{query} {combined_en_fr}".lower()
    is_dp0_q = any(k in full_q_lower for k in ["dp0", "al4", "evm", "solenoid", "gearbox", "transmission", "فتيس", "سولينويد", "بلوف", "بلف ضغط"])
    is_k4m_q = any(k in full_q_lower for k in ["k4m", "sirius", "timing", "camshaft", "crankshaft", "tdc", "كاتين", "توقيت", "سلندر", "موبين"])
    is_fuel_q = any(k in full_q_lower for k in ["fuel", "sender", "jauge", "tank", "عوام", "طرمب", "طلمب", "بنزين"])
    is_wiring_q = any(k in full_q_lower for k in ["wiring", "pinout", "connector", "wire", "fuse", "relay", "earth", "brake switch", "stop light", "ضفير", "فيش", "كهرباء", "سلك", "أسلاك", "فيوز", "سويتش", "مخطط"])

    k_rrf = 28.0
    scored: list[dict[str, Any]] = []
    for r in rows:
        page = dict(r)
        pid = int(page["id"])
        did = page["doc_id"]
        chap = page["chapter_or_system"]
        sect = page["section_title"]

        if chapter_filter and chapter_filter.lower() not in chap.lower():
            continue
        if doc_filter and did != doc_filter:
            continue

        score = 0.0
        if pid in fts_ranks:
            score += 1.25 / (k_rrf + fts_ranks[pid])
        if pid in sem_ranks:
            score += 1.0 / (k_rrf + sem_ranks[pid])
            score += max(0.0, sem_sims.get(pid, 0.0)) * 0.025

        # Strong boost for target_systems, strong penalty for excluded_systems
        if any(_system_matches(chap, sect, did, s) for s in boosted_systems):
            score *= 1.55
        if any(_system_matches(chap, sect, did, s) for s in penalized_systems):
            score *= 0.25

        # Dedicated domain/document boosts
        if is_dp0_q and did in ("dp0_23a", "dp0_parts"):
            score *= 1.35
        if is_k4m_q and did in ("k4m_nt3784a", "k4m_overhaul", "k4m_fs584", "k4m_wiring"):
            score *= 1.30
        if is_fuel_q and (
            "fuel" in chap.lower()
            or "fuel" in sect.lower()
            or "sender" in sect.lower()
            or "jauge" in page["transcribed_text"].lower()
            or (did == "mr312" and (293 <= page["page_number"] <= 302 or 922 <= page["page_number"] <= 924))
        ):
            score *= 1.65
        if is_wiring_q and (page["has_wiring_diagram"] or did in ("nt8145a", "k4m_wiring")):
            score *= 1.25

        doc_meta = DOCUMENTS.get(did, {})
        doc_label = doc_meta.get("short_label", did)

        scored.append(
            {
                "id": pid,
                "doc_id": did,
                "doc_label": doc_label,
                "doc_title": page["doc_title"] or doc_meta.get("title", did),
                "page_number": page["page_number"],
                "chapter_or_system": chap,
                "section_title": sect,
                "transcribed_text": page["transcribed_text"],
                "visual_description": page["visual_description"],
                "component_codes": page["component_codes"],
                "keywords": page["keywords"],
                "has_wiring_diagram": bool(page["has_wiring_diagram"]),
                "has_illustration": bool(page["has_illustration"]),
                "score": round(score, 5),
                "fts_rank": fts_ranks.get(pid),
                "semantic_rank": sem_ranks.get(pid),
                "semantic_sim": round(sem_sims[pid], 3) if pid in sem_sims else None,
            }
        )

    scored.sort(key=lambda x: x["score"], reverse=True)
    return {
        "expansion": {
            **expansion,
            "target_systems": boosted_systems,
            "excluded_systems": penalized_systems,
            "extra_queries": extra_queries or [],
        },
        "results": scored[:top_k],
    }
