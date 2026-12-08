import json
import sqlite3
import time
from contextlib import contextmanager
from typing import Any, Optional

from backend.config import DB_PATH, DEFAULT_SETTINGS, DOCUMENTS, STRUCTURE_PATH


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _column_names(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {r[1] for r in rows}


def _migrate_to_multidoc(conn: sqlite3.Connection) -> None:
    """Safely migrate legacy single-doc `pages` / `page_embeddings` / `pages_fts` to multi-document
    WITHOUT losing any of the 527 existing mr312 pages or their offline embeddings."""
    cols = _column_names(conn, "pages")
    if not cols or "id" in cols:
        return  # Fresh DB or already migrated

    conn.execute("PRAGMA foreign_keys=OFF;")
    conn.executescript(
        """
        DROP TRIGGER IF EXISTS pages_ai;
        DROP TRIGGER IF EXISTS pages_ad;
        DROP TRIGGER IF EXISTS pages_au;
        DROP TABLE IF EXISTS pages_fts;

        ALTER TABLE pages RENAME TO pages_legacy;
        ALTER TABLE page_embeddings RENAME TO page_embeddings_legacy;

        CREATE TABLE pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_id TEXT NOT NULL DEFAULT 'mr312',
            doc_title TEXT NOT NULL DEFAULT '',
            page_number INTEGER NOT NULL,
            chapter_or_system TEXT NOT NULL DEFAULT '',
            section_title TEXT NOT NULL DEFAULT '',
            transcribed_text TEXT NOT NULL DEFAULT '',
            visual_description TEXT NOT NULL DEFAULT '',
            component_codes TEXT NOT NULL DEFAULT '',
            keywords TEXT NOT NULL DEFAULT '',
            has_wiring_diagram INTEGER NOT NULL DEFAULT 0,
            has_illustration INTEGER NOT NULL DEFAULT 0,
            analyzed_by TEXT NOT NULL DEFAULT 'antigravity-agent',
            batch_id TEXT NOT NULL DEFAULT '',
            analyzed_at REAL NOT NULL DEFAULT 0,
            image_path TEXT NOT NULL DEFAULT '',
            UNIQUE(doc_id, page_number)
        );

        INSERT INTO pages (
            doc_id, doc_title, page_number, chapter_or_system, section_title,
            transcribed_text, visual_description, component_codes, keywords,
            has_wiring_diagram, has_illustration, analyzed_by, batch_id,
            analyzed_at, image_path
        )
        SELECT
            'mr312',
            'Mégane I Factory Manual (Chassis, ABS, HVAC, Cluster, Body)',
            page_number, chapter_or_system, section_title,
            transcribed_text, visual_description, component_codes, keywords,
            has_wiring_diagram, has_illustration, analyzed_by, batch_id,
            analyzed_at, image_path
        FROM pages_legacy
        ORDER BY page_number ASC;

        CREATE TABLE page_embeddings (
            page_id INTEGER PRIMARY KEY REFERENCES pages(id) ON DELETE CASCADE,
            doc_id TEXT NOT NULL DEFAULT 'mr312',
            page_number INTEGER NOT NULL,
            model_name TEXT NOT NULL,
            dim INTEGER NOT NULL,
            embedding BLOB NOT NULL,
            updated_at REAL NOT NULL
        );

        INSERT INTO page_embeddings (page_id, doc_id, page_number, model_name, dim, embedding, updated_at)
        SELECT
            p.id, 'mr312', e.page_number, e.model_name, e.dim, e.embedding, e.updated_at
        FROM page_embeddings_legacy e
        JOIN pages p ON p.doc_id = 'mr312' AND p.page_number = e.page_number;

        DROP TABLE page_embeddings_legacy;
        DROP TABLE pages_legacy;
        """
    )

    batch_cols = _column_names(conn, "ingestion_batches")
    if batch_cols and "doc_id" not in batch_cols:
        conn.execute("ALTER TABLE ingestion_batches ADD COLUMN doc_id TEXT NOT NULL DEFAULT 'mr312';")

    conn.execute("PRAGMA foreign_keys=ON;")


def init_db() -> None:
    with db_session() as conn:
        # Check if legacy pages table exists and needs safe in-place migration
        exists = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='pages'"
        ).fetchone()
        if exists:
            _migrate_to_multidoc(conn)

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT NOT NULL DEFAULT 'mr312',
                doc_title TEXT NOT NULL DEFAULT '',
                page_number INTEGER NOT NULL,
                chapter_or_system TEXT NOT NULL DEFAULT '',
                section_title TEXT NOT NULL DEFAULT '',
                transcribed_text TEXT NOT NULL DEFAULT '',
                visual_description TEXT NOT NULL DEFAULT '',
                component_codes TEXT NOT NULL DEFAULT '',
                keywords TEXT NOT NULL DEFAULT '',
                has_wiring_diagram INTEGER NOT NULL DEFAULT 0,
                has_illustration INTEGER NOT NULL DEFAULT 0,
                analyzed_by TEXT NOT NULL DEFAULT 'antigravity-agent',
                batch_id TEXT NOT NULL DEFAULT '',
                analyzed_at REAL NOT NULL DEFAULT 0,
                image_path TEXT NOT NULL DEFAULT '',
                UNIQUE(doc_id, page_number)
            );

            CREATE INDEX IF NOT EXISTS idx_pages_doc_page ON pages(doc_id, page_number);

            CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(
                doc_id,
                doc_title,
                chapter_or_system,
                section_title,
                transcribed_text,
                visual_description,
                component_codes,
                keywords,
                content='pages',
                content_rowid='id',
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TRIGGER IF NOT EXISTS pages_ai AFTER INSERT ON pages BEGIN
                INSERT INTO pages_fts(
                    rowid, doc_id, doc_title, chapter_or_system, section_title,
                    transcribed_text, visual_description, component_codes, keywords
                ) VALUES (
                    new.id, new.doc_id, new.doc_title, new.chapter_or_system,
                    new.section_title, new.transcribed_text, new.visual_description,
                    new.component_codes, new.keywords
                );
            END;

            CREATE TRIGGER IF NOT EXISTS pages_ad AFTER DELETE ON pages BEGIN
                INSERT INTO pages_fts(
                    pages_fts, rowid, doc_id, doc_title, chapter_or_system, section_title,
                    transcribed_text, visual_description, component_codes, keywords
                ) VALUES (
                    'delete', old.id, old.doc_id, old.doc_title, old.chapter_or_system,
                    old.section_title, old.transcribed_text, old.visual_description,
                    old.component_codes, old.keywords
                );
            END;

            CREATE TRIGGER IF NOT EXISTS pages_au AFTER UPDATE ON pages BEGIN
                INSERT INTO pages_fts(
                    pages_fts, rowid, doc_id, doc_title, chapter_or_system, section_title,
                    transcribed_text, visual_description, component_codes, keywords
                ) VALUES (
                    'delete', old.id, old.doc_id, old.doc_title, old.chapter_or_system,
                    old.section_title, old.transcribed_text, old.visual_description,
                    old.component_codes, old.keywords
                );
                INSERT INTO pages_fts(
                    rowid, doc_id, doc_title, chapter_or_system, section_title,
                    transcribed_text, visual_description, component_codes, keywords
                ) VALUES (
                    new.id, new.doc_id, new.doc_title, new.chapter_or_system,
                    new.section_title, new.transcribed_text, new.visual_description,
                    new.component_codes, new.keywords
                );
            END;

            CREATE TABLE IF NOT EXISTS page_embeddings (
                page_id INTEGER PRIMARY KEY REFERENCES pages(id) ON DELETE CASCADE,
                doc_id TEXT NOT NULL DEFAULT 'mr312',
                page_number INTEGER NOT NULL,
                model_name TEXT NOT NULL,
                dim INTEGER NOT NULL,
                embedding BLOB NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_embed_doc_page ON page_embeddings(doc_id, page_number);

            CREATE TABLE IF NOT EXISTS ingestion_batches (
                batch_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL DEFAULT 'mr312',
                chapter_or_system TEXT NOT NULL DEFAULT '',
                start_page INTEGER NOT NULL,
                end_page INTEGER NOT NULL,
                pages_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'completed',
                notes TEXT NOT NULL DEFAULT '',
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                rolling_summary TEXT NOT NULL DEFAULT '',
                summary_up_to_msg_id INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                content TEXT NOT NULL,
                cited_pages TEXT NOT NULL DEFAULT '[]',
                retrieved_pages TEXT NOT NULL DEFAULT '[]',
                provider TEXT NOT NULL DEFAULT '',
                model TEXT NOT NULL DEFAULT '',
                token_estimate INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS manual_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

        # Ensure FTS5 index is synced if migration just occurred
        p_count = conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        if p_count > 0:
            fts_count = conn.execute("SELECT COUNT(*) FROM pages_fts").fetchone()[0]
            if fts_count != p_count:
                conn.execute("INSERT INTO pages_fts(pages_fts) VALUES('rebuild');")

        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (k, str(v)),
            )


def get_settings() -> dict[str, str]:
    with db_session() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        data = dict(DEFAULT_SETTINGS)
        for r in rows:
            data[r["key"]] = r["value"]
        return data


def update_settings(updates: dict[str, Any]) -> dict[str, str]:
    with db_session() as conn:
        for k, v in updates.items():
            if v is None:
                continue
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, str(v)),
            )
    return get_settings()


