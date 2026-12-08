from pathlib import Path
import os
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
SUPPLEMENTS_DIR = DATA_DIR / "supplements"
PAGES_DIR = DATA_DIR / "pages"
PAGES_HIRES_DIR = DATA_DIR / "pages_hires"
PDF_PATH = DATA_DIR / "manual.pdf"
DB_PATH = DATA_DIR / "manual.db"
STRUCTURE_PATH = DATA_DIR / "manual_structure.json"
GLOSSARY_PATH = DATA_DIR / "glossary.json"
ENV_PATH = ROOT_DIR / ".env"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"

# Ensure data directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
SUPPLEMENTS_DIR.mkdir(parents=True, exist_ok=True)
PAGES_DIR.mkdir(parents=True, exist_ok=True)
PAGES_HIRES_DIR.mkdir(parents=True, exist_ok=True)

if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

HOST = os.getenv("MEGANE_HOST", "127.0.0.1")
PORT = int(os.getenv("MEGANE_PORT", "8765"))

# Multi-document registry for Renault Mégane I Phase 2 (2001 · K4M 1.6 16V · DP0 Auto)
DOCUMENTS = {
    "mr312": {
        "doc_id": "mr312",
        "short_label": "MR312",
        "title": "Mégane I Factory Manual (Chassis, ABS, HVAC, Cluster, Body)",
        "title_ar": "دليل الوكالة الأساسي (العفشة، ABS، التكييف، الطبلون)",
        "category": "Chassis & Shared Systems",
        "pdf_path": PDF_PATH,
        "uses_structure_filter": True,
    },
    "dp0_23a": {
        "doc_id": "dp0_23a",
        "short_label": "DP0 23A",
        "title": "Section 23A — DP0 Automatic Gearbox Workshop Manual",
        "title_ar": "دليل فتيس DP0 الأوتوماتيك (قسم 23A)",
        "category": "Gearbox DP0",
        "pdf_path": SUPPLEMENTS_DIR / "24267278-23A-Automatic-Gearbox.pdf",
        "uses_structure_filter": False,
    },
    "dp0_parts": {
        "doc_id": "dp0_parts",
        "short_label": "DP0 Parts",
        "title": "DP0 / AL4 Exploded Parts, Clutches & Solenoids Catalogue",
        "title_ar": "كتالوج أجزاء وبلفوف وكلتشات فتيس DP0",
        "category": "Gearbox DP0",
        "pdf_path": SUPPLEMENTS_DIR / "dp0.pdf",
        "uses_structure_filter": False,
    },
    "k4m_nt3784a": {
        "doc_id": "k4m_nt3784a",
        "short_label": "K4M NT3784A",
        "title": "NT 3784A — K4M / K4J 16V Engine Workshop Manual",
        "title_ar": "دليل محرك K4M 16V الكامل (NT 3784A)",
        "category": "Engine K4M",
        "pdf_path": SUPPLEMENTS_DIR / "817042960-Kxx-k4m-k4j-Engine-Engine-Workshop-Manual-Technical-Note-Nt3784a.pdf",
        "uses_structure_filter": False,
    },
    "k4m_overhaul": {
        "doc_id": "k4m_overhaul",
        "short_label": "K4M Overhaul",
        "title": "K4M 1.6 16V Engine Overhaul & Reassembly",
        "title_ar": "عمرة وتجميع محرك K4M 1.6 16V",
        "category": "Engine K4M",
        "pdf_path": SUPPLEMENTS_DIR / "639132270-K4M-RENAULT-1-6-Overhaul-the-engine.pdf",
        "uses_structure_filter": False,
    },
    "k4m_fs584": {
        "doc_id": "k4m_fs584",
        "short_label": "K4M Specs",
        "title": "FS5840120 — K4M 700 / Sirius 32 Torque & Timing Sheet",
        "title_ar": "مواصفات عزوم وتوقيت محرك K4M 700 / Sirius 32",
        "category": "Engine K4M",
        "pdf_path": SUPPLEMENTS_DIR / "FS5840120.pdf",
        "uses_structure_filter": False,
    },
    "k4m_wiring": {
        "doc_id": "k4m_wiring",
        "short_label": "K4M Wiring",
        "title": "K4M-700 Engine Management & Sirius 32 Wiring Schematics",
        "title_ar": "مخططات كهرباء وإدارة محرك K4M-700 / Sirius 32",
        "category": "Wiring / Electrical",
        "pdf_path": SUPPLEMENTS_DIR / "499255928-Gestion-Motor-Renault-Megane-1-6-16v-k4m-700.pdf",
        "uses_structure_filter": False,
    },
    "nt8145a": {
        "doc_id": "nt8145a",
        "short_label": "NT8145A",
        "title": "NT 8145A — 1999 Mégane Electrical Wiring Diagrams",
        "title_ar": "مخططات كهرباء ميغان 1999 (NT 8145A)",
        "category": "Wiring / Electrical",
        "pdf_path": SUPPLEMENTS_DIR / "923148418-NT8145A-Part-1-Ru-en.pdf",
        "uses_structure_filter": False,
    },
}

# Map short labels (case-insensitive) back to doc_id for citation linking
DOC_LABEL_TO_ID = {}
for _did, _info in DOCUMENTS.items():
    DOC_LABEL_TO_ID[_did.lower()] = _did
    DOC_LABEL_TO_ID[_info["short_label"].lower()] = _did
DOC_LABEL_TO_ID["mr 312"] = "mr312"
DOC_LABEL_TO_ID["nt3784a"] = "k4m_nt3784a"
DOC_LABEL_TO_ID["nt 3784a"] = "k4m_nt3784a"
DOC_LABEL_TO_ID["nt 8145a"] = "nt8145a"
DOC_LABEL_TO_ID["fs5840120"] = "k4m_fs584"

# Supported runtime LLM providers & models (only used when answering user questions)
PROVIDERS = {
    "gemini": {
        "name": "Google Gemini",
        "models": [
            {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro", "vision": True, "context_window": 1000000},
            {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash", "vision": True, "context_window": 1000000},
        ],
    },
    "openai": {
        "name": "OpenAI",
        "models": [
            {"id": "gpt-4.1", "label": "GPT-4.1", "vision": True, "context_window": 1000000},
            {"id": "gpt-4o", "label": "GPT-4o", "vision": True, "context_window": 128000},
            {"id": "gpt-4o-mini", "label": "GPT-4o mini", "vision": True, "context_window": 128000},
        ],
    },
    "groq": {
        "name": "Groq",
        "models": [
            {"id": "meta-llama/llama-4-scout-17b-16e-instruct", "label": "Llama 4 Scout 17B (Vision)", "vision": True, "context_window": 131072},
            {"id": "meta-llama/llama-4-maverick-17b-128e-instruct", "label": "Llama 4 Maverick 17B (Vision)", "vision": True, "context_window": 131072},
            {"id": "llama-3.3-70b-versatile", "label": "Llama 3.3 70B (Text)", "vision": False, "context_window": 131072},
        ],
    },
}

DEFAULT_SETTINGS = {
    "provider": "gemini",
    "model": "gemini-2.5-flash",
    "gemini_api_key": "",
    "openai_api_key": "",
    "groq_api_key": "",
    "context_token_limit": "32000",
    "top_k_pages": "5",
    "send_page_images": "true",
    "language": "ar",
}
