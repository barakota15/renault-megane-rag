import json
import re
from typing import Any

from backend.config import GLOSSARY_PATH

DEFAULT_GLOSSARY: list[dict[str, Any]] = []


def load_glossary() -> list[dict[str, Any]]:
    if GLOSSARY_PATH.exists():
        try:
            data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
            if isinstance(data, dict) and isinstance(data.get("entries"), list):
                return data["entries"]
        except Exception:
            pass
    return DEFAULT_GLOSSARY


def save_default_glossary_if_missing() -> None:
    if not GLOSSARY_PATH.exists():
        GLOSSARY_PATH.write_text(
            json.dumps({"version": 3, "entries": DEFAULT_GLOSSARY}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def normalize_arabic(text: str) -> str:
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    text = text.replace("ة", "ه").replace("ى", "ي")
    return text.lower().strip()


def expand_query(query: str) -> dict[str, Any]:
    """Expand Egyptian Arabic / English / French query using glossary.json (offline fallback & enrichment)."""
    glossary = load_glossary()
    q_norm = normalize_arabic(query)
    q_lower = query.lower()

    en_terms_out: list[str] = []
    fr_terms_out: list[str] = []
    boosted_systems: list[str] = []
    excluded_systems: list[str] = []
    matched_entries: list[dict[str, Any]] = []

    for entry in glossary:
        ar_terms = entry.get("ar", [])
        en_terms = entry.get("en", [])
        fr_terms = entry.get("fr", [])
        hit = False

        for t in ar_terms:
            tn = normalize_arabic(t)
            if tn and tn in q_norm:
                hit = True
                break
        if not hit:
            for t in en_terms + fr_terms:
                if t.lower() in q_lower:
                    hit = True
                    break

        if hit:
            matched_entries.append(entry)
            en_terms_out.extend(en_terms[:6])
            fr_terms_out.extend(fr_terms[:3])
            sys_name = entry.get("system", "")
            if sys_name and sys_name not in boosted_systems:
                boosted_systems.append(sys_name)
            for ex in entry.get("exclude", []):
                if ex and ex not in excluded_systems:
                    excluded_systems.append(ex)

    # Never exclude a system that was explicitly boosted
    boosted_lower = {s.lower() for s in boosted_systems}
    excluded_systems = [s for s in excluded_systems if s.lower() not in boosted_lower]

    def _dedup(items: list[str], limit: int) -> list[str]:
        seen = set()
        out = []
        for t in items:
            tl = t.lower()
            if tl not in seen:
                seen.add(tl)
                out.append(t)
        return out[:limit]

    unique_en = _dedup(en_terms_out, 12)
    unique_fr = _dedup(fr_terms_out, 6)
    unique_terms = unique_en + unique_fr

    expanded_query = query
    if unique_terms:
        expanded_query = f"{query} " + " ".join(unique_terms)

    return {
        "original_query": query,
        "expanded_query": expanded_query,
        "english_terms": unique_en,
        "french_terms": unique_fr,
        "added_terms": unique_terms,
        "boosted_systems": boosted_systems,
        "excluded_systems": excluded_systems,
        "matched_count": len(matched_entries),
    }