def upsert_page(
    page_number: int,
    chapter_or_system: str,
    section_title: str = "",
    transcribed_text: str = "",
    visual_description: str = "",
    component_codes: str = "",
    keywords: str = "",
    has_wiring_diagram: bool = False,
    has_illustration: bool = False,
    batch_id: str = "",
    image_path: str = "",
    analyzed_by: str = "antigravity-agent",
    doc_id: str = "mr312",
    doc_title: str = "",
) -> int:
    now = time.time()
    if not doc_title:
        doc_title = DOCUMENTS.get(doc_id, {}).get("title", doc_id)
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO pages (
                doc_id, doc_title, page_number, chapter_or_system, section_title,
                transcribed_text, visual_description, component_codes, keywords,
                has_wiring_diagram, has_illustration, analyzed_by,
                batch_id, analyzed_at, image_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(doc_id, page_number) DO UPDATE SET
                doc_title = excluded.doc_title,
                chapter_or_system = excluded.chapter_or_system,
                section_title = excluded.section_title,
                transcribed_text = excluded.transcribed_text,
                visual_description = excluded.visual_description,
                component_codes = excluded.component_codes,
                keywords = excluded.keywords,
                has_wiring_diagram = excluded.has_wiring_diagram,
                has_illustration = excluded.has_illustration,
                analyzed_by = excluded.analyzed_by,
                batch_id = excluded.batch_id,
                analyzed_at = excluded.analyzed_at,
                image_path = CASE WHEN excluded.image_path != '' THEN excluded.image_path ELSE pages.image_path END
            """,
            (
                doc_id,
                doc_title,
                page_number,
                chapter_or_system,
                section_title,
                transcribed_text,
                visual_description,
                component_codes,
                keywords,
                1 if has_wiring_diagram else 0,
                1 if has_illustration else 0,
                analyzed_by,
                batch_id,
                now,
                image_path,
            ),
        )
        row = conn.execute(
            "SELECT id FROM pages WHERE doc_id = ? AND page_number = ?",
            (doc_id, page_number),
        ).fetchone()
        return int(row["id"])


def record_batch(
    batch_id: str,
    chapter_or_system: str,
    start_page: int,
    end_page: int,
    pages_count: int,
    notes: str = "",
    status: str = "completed",
    doc_id: str = "mr312",
) -> None:
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO ingestion_batches (
                batch_id, doc_id, chapter_or_system, start_page, end_page,
                pages_count, status, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(batch_id) DO UPDATE SET
                doc_id = excluded.doc_id,
                chapter_or_system = excluded.chapter_or_system,
                start_page = excluded.start_page,
                end_page = excluded.end_page,
                pages_count = excluded.pages_count,
                status = excluded.status,
                notes = excluded.notes
            """,
            (batch_id, doc_id, chapter_or_system, start_page, end_page, pages_count, status, notes, time.time()),
        )


