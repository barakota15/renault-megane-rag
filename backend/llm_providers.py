import base64
import json
import re
from typing import Any, AsyncGenerator, Optional
import httpx

from backend.config import DOC_LABEL_TO_ID, DOCUMENTS, PROVIDERS
from backend.pdf_service import render_page

SYSTEM_PROMPT = """You are an expert Renault Mégane I Phase 2 (2001) master technician and electrical diagnostics specialist.
TARGET VEHICLE:
- Model: Renault Mégane I Phase 2 (2001)
- Engine: 1.6 16V K4M petrol (Sirius 32 / 32N ECU)
- Gearbox: Automatic DP0 (TA96 / TA2000)
- Body Electrical: UCBIC (645) + shared Mégane I chassis, brakes/ABS, cooling, fuel system/sender, steering/suspension, HVAC/AC, instrument cluster, and NT 8145A / K4M-700 electrical wiring schematics.

You answer user questions strictly grounded in the retrieved repair manual pages (both the high-resolution page images and the verified transcriptions/visual descriptions provided below).

STRICT GROUNDING RULES:
1. ALWAYS cite exact source document and page numbers in square brackets using the exact format `[DOC_LABEL · p.X]`, for example:
   - `[DP0 23A · p.14]`
   - `[DP0 Parts · p.2]`
   - `[K4M NT3784A · p.42]`
   - `[K4M Overhaul · p.18]`
   - `[K4M Specs · p.1]`
   - `[K4M Wiring · p.3]`
   - `[NT8145A · p.114]`
   - `[MR312 · p.295]`
2. NEVER invent, guess, or extrapolate pinouts, wire colors, wire numbers, fuse ratings, or torque specifications that are not explicitly visible in the provided manual pages.
3. NEVER give specs from irrelevant variants (diesel F8Q/F9Q, manual JB1/JB3/JC5, older AD4 automatic, or Mégane II UPC 1337).
4. FORMATTING & UNITS:
   - Use clean plain Unicode for everyday technical measurements and units: `300 Ω`, `2.7 bar`, `89 °C`, `12 V`, `20 Nm`, `±5 %` — do NOT wrap simple values or units in LaTeX `$...$`.
   - Reserve LaTeX `$...$` / `$$...$$` strictly for genuine multi-term mathematical formulas or equations (e.g., `$$R_{total} = R_1 + R_2$$`).
   - Wrap technical codes, connector pins, and wire identifiers in inline backticks (e.g., `` `Sirius 32` ``, `` `P5 B7` ``, `` `K4M-700` ``) so Arabic/English text stays clean and readable.
5. Respond in the same language the user writes in (Egyptian Arabic, Modern Standard Arabic, or English). Structure diagnostic and repair answers cleanly with concise diagnosis, numbered steps, clean markdown tables for specs/pinouts, and clickable `[DOC_LABEL · p.X]` citations throughout."""


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def extract_cited_pages(text: str) -> list[dict[str, Any]]:
    seen: set[tuple[str, int]] = set()
    ordered: list[dict[str, Any]] = []

    for m in re.finditer(r"\[([A-Za-z0-9 _\-]+?)\s*[·•,|/\-]\s*(?:p\.?|page|صفحة)\s*(\d+)\]", text, flags=re.IGNORECASE):
        raw_label = m.group(1).strip().lower()
        pno = int(m.group(2))
        did = DOC_LABEL_TO_ID.get(raw_label)
        if did and (did, pno) not in seen:
            seen.add((did, pno))
            ordered.append({"doc_id": did, "doc_label": DOCUMENTS[did]["short_label"], "page_number": pno})

    for m in re.finditer(r"\[(?:Page|صفحة|p\.?)\s*(\d+)\]", text, flags=re.IGNORECASE):
        pno = int(m.group(1))
        if ("mr312", pno) not in seen:
            seen.add(("mr312", pno))
            ordered.append({"doc_id": "mr312", "doc_label": "MR312", "page_number": pno})

    return ordered


def _fast_utility_model(provider: str, fallback_model: str) -> str:
    if provider == "gemini":
        return "gemini-2.5-flash"
    if provider == "openai":
        return "gpt-4o-mini"
    if provider == "groq":
        return "llama-3.3-70b-versatile"
    return fallback_model


def _extract_json_block(text: str) -> Optional[dict[str, Any]]:
    text = text.strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


