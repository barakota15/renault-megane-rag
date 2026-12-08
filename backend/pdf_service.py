from pathlib import Path
from typing import Optional
import pymupdf as fitz  # PyMuPDF

from backend.config import DOCUMENTS, PAGES_DIR, PAGES_HIRES_DIR

_pdf_page_count_cache: dict[str, int] = {}


def get_doc_pdf_path(doc_id: str = "mr312") -> Path:
    meta = DOCUMENTS.get(doc_id)
    if not meta:
        raise ValueError(f"Unknown document id: {doc_id}")
    return Path(meta["pdf_path"])


def get_pdf_page_count(doc_id: str = "mr312") -> int:
    if doc_id in _pdf_page_count_cache:
        return _pdf_page_count_cache[doc_id]
    pdf_path = get_doc_pdf_path(doc_id)
    if not pdf_path.exists():
        return 0
    with fitz.open(str(pdf_path)) as doc:
        _pdf_page_count_cache[doc_id] = doc.page_count
        return doc.page_count


def get_page_image_path(page_number: int, hires: bool = False, doc_id: str = "mr312") -> Path:
    base = PAGES_HIRES_DIR if hires else PAGES_DIR
    if doc_id == "mr312":
        # Preserve existing 553 rendered pages directly under data/pages/
        return base / f"page_{page_number:04d}.webp"
    folder = base / doc_id
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"page_{page_number:04d}.webp"


def render_page(page_number: int, hires: bool = False, force: bool = False, doc_id: str = "mr312") -> Path:
    """Render a single PDF page to WebP (150 DPI standard or 300 DPI hi-res zoom)."""
    out_path = get_page_image_path(page_number, hires=hires, doc_id=doc_id)
    if out_path.exists() and not force:
        return out_path

    pdf_path = get_doc_pdf_path(doc_id)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found at {pdf_path}")

    dpi = 300 if hires else 150
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)

    with fitz.open(str(pdf_path)) as doc:
        if page_number < 1 or page_number > doc.page_count:
            raise ValueError(f"Page {page_number} out of range for {doc_id} (1..{doc.page_count})")
        page = doc[page_number - 1]
        pix = page.get_pixmap(matrix=mat, alpha=False)
        from PIL import Image

        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        img.save(str(out_path), format="WEBP", quality=88 if hires else 82, method=4)

    return out_path


def render_page_range(
    start_page: int,
    end_page: int,
    dpi: int = 150,
    force: bool = False,
    doc_id: str = "mr312",
) -> dict:
    """Render a range of PDF pages cleanly to ./data/pages/<doc_id>/ as WebP."""
    pdf_path = get_doc_pdf_path(doc_id)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found at {pdf_path}")

    from PIL import Image

    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    rendered = 0
    skipped = 0

    with fitz.open(str(pdf_path)) as doc:
        end_clamped = min(end_page, doc.page_count)
        start_clamped = max(1, start_page)
        for pno in range(start_clamped, end_clamped + 1):
            out_path = get_page_image_path(pno, hires=(dpi >= 250), doc_id=doc_id)
            if out_path.exists() and not force:
                skipped += 1
                continue
            page = doc[pno - 1]
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img.save(str(out_path), format="WEBP", quality=82, method=4)
            rendered += 1

    return {
        "doc_id": doc_id,
        "start_page": start_clamped,
        "end_page": end_clamped,
        "rendered": rendered,
        "skipped": skipped,
        "total_pages": get_pdf_page_count(doc_id),
    }


def count_rendered_pages(doc_id: Optional[str] = None) -> int:
    if doc_id is None:
        total = sum(1 for _ in PAGES_DIR.glob("page_*.webp"))
        for sub in PAGES_DIR.iterdir():
            if sub.is_dir():
                total += sum(1 for _ in sub.glob("page_*.webp"))
        return total
    if doc_id == "mr312":
        return sum(1 for _ in PAGES_DIR.glob("page_*.webp"))
    folder = PAGES_DIR / doc_id
    if not folder.exists():
        return 0
    return sum(1 for _ in folder.glob("page_*.webp"))
