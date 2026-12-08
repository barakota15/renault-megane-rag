import json
import uuid
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.config import (
    DOCUMENTS,
    ENV_PATH,
    FRONTEND_DIST_DIR,
    PROVIDERS,
    STRUCTURE_PATH,
)
from backend.database import (
    add_message,
    create_conversation,
    delete_conversation,
    get_conversation,
    get_coverage_stats,
    get_page,
    get_settings,
    init_db,
    list_conversations,
    update_conversation_summary,
    update_conversation_title,
    update_settings,
)
from backend.glossary import load_glossary, save_default_glossary_if_missing
from backend.llm_providers import (
    call_llm_chat,
    estimate_tokens,
    extract_cited_pages,
    rerank_candidates_with_llm,
    rewrite_query_with_llm,
    select_history_window,
    stream_llm_chat,
    summarize_overflow_turns,
)
from backend.pdf_service import count_rendered_pages, get_pdf_page_count, render_page, render_page_range
from backend.search import hybrid_search

app = FastAPI(title="Renault Mégane I Ph2 (K4M · DP0) Multi-Document Manual RAG", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    save_default_glossary_if_missing()


class SettingsUpdate(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    context_token_limit: Optional[int] = None
    top_k_pages: Optional[int] = None
    send_page_images: Optional[bool] = None
    language: Optional[str] = None


class CreateConversationReq(BaseModel):
    title: Optional[str] = None


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    provider: Optional[str] = None
    model: Optional[str] = None
    chapter_filter: Optional[str] = None
    doc_filter: Optional[str] = None


class RenderBatchReq(BaseModel):
    doc_id: str = "mr312"
    start_page: int
    end_page: int
    dpi: int = 150


def _mask_key(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 8:
        return "••••"
    return f"{val[:4]}••••{val[-4:]}"


def _sync_env_file(settings: dict[str, str]) -> None:
    lines = [
        f"GEMINI_API_KEY={settings.get('gemini_api_key', '')}",
        f"OPENAI_API_KEY={settings.get('openai_api_key', '')}",
        f"GROQ_API_KEY={settings.get('groq_api_key', '')}",
        f"DEFAULT_PROVIDER={settings.get('provider', 'gemini')}",
        f"DEFAULT_MODEL={settings.get('model', 'gemini-2.5-flash')}",
    ]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


@app.get("/api/health")
def health():
    stats = get_coverage_stats()
    return {
        "status": "ok",
        "documents_count": len(stats["documents"]),
        "total_pdf_pages": stats["total_pages"],
        "relevant_pages": stats["relevant_pages"],
        "rendered_pages": stats["rendered_pages"],
        "analyzed_pages": stats["analyzed_pages"],
        "coverage_percent": stats["coverage_percent"],
    }


@app.get("/api/providers")
def get_providers():
    return {"providers": PROVIDERS}


@app.get("/api/documents")
def api_documents():
    stats = get_coverage_stats()
    return {"documents": stats["documents"]}


@app.get("/api/settings")
def api_get_settings():
    s = get_settings()
    return {
        "provider": s["provider"],
        "model": s["model"],
        "has_gemini_key": bool(s.get("gemini_api_key")),
        "has_openai_key": bool(s.get("openai_api_key")),
        "has_groq_key": bool(s.get("groq_api_key")),
        "gemini_key_masked": _mask_key(s.get("gemini_api_key", "")),
        "openai_key_masked": _mask_key(s.get("openai_api_key", "")),
        "groq_key_masked": _mask_key(s.get("groq_api_key", "")),
        "context_token_limit": int(s.get("context_token_limit", "32000")),
        "top_k_pages": int(s.get("top_k_pages", "5")),
        "send_page_images": s.get("send_page_images", "true").lower() == "true",
        "language": s.get("language", "ar"),
    }


@app.put("/api/settings")
def api_update_settings(req: SettingsUpdate):
    updates: dict[str, Any] = {}
    if req.provider is not None:
        updates["provider"] = req.provider
    if req.model is not None:
        updates["model"] = req.model
    if req.gemini_api_key is not None and not req.gemini_api_key.startswith("••••") and "••••" not in req.gemini_api_key:
        updates["gemini_api_key"] = req.gemini_api_key.strip()
    if req.openai_api_key is not None and not req.openai_api_key.startswith("••••") and "••••" not in req.openai_api_key:
        updates["openai_api_key"] = req.openai_api_key.strip()
    if req.groq_api_key is not None and not req.groq_api_key.startswith("••••") and "••••" not in req.groq_api_key:
        updates["groq_api_key"] = req.groq_api_key.strip()
    if req.context_token_limit is not None:
        updates["context_token_limit"] = str(max(4000, min(1000000, req.context_token_limit)))
    if req.top_k_pages is not None:
        updates["top_k_pages"] = str(max(1, min(8, req.top_k_pages)))
    if req.send_page_images is not None:
        updates["send_page_images"] = "true" if req.send_page_images else "false"
    if req.language is not None:
        updates["language"] = req.language

    saved = update_settings(updates)
    _sync_env_file(saved)
    return api_get_settings()


@app.get("/api/coverage")
def api_coverage():
    return get_coverage_stats()


@app.get("/api/structure")
def api_structure():
    if STRUCTURE_PATH.exists():
        try:
            return json.loads(STRUCTURE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "manual_title": "Renault Mégane I Phase 2 (K4M + DP0) Multi-Document Manual",
        "total_pages": get_pdf_page_count("mr312") or 2492,
        "chapters": [],
        "wiring_legend": {},
    }


@app.get("/api/glossary")
def api_glossary():
    return {"entries": load_glossary()}


@app.get("/api/pages/{page_number}")
def api_get_page_meta(page_number: int, doc_id: str = Query(default="mr312")):
    if doc_id not in DOCUMENTS:
        raise HTTPException(status_code=404, detail=f"Unknown document: {doc_id}")
    total = get_pdf_page_count(doc_id)
    if page_number < 1 or page_number > total:
        raise HTTPException(status_code=404, detail=f"Page {page_number} out of range for {doc_id} (1..{total})")
    data = get_page(page_number, doc_id=doc_id)
    meta = DOCUMENTS[doc_id]
    return {
        "doc_id": doc_id,
        "doc_label": meta["short_label"],
        "doc_title": meta["title"],
        "page_number": page_number,
        "total_pages": total,
        "analyzed": data is not None,
        "data": data,
        "image_url": f"/api/pages/{page_number}/image?doc_id={doc_id}",
        "hires_url": f"/api/pages/{page_number}/image?doc_id={doc_id}&hires=true",
    }


@app.get("/api/pages/{page_number}/image")
def api_get_page_image(
    page_number: int,
    doc_id: str = Query(default="mr312"),
    hires: bool = Query(default=False),
):
    try:
        img_path = render_page(page_number, hires=hires, doc_id=doc_id)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))
    return FileResponse(str(img_path), media_type="image/webp", headers={"Cache-Control": "public, max-age=86400"})


@app.post("/api/render-batch")
def api_render_batch(req: RenderBatchReq):
    try:
        return render_page_range(req.start_page, req.end_page, dpi=req.dpi, doc_id=req.doc_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/search")
def api_search(
    q: str = Query(..., min_length=1),
    top_k: int = Query(default=5, ge=1, le=15),
    chapter: Optional[str] = None,
    doc_id: Optional[str] = None,
):
    return hybrid_search(q, top_k=top_k, chapter_filter=chapter, doc_filter=doc_id)


@app.get("/api/conversations")
def api_list_conversations():
    return {"conversations": list_conversations()}


@app.post("/api/conversations")
def api_create_conversation(req: CreateConversationReq):
    conv_id = uuid.uuid4().hex[:12]
    title = (req.title or "New Diagnostic Session").strip()[:80]
    return create_conversation(conv_id, title)


@app.get("/api/conversations/{conv_id}")
def api_get_conversation(conv_id: str):
    conv = get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@app.delete("/api/conversations/{conv_id}")
def api_delete_conversation(conv_id: str):
    delete_conversation(conv_id)
    return {"deleted": True, "id": conv_id}


@app.post("/api/chat")
async def api_chat(req: ChatRequest):
    settings = get_settings()
    provider = req.provider or settings["provider"]
    model = req.model or settings["model"]
    token_limit = int(settings.get("context_token_limit", "32000"))
    top_k = int(settings.get("top_k_pages", "5"))
    send_images = settings.get("send_page_images", "true").lower() == "true"

    key_map = {
        "gemini": settings.get("gemini_api_key", ""),
        "openai": settings.get("openai_api_key", ""),
        "groq": settings.get("groq_api_key", ""),
    }
    api_key = key_map.get(provider, "")

    conv_id = req.conversation_id
    if not conv_id:
        conv_id = uuid.uuid4().hex[:12]
        create_conversation(conv_id, req.message.strip()[:60])
    else:
        existing = get_conversation(conv_id)
        if not existing:
            create_conversation(conv_id, req.message.strip()[:60])
        elif len(existing["messages"]) == 0 and existing["title"] in ("New Diagnostic Session", "جلسة تشخيص جديدة"):
            update_conversation_title(conv_id, req.message.strip()[:60])

    conv = get_conversation(conv_id)
    prior_messages = conv["messages"] if conv else []
    rolling_summary = conv["rolling_summary"] if conv else ""
    summary_up_to = conv["summary_up_to_msg_id"] if conv else 0

    window = select_history_window(prior_messages, rolling_summary, summary_up_to, token_limit)

    user_msg_row = add_message(
        conversation_id=conv_id,
        role="user",
        content=req.message,
        token_estimate=estimate_tokens(req.message),
    )

    # 3-Stage Retrieval Pipeline: Stage 1 (LLM Query Rewrite) -> Stage 2 (18 Hybrid Candidates) -> Stage 3 (LLM Rerank)
    rewritten = await rewrite_query_with_llm(provider, model, api_key, req.message, window["selected_messages"])
    extra_qs = ((rewritten.get("english_queries") or []) + (rewritten.get("french_queries") or [])) if rewritten else None
    target_sys = rewritten.get("target_systems") if rewritten else None
    excluded_sys = rewritten.get("excluded_systems") if rewritten else None

    search_out = hybrid_search(
        req.message,
        top_k=18,
        chapter_filter=req.chapter_filter,
        doc_filter=req.doc_filter,
        extra_queries=extra_qs,
        target_systems=target_sys,
        excluded_systems=excluded_sys,
    )
    retrieved_pages = await rerank_candidates_with_llm(
        provider, model, api_key, req.message, search_out["results"], max_pages=top_k
    )

    active_summary = window["rolling_summary"]
    if window["overflow_for_summary"] and api_key:
        active_summary = await summarize_overflow_turns(
            provider=provider,
            model=model,
            api_key=api_key,
            existing_summary=active_summary,
            overflow_messages=window["overflow_for_summary"],
        )
        last_overflow_id = window["overflow_for_summary"][-1]["id"]
        update_conversation_summary(conv_id, active_summary, last_overflow_id)

    try:
        answer_text = await call_llm_chat(
            provider=provider,
            model=model,
            api_key=api_key,
            history_messages=window["selected_messages"],
            rolling_summary=active_summary,
            user_message=req.message,
            retrieved_pages=retrieved_pages,
            send_page_images=send_images,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

    cited = extract_cited_pages(answer_text)
    retrieved_summary = [
        {
            "doc_id": p["doc_id"],
            "doc_label": p["doc_label"],
            "doc_title": p["doc_title"],
            "page_number": p["page_number"],
            "chapter_or_system": p["chapter_or_system"],
            "section_title": p["section_title"],
            "score": p["score"],
            "has_wiring_diagram": p["has_wiring_diagram"],
        }
        for p in retrieved_pages
    ]

    assistant_msg_row = add_message(
        conversation_id=conv_id,
        role="assistant",
        content=answer_text,
        cited_pages=cited,
        retrieved_pages=retrieved_summary,
        provider=provider,
        model=model,
        token_estimate=estimate_tokens(answer_text),
    )

    updated_conv = get_conversation(conv_id)
    return {
        "conversation_id": conv_id,
        "user_message": user_msg_row,
        "assistant_message": assistant_msg_row,
        "retrieved_pages": retrieved_summary,
        "expansion": search_out["expansion"],
        "context_usage": {
            "used_tokens": updated_conv["total_tokens"] if updated_conv else 0,
            "limit_tokens": token_limit,
            "has_rolling_summary": bool(active_summary),
        },
    }


def _sse(event_obj: dict[str, Any]) -> str:
    return f"data: {json.dumps(event_obj, ensure_ascii=False)}\n\n"


@app.post("/api/chat/stream")
async def api_chat_stream(req: ChatRequest):
    """True SSE streaming endpoint with 3-stage retrieval status events, early sources, and token-by-token deltas."""
    settings = get_settings()
    provider = req.provider or settings["provider"]
    model = req.model or settings["model"]
    token_limit = int(settings.get("context_token_limit", "32000"))
    top_k = int(settings.get("top_k_pages", "5"))
    send_images = settings.get("send_page_images", "true").lower() == "true"
    lang = settings.get("language", "ar")

    key_map = {
        "gemini": settings.get("gemini_api_key", ""),
        "openai": settings.get("openai_api_key", ""),
        "groq": settings.get("groq_api_key", ""),
    }
    api_key = key_map.get(provider, "")

    conv_id = req.conversation_id
    if not conv_id:
        conv_id = uuid.uuid4().hex[:12]
        create_conversation(conv_id, req.message.strip()[:60])
    else:
        existing = get_conversation(conv_id)
        if not existing:
            create_conversation(conv_id, req.message.strip()[:60])
        elif len(existing["messages"]) == 0 and existing["title"] in ("New Diagnostic Session", "جلسة تشخيص جديدة"):
            update_conversation_title(conv_id, req.message.strip()[:60])

    conv = get_conversation(conv_id)
    prior_messages = conv["messages"] if conv else []
    rolling_summary = conv["rolling_summary"] if conv else ""
    summary_up_to = conv["summary_up_to_msg_id"] if conv else 0
    window = select_history_window(prior_messages, rolling_summary, summary_up_to, token_limit)

    add_message(
        conversation_id=conv_id,
        role="user",
        content=req.message,
        token_estimate=estimate_tokens(req.message),
    )

    async def event_generator():
        try:
            yield _sse({
                "type": "status",
                "stage": "rewriting",
                "conversation_id": conv_id,
                "label": "فهم السؤال وتوجيه البحث..." if lang == "ar" else "Understanding query & routing...",
            })
            rewritten = await rewrite_query_with_llm(provider, model, api_key, req.message, window["selected_messages"])
            extra_qs = ((rewritten.get("english_queries") or []) + (rewritten.get("french_queries") or [])) if rewritten else None
            target_sys = rewritten.get("target_systems") if rewritten else None
            excluded_sys = rewritten.get("excluded_systems") if rewritten else None

            yield _sse({
                "type": "status",
                "stage": "searching",
                "label": "البحث في 927 صفحة..." if lang == "ar" else "Searching 927 indexed pages...",
            })
            search_out = hybrid_search(
                req.message,
                top_k=18,
                chapter_filter=req.chapter_filter,
                doc_filter=req.doc_filter,
                extra_queries=extra_qs,
                target_systems=target_sys,
                excluded_systems=excluded_sys,
            )

            yield _sse({
                "type": "status",
                "stage": "reranking",
                "label": "تصفية أدق الصفحات..." if lang == "ar" else "Filtering & reranking relevant pages...",
            })
            retrieved_pages = await rerank_candidates_with_llm(
                provider, model, api_key, req.message, search_out["results"], max_pages=top_k
            )

            retrieved_summary = [
                {
                    "doc_id": p["doc_id"],
                    "doc_label": p["doc_label"],
                    "doc_title": p["doc_title"],
                    "page_number": p["page_number"],
                    "chapter_or_system": p["chapter_or_system"],
                    "section_title": p["section_title"],
                    "score": p["score"],
                    "has_wiring_diagram": p["has_wiring_diagram"],
                }
                for p in retrieved_pages
            ]

            # Emit matched sources immediately so Page Viewer opens right away
            yield _sse({"type": "sources", "conversation_id": conv_id, "pages": retrieved_summary})

            active_summary = window["rolling_summary"]
            if window["overflow_for_summary"] and api_key:
                active_summary = await summarize_overflow_turns(
                    provider=provider,
                    model=model,
                    api_key=api_key,
                    existing_summary=active_summary,
                    overflow_messages=window["overflow_for_summary"],
                )
                last_overflow_id = window["overflow_for_summary"][-1]["id"]
                update_conversation_summary(conv_id, active_summary, last_overflow_id)

            n_pages = len(retrieved_summary)
            yield _sse({
                "type": "status",
                "stage": "generating",
                "label": f"تحليل {n_pages} صفحات وكتابة الإجابة..." if lang == "ar" else f"Analyzing {n_pages} pages & streaming...",
            })

            full_chunks: list[str] = []
            async for delta in stream_llm_chat(
                provider=provider,
                model=model,
                api_key=api_key,
                history_messages=window["selected_messages"],
                rolling_summary=active_summary,
                user_message=req.message,
                retrieved_pages=retrieved_pages,
                send_page_images=send_images,
            ):
                full_chunks.append(delta)
                yield _sse({"type": "delta", "text": delta})

            answer_text = "".join(full_chunks).strip()
            cited = extract_cited_pages(answer_text)
            assistant_row = add_message(
                conversation_id=conv_id,
                role="assistant",
                content=answer_text,
                cited_pages=cited,
                retrieved_pages=retrieved_summary,
                provider=provider,
                model=model,
                token_estimate=estimate_tokens(answer_text),
            )
            updated_conv = get_conversation(conv_id)
            yield _sse({
                "type": "done",
                "conversation_id": conv_id,
                "message_id": assistant_row["id"],
                "cited_pages": cited,
                "retrieved_pages": retrieved_summary,
                "provider": provider,
                "model": model,
                "usage": {
                    "used_tokens": updated_conv["total_tokens"] if updated_conv else 0,
                    "limit_tokens": token_limit,
                    "has_rolling_summary": bool(active_summary),
                },
            })
        except Exception as e:
            yield _sse({"type": "error", "detail": str(e), "conversation_id": conv_id})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# Serve built React frontend SPA
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target = FRONTEND_DIST_DIR / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(str(target))
        index_html = FRONTEND_DIST_DIR / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))
        raise HTTPException(status_code=404, detail="Frontend not built yet")