async def _fast_text_completion(provider: str, model: str, api_key: str, system_prompt: str, user_prompt: str) -> str:
    fast_model = _fast_utility_model(provider, model)
    if provider == "gemini":
        return await _call_gemini(api_key, fast_model, system_prompt, [], user_prompt, [])
    elif provider == "openai":
        return await _call_openai_compat(
            "https://api.openai.com/v1/chat/completions",
            api_key,
            fast_model,
            system_prompt,
            [],
            user_prompt,
            [],
        )
    elif provider == "groq":
        return await _call_openai_compat(
            "https://api.groq.com/openai/v1/chat/completions",
            api_key,
            fast_model,
            system_prompt,
            [],
            user_prompt,
            [],
        )
    raise ValueError(f"Unsupported provider: {provider}")


async def rewrite_query_with_llm(
    provider: str,
    model: str,
    api_key: str,
    user_message: str,
    recent_messages: list[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    """Stage 1: Fast LLM Query Rewriter & System Router returning strict JSON."""
    if not api_key or not api_key.strip():
        return None

    context_lines = []
    for m in recent_messages[-4:]:
        context_lines.append(f"{m['role'].upper()}: {m['content'][:300]}")
    ctx_str = "\n".join(context_lines) if context_lines else "(new conversation)"

    sys_p = (
        "You are a Renault Mégane I Phase 2 (K4M 1.6 16V + Sirius 32 + DP0 Automatic) search router.\n"
        "Convert the user's question (which may be in Egyptian Arabic, Arabic, French, or English) into precise workshop search queries.\n"
        "Return ONLY valid JSON with keys:\n"
        '- "english_queries": array of 2 to 4 concise English Renault workshop search phrases\n'
        '- "french_queries": array of 1 to 2 concise French Renault workshop terms\n'
        '- "target_systems": array of 1 to 3 relevant systems chosen from: ["Fuel System", "Engine K4M", "Gearbox DP0", "Brakes / ABS", "Cooling", "HVAC / Air Conditioning", "Steering", "Suspension / Axles", "Instrument Panel", "Body Electrical", "Wiring / Electrical", "Values & Settings"]\n'
        '- "excluded_systems": array of clearly unrelated systems to penalize (e.g. for fuel sender, exclude ["Brakes / ABS", "Suspension / Axles", "Gearbox DP0"])'
    )
    user_p = f"RECENT CONTEXT:\n{ctx_str}\n\nCURRENT USER QUESTION:\n{user_message}\n\nOutput strict JSON only."
    try:
        raw = await _fast_text_completion(provider, model, api_key.strip(), sys_p, user_p)
        parsed = _extract_json_block(raw)
        if parsed:
            return {
                "english_queries": [str(x) for x in (parsed.get("english_queries") or [])][:4],
                "french_queries": [str(x) for x in (parsed.get("french_queries") or [])][:2],
                "target_systems": [str(x) for x in (parsed.get("target_systems") or [])][:3],
                "excluded_systems": [str(x) for x in (parsed.get("excluded_systems") or [])][:5],
            }
    except Exception:
        pass
    return None


async def rerank_candidates_with_llm(
    provider: str,
    model: str,
    api_key: str,
    user_message: str,
    candidates: list[dict[str, Any]],
    max_pages: int = 5,
) -> list[dict[str, Any]]:
    """Stage 3: Strict Relevance Reranking & Filtering over top 18 hybrid candidates."""
    if not candidates:
        return []
    if not api_key or not api_key.strip():
        return candidates[:max_pages]

    cand_lines = []
    for idx, c in enumerate(candidates, start=1):
        snippet = (c.get("transcribed_text") or c.get("visual_description") or "").replace("\n", " ")[:240]
        cand_lines.append(
            f"{idx}. [{c['doc_label']} · p.{c['page_number']}] ({c['chapter_or_system']}) "
            f"Title: {c['section_title']} | Snippet: {snippet}"
        )

    sys_p = (
        "You are a strict relevance judge for a Renault Mégane I Phase 2 (K4M + DP0) repair manual.\n"
        f"From the numbered candidate pages below, select ONLY the pages (up to {max_pages}) that genuinely answer or directly support the user's question.\n"
        "STRICT RULES:\n"
        "- REJECT completely off-topic chapters (for example, NEVER pick ABS/Brake pages for a fuel sender or engine timing question).\n"
        "- If only 1, 2, or 3 pages truly match, return ONLY those — never pad with unrelated pages.\n"
        '- Return ONLY valid JSON: {"selected_indices": [1, 4, ...]} ordered from most relevant to least relevant.'
    )
    user_p = f"USER QUESTION:\n{user_message}\n\nCANDIDATE PAGES:\n" + "\n".join(cand_lines) + "\n\nReturn strict JSON only."

    try:
        raw = await _fast_text_completion(provider, model, api_key.strip(), sys_p, user_p)
        parsed = _extract_json_block(raw)
        if parsed and isinstance(parsed.get("selected_indices"), list):
            chosen: list[dict[str, Any]] = []
            seen = set()
            for idx_raw in parsed["selected_indices"]:
                try:
                    idx = int(idx_raw)
                except Exception:
                    continue
                if 1 <= idx <= len(candidates) and idx not in seen:
                    seen.add(idx)
                    chosen.append(candidates[idx - 1])
                    if len(chosen) >= max_pages:
                        break
            if chosen:
                return chosen
    except Exception:
        pass

    return candidates[:max_pages]


def _model_supports_vision(provider: str, model: str) -> bool:
    prov = PROVIDERS.get(provider, {})
    for m in prov.get("models", []):
        if m["id"] == model:
            return bool(m.get("vision", False))
    return provider in ("gemini", "openai")


def _load_page_b64(doc_id: str, page_number: int) -> tuple[str, str]:
    path = render_page(page_number, hires=False, doc_id=doc_id)
    data = path.read_bytes()
    return base64.b64encode(data).decode("ascii"), "image/webp"


def build_rag_context_block(retrieved_pages: list[dict[str, Any]]) -> str:
    if not retrieved_pages:
        return (
            "NO MATCHING INDEXED PAGES FOUND in manual.db for this query. "
            "Inform the user politely and suggest refining the query or browsing the Sources/Chapters panel."
        )

    blocks = []
    for p in retrieved_pages:
        label = p.get("doc_label") or DOCUMENTS.get(p.get("doc_id", "mr312"), {}).get("short_label", "MR312")
        block = [
            f"=== [{label} · p.{p['page_number']}] | {p.get('doc_title', '')} | {p['chapter_or_system']} | {p.get('section_title', '')} ===",
        ]
        if p.get("component_codes"):
            block.append(f"Component Codes: {p['component_codes']}")
        if p.get("transcribed_text"):
            block.append(f"Transcribed Text:\n{p['transcribed_text']}")
        if p.get("visual_description"):
            block.append(f"Visual / Schematic Description:\n{p['visual_description']}")
        blocks.append("\n".join(block))
    return "\n\n".join(blocks)


def select_history_window(
    messages: list[dict[str, Any]],
    rolling_summary: str,
    summary_up_to_msg_id: int,
    token_limit: int,
) -> dict[str, Any]:
    history_budget = max(2000, int(token_limit * 0.55))
    unsummarized = [m for m in messages if m["id"] > summary_up_to_msg_id]

    selected: list[dict[str, Any]] = []
    used = estimate_tokens(rolling_summary) if rolling_summary else 0

    for msg in reversed(unsummarized):
        t = msg.get("token_estimate") or estimate_tokens(msg["content"])
        if used + t > history_budget and len(selected) >= 2:
            break
        selected.append(msg)
        used += t

    selected.reverse()
    selected_ids = {m["id"] for m in selected}
    overflow_for_summary = [m for m in unsummarized if m["id"] not in selected_ids]

    return {
        "rolling_summary": rolling_summary,
        "selected_messages": selected,
        "overflow_for_summary": overflow_for_summary,
        "history_tokens": used,
        "history_budget": history_budget,
    }


def _prepare_chat_inputs(
    provider: str,
    model: str,
    rolling_summary: str,
    user_message: str,
    retrieved_pages: list[dict[str, Any]],
    send_page_images: bool,
) -> tuple[str, str, list[tuple[str, int, str, str]]]:
    rag_text = build_rag_context_block(retrieved_pages)
    system_full = SYSTEM_PROMPT
    if rolling_summary:
        system_full += f"\n\nPREVIOUS CONVERSATION SUMMARY:\n{rolling_summary}"

    use_vision = send_page_images and _model_supports_vision(provider, model) and len(retrieved_pages) > 0
    page_images: list[tuple[str, int, str, str]] = []
    if use_vision:
        for p in retrieved_pages[:4]:
            try:
                did = p.get("doc_id", "mr312")
                label = p.get("doc_label") or DOCUMENTS.get(did, {}).get("short_label", did)
                b64, mime = _load_page_b64(did, p["page_number"])
                page_images.append((label, p["page_number"], b64, mime))
            except Exception:
                pass

    user_grounded_text = (
        f"USER QUESTION:\n{user_message}\n\n"
        f"RETRIEVED MANUAL CONTEXT:\n{rag_text}\n\n"
        "Answer accurately using only the provided manual context and images, citing [DOC_LABEL · p.X] everywhere."
    )
    return system_full, user_grounded_text, page_images


async def call_llm_chat(
    provider: str,
    model: str,
    api_key: str,
    history_messages: list[dict[str, Any]],
    rolling_summary: str,
    user_message: str,
    retrieved_pages: list[dict[str, Any]],
    send_page_images: bool = True,
) -> str:
    if not api_key or not api_key.strip():
        raise ValueError(f"No API key configured for {provider}. Please add your API key in Settings.")

    system_full, user_grounded_text, page_images = _prepare_chat_inputs(
        provider, model, rolling_summary, user_message, retrieved_pages, send_page_images
    )

    if provider == "gemini":
        return await _call_gemini(api_key.strip(), model, system_full, history_messages, user_grounded_text, page_images)
    elif provider == "openai":
        return await _call_openai_compat(
            "https://api.openai.com/v1/chat/completions",
            api_key.strip(),
            model,
            system_full,
            history_messages,
            user_grounded_text,
            page_images,
        )
    elif provider == "groq":
        return await _call_openai_compat(
            "https://api.groq.com/openai/v1/chat/completions",
            api_key.strip(),
            model,
            system_full,
            history_messages,
            user_grounded_text,
            page_images,
        )
    else:
        raise ValueError(f"Unsupported provider: {provider}")


async def stream_llm_chat(
    provider: str,
    model: str,
    api_key: str,
    history_messages: list[dict[str, Any]],
    rolling_summary: str,
    user_message: str,
    retrieved_pages: list[dict[str, Any]],
    send_page_images: bool = True,
) -> AsyncGenerator[str, None]:
    """True native token-by-token streaming for Google Gemini, OpenAI, and Groq."""
    if not api_key or not api_key.strip():
        raise ValueError(f"No API key configured for {provider}. Please add your API key in Settings.")

    system_full, user_grounded_text, page_images = _prepare_chat_inputs(
        provider, model, rolling_summary, user_message, retrieved_pages, send_page_images
    )

    if provider == "gemini":
        async for chunk in _stream_gemini(
            api_key.strip(), model, system_full, history_messages, user_grounded_text, page_images
        ):
            yield chunk
    elif provider == "openai":
        async for chunk in _stream_openai_compat(
            "https://api.openai.com/v1/chat/completions",
            api_key.strip(),
            model,
            system_full,
            history_messages,
            user_grounded_text,
            page_images,
        ):
            yield chunk
    elif provider == "groq":
        async for chunk in _stream_openai_compat(
            "https://api.groq.com/openai/v1/chat/completions",
            api_key.strip(),
            model,
            system_full,
            history_messages,
            user_grounded_text,
            page_images,
        ):
            yield chunk
    else:
        raise ValueError(f"Unsupported provider: {provider}")


async def summarize_overflow_turns(
    provider: str,
    model: str,
    api_key: str,
    existing_summary: str,
    overflow_messages: list[dict[str, Any]],
) -> str:
    if not overflow_messages or not api_key:
        return existing_summary
    transcript = "\n".join(f"{m['role'].upper()}: {m['content'][:1200]}" for m in overflow_messages)
    prompt = (
        "Condense the following earlier repair conversation turns into a compact technical memory "
        "(keep vehicle symptoms, tested components, fault codes, wire colors, and cited [DOC_LABEL · p.X] references).\n\n"
        f"EXISTING SUMMARY:\n{existing_summary or '(none)'}\n\n"
        f"NEW TURNS TO FOLD IN:\n{transcript}"
    )
    try:
        return await _fast_text_completion(provider, model, api_key, "You summarize automotive repair threads concisely.", prompt)
    except Exception:
        return existing_summary


def _build_gemini_payload(
    system_text: str,
    history_messages: list[dict[str, Any]],
    user_grounded_text: str,
    page_images: list[tuple[str, int, str, str]],
) -> dict[str, Any]:
    contents: list[dict[str, Any]] = []
    for m in history_messages:
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})

    user_parts: list[dict[str, Any]] = [{"text": user_grounded_text}]
    for label, pno, b64, mime in page_images:
        user_parts.append({"text": f"[Attached Manual Page Image: {label} · p.{pno}]"})
        user_parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    contents.append({"role": "user", "parts": user_parts})
    return {
        "system_instruction": {"parts": [{"text": system_text}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.2},
    }


def _build_openai_payload(
    model: str,
    system_text: str,
    history_messages: list[dict[str, Any]],
    user_grounded_text: str,
    page_images: list[tuple[str, int, str, str]],
    stream: bool = False,
) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_text}]
    for m in history_messages:
        messages.append({"role": m["role"], "content": m["content"]})

    if page_images:
        user_content: list[dict[str, Any]] = [{"type": "text", "text": user_grounded_text}]
        for label, pno, b64, mime in page_images:
            user_content.append({"type": "text", "text": f"[Attached Manual Page Image: {label} · p.{pno}]"})
            user_content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{b64}", "detail": "high"},
                }
            )
        messages.append({"role": "user", "content": user_content})
    else:
        messages.append({"role": "user", "content": user_grounded_text})

    return {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "stream": stream,
    }