def get_page(page_number: int, doc_id: str = "mr312") -> Optional[dict[str, Any]]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM pages WHERE doc_id = ? AND page_number = ?",
            (doc_id, page_number),
        ).fetchone()
        return dict(row) if row else None


def get_relevant_page_set(doc_id: str = "mr312", total_pdf_pages: int = 2492) -> set[int]:
    """Return the exact set of INCLUDE page numbers for a document."""
    if doc_id != "mr312":
        # For supplements, check if manual_structure.json defines a skip list, else all pages
        skip_pages: set[int] = set()
        if STRUCTURE_PATH.exists():
            try:
                struct = json.loads(STRUCTURE_PATH.read_text(encoding="utf-8"))
                sup_meta = (struct.get("supplements") or {}).get(doc_id) or {}
                skip_pages = set(int(x) for x in sup_meta.get("skip_pages", []))
            except Exception:
                pass
        return set(range(1, total_pdf_pages + 1)) - skip_pages

    if not STRUCTURE_PATH.exists():
        return set(range(1, total_pdf_pages + 1))
    try:
        struct = json.loads(STRUCTURE_PATH.read_text(encoding="utf-8"))
        chapters = struct.get("chapters") or []
        included: set[int] = set()
        has_status = any("status" in c for c in chapters)
        if not has_status:
            return set(range(1, total_pdf_pages + 1))
        for ch in chapters:
            if ch.get("status") == "INCLUDE":
                s = max(1, int(ch["start_page"]))
                e = min(total_pdf_pages, int(ch.get("end_page", s)))
                included.update(range(s, e + 1))
        return included
    except Exception:
        return set(range(1, total_pdf_pages + 1))


def prune_skipped_pages(total_pdf_pages: int = 2492) -> int:
    relevant = get_relevant_page_set("mr312", total_pdf_pages)
    if not relevant:
        return 0
    with db_session() as conn:
        existing = [
            r[0]
            for r in conn.execute("SELECT page_number FROM pages WHERE doc_id = 'mr312'").fetchall()
        ]
        to_delete = [p for p in existing if p not in relevant]
        if to_delete:
            placeholders = ",".join("?" for _ in to_delete)
            conn.execute(
                f"DELETE FROM pages WHERE doc_id = 'mr312' AND page_number IN ({placeholders})",
                to_delete,
            )
        return len(to_delete)


def get_coverage_stats(doc_page_counts: Optional[dict[str, int]] = None) -> dict[str, Any]:
    from backend.pdf_service import get_pdf_page_count, count_rendered_pages

    if doc_page_counts is None:
        doc_page_counts = {did: get_pdf_page_count(did) for did in DOCUMENTS}

    with db_session() as conn:
        per_doc_rows = conn.execute(
            """
            SELECT
                p.doc_id,
                COUNT(*) AS analyzed_pages,
                SUM(p.has_wiring_diagram) AS wiring_pages,
                SUM(p.has_illustration) AS illustration_pages,
                (SELECT COUNT(*) FROM page_embeddings e WHERE e.doc_id = p.doc_id) AS embedded_pages
            FROM pages p
            GROUP BY p.doc_id
            """
        ).fetchall()
        per_doc_map = {r["doc_id"]: dict(r) for r in per_doc_rows}

        chapters = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    doc_id,
                    chapter_or_system,
                    COUNT(*) as analyzed_pages,
                    MIN(page_number) as min_page,
                    MAX(page_number) as max_page,
                    SUM(has_wiring_diagram) as wiring_pages,
                    SUM(has_illustration) as illustration_pages
                FROM pages
                GROUP BY doc_id, chapter_or_system
                ORDER BY doc_id ASC, min_page ASC
                """
            ).fetchall()
        ]

        batches = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM ingestion_batches ORDER BY created_at DESC LIMIT 60"
            ).fetchall()
        ]

    documents_stats: list[dict[str, Any]] = []
    grand_total_pages = 0
    grand_relevant_pages = 0
    grand_skipped_pages = 0
    grand_analyzed_pages = 0
    grand_embedded_pages = 0
    grand_wiring_pages = 0
    grand_illustration_pages = 0
    grand_rendered_pages = 0

    for did, meta in DOCUMENTS.items():
        if not meta["pdf_path"].exists():
            continue
        t_pages = doc_page_counts.get(did, 0)
        rel_set = get_relevant_page_set(did, t_pages)
        rel_count = len(rel_set)
        skip_count = max(0, t_pages - rel_count)
        drow = per_doc_map.get(did, {})
        an_count = int(drow.get("analyzed_pages", 0) or 0)
        emb_count = int(drow.get("embedded_pages", 0) or 0)
        wir_count = int(drow.get("wiring_pages", 0) or 0)
        ill_count = int(drow.get("illustration_pages", 0) or 0)
        ren_count = count_rendered_pages(did)

        documents_stats.append(
            {
                "doc_id": did,
                "short_label": meta["short_label"],
                "title": meta["title"],
                "title_ar": meta["title_ar"],
                "category": meta["category"],
                "total_pages": t_pages,
                "relevant_pages": rel_count,
                "skipped_pages": skip_count,
                "analyzed_pages": an_count,
                "embedded_pages": emb_count,
                "rendered_pages": ren_count,
                "wiring_pages": wir_count,
                "illustration_pages": ill_count,
                "coverage_percent": round((an_count / max(rel_count, 1)) * 100, 1),
            }
        )

        grand_total_pages += t_pages
        grand_relevant_pages += rel_count
        grand_skipped_pages += skip_count
        grand_analyzed_pages += an_count
        grand_embedded_pages += emb_count
        grand_wiring_pages += wir_count
        grand_illustration_pages += ill_count
        grand_rendered_pages += ren_count

    return {
        "total_pages": grand_total_pages,
        "relevant_pages": grand_relevant_pages,
        "skipped_pages": grand_skipped_pages,
        "analyzed_pages": grand_analyzed_pages,
        "embedded_pages": grand_embedded_pages,
        "rendered_pages": grand_rendered_pages,
        "wiring_pages": grand_wiring_pages,
        "illustration_pages": grand_illustration_pages,
        "coverage_percent": round((grand_analyzed_pages / max(grand_relevant_pages, 1)) * 100, 1),
        "documents": documents_stats,
        "chapters": chapters,
        "batches": batches,
        "next_batch_suggestion": None,
    }


def list_conversations() -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT c.*,
                (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count,
                (SELECT COALESCE(SUM(token_estimate), 0) FROM messages m WHERE m.conversation_id = c.id) AS total_tokens
            FROM conversations c
            ORDER BY c.updated_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def create_conversation(conv_id: str, title: str) -> dict[str, Any]:
    now = time.time()
    with db_session() as conn:
        conn.execute(
            "INSERT INTO conversations (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (conv_id, title, now, now),
        )
        row = conn.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,)).fetchone()
        return dict(row)


def get_conversation(conv_id: str) -> Optional[dict[str, Any]]:
    with db_session() as conn:
        row = conn.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,)).fetchone()
        if not row:
            return None
        conv = dict(row)
        msgs = conn.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id ASC",
            (conv_id,),
        ).fetchall()
        conv["messages"] = []
        for m in msgs:
            md = dict(m)
            md["cited_pages"] = json.loads(md["cited_pages"] or "[]")
            md["retrieved_pages"] = json.loads(md["retrieved_pages"] or "[]")
            conv["messages"].append(md)
        conv["total_tokens"] = sum(m["token_estimate"] for m in conv["messages"])
        return conv


def delete_conversation(conv_id: str) -> None:
    with db_session() as conn:
        conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))


def add_message(
    conversation_id: str,
    role: str,
    content: str,
    cited_pages: Optional[list[Any]] = None,
    retrieved_pages: Optional[list[dict[str, Any]]] = None,
    provider: str = "",
    model: str = "",
    token_estimate: int = 0,
) -> dict[str, Any]:
    now = time.time()
    if token_estimate <= 0:
        token_estimate = max(1, len(content) // 4)
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO messages (
                conversation_id, role, content, cited_pages, retrieved_pages,
                provider, model, token_estimate, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                conversation_id,
                role,
                content,
                json.dumps(cited_pages or []),
                json.dumps(retrieved_pages or []),
                provider,
                model,
                token_estimate,
                now,
            ),
        )
        conn.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (now, conversation_id),
        )
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (cur.lastrowid,)).fetchone()
        md = dict(row)
        md["cited_pages"] = json.loads(md["cited_pages"] or "[]")
        md["retrieved_pages"] = json.loads(md["retrieved_pages"] or "[]")
        return md


def update_conversation_summary(conversation_id: str, summary: str, up_to_msg_id: int) -> None:
    with db_session() as conn:
        conn.execute(
            "UPDATE conversations SET rolling_summary = ?, summary_up_to_msg_id = ?, updated_at = ? WHERE id = ?",
            (summary, up_to_msg_id, time.time(), conversation_id),
        )


def update_conversation_title(conversation_id: str, title: str) -> None:
    with db_session() as conn:
        conn.execute(
            "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
            (title, time.time(), conversation_id),
        )