async def _call_gemini(
    api_key: str,
    model: str,
    system_text: str,
    history_messages: list[dict[str, Any]],
    user_grounded_text: str,
    page_images: list[tuple[str, int, str, str]],
) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = _build_gemini_payload(system_text, history_messages, user_grounded_text, page_images)
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(url, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Gemini returned no candidates: {data}")
        parts = candidates[0].get("content", {}).get("parts", [])
        return "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()


async def _stream_gemini(
    api_key: str,
    model: str,
    system_text: str,
    history_messages: list[dict[str, Any]],
    user_grounded_text: str,
    page_images: list[tuple[str, int, str, str]],
) -> AsyncGenerator[str, None]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse&key={api_key}"
    payload = _build_gemini_payload(system_text, history_messages, user_grounded_text, page_images)
    async with httpx.AsyncClient(timeout=180.0) as client:
        async with client.stream("POST", url, json=payload) as resp:
            if resp.status_code >= 400:
                body = await resp.aread()
                raise RuntimeError(f"Gemini stream error ({resp.status_code}): {body.decode('utf-8', 'ignore')[:500]}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    continue
                try:
                    chunk = json.loads(data_str)
                    candidates = chunk.get("candidates") or []
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        for p in parts:
                            txt = p.get("text")
                            if txt:
                                yield txt
                except Exception:
                    continue


async def _call_openai_compat(
    base_url: str,
    api_key: str,
    model: str,
    system_text: str,
    history_messages: list[dict[str, Any]],
    user_grounded_text: str,
    page_images: list[tuple[str, int, str, str]],
) -> str:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = _build_openai_payload(model, system_text, history_messages, user_grounded_text, page_images, stream=False)
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(base_url, headers=headers, json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"Provider API error ({resp.status_code}): {resp.text[:500]}")
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"Provider returned no choices: {data}")
        return (choices[0].get("message", {}).get("content") or "").strip()


async def _stream_openai_compat(
    base_url: str,
    api_key: str,
    model: str,
    system_text: str,
    history_messages: list[dict[str, Any]],
    user_grounded_text: str,
    page_images: list[tuple[str, int, str, str]],
) -> AsyncGenerator[str, None]:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = _build_openai_payload(model, system_text, history_messages, user_grounded_text, page_images, stream=True)
    async with httpx.AsyncClient(timeout=180.0) as client:
        async with client.stream("POST", base_url, headers=headers, json=payload) as resp:
            if resp.status_code >= 400:
                body = await resp.aread()
                raise RuntimeError(f"Provider stream error ({resp.status_code}): {body.decode('utf-8', 'ignore')[:500]}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    continue
                try:
                    chunk = json.loads(data_str)
                    choices = chunk.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                except Exception:
                    continue
