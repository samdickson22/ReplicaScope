"""PDF ingestion: hash, layout-extract, persist a TEI-shaped JSON.

Real GROBID is preferred when available (DEMO_MODE=0 + Docker up). The pdfplumber
fallback produces a JSON shaped like the subset of TEI we actually consume in
extract_claims.py, so the downstream contract is identical.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import time
from pathlib import Path

import httpx
import pdfplumber


CACHE_DIR = Path("data/cache/grobid_tei")
GROBID_URL = os.environ.get("GROBID_URL", "http://localhost:8070")
DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"
MAX_BYTES = 50 * 1024 * 1024  # 50 MB


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_grobid_up(timeout: float = 1.0) -> bool:
    try:
        r = httpx.get(f"{GROBID_URL}/api/isalive", timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


def grobid_extract(pdf_bytes: bytes, timeout: float = 90.0) -> dict:
    """Submit to GROBID, return TEI XML as a string under {"tei_xml": ...}."""
    files = {"input": ("paper.pdf", pdf_bytes, "application/pdf")}
    r = httpx.post(
        f"{GROBID_URL}/api/processFulltextDocument",
        files=files,
        timeout=timeout,
    )
    r.raise_for_status()
    return {"backend": "grobid", "tei_xml": r.text}


def pdfplumber_extract(pdf_bytes: bytes) -> dict:
    """Layout-light fallback. Returns a TEI-shaped JSON consumed by extract_claims.py.

    We don't return the literal TEI element tree; we return a dict with the
    sections extract_claims actually reads: title, abstract, body, methods.
    """
    sections: dict[str, list[str]] = {"title": [], "abstract": [], "body": [], "methods": []}
    current = "body"
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            for line in text.splitlines():
                low = line.strip().lower()
                if i == 0 and not sections["title"] and len(line.strip()) > 10:
                    sections["title"].append(line.strip())
                if low in {"abstract"}:
                    current = "abstract"
                    continue
                if low.startswith(("methods", "materials and methods")):
                    current = "methods"
                    continue
                if low.startswith(("results", "discussion", "introduction")):
                    current = "body"
                    continue
                sections[current].append(line)
    return {
        "backend": "pdfplumber",
        "title": " ".join(sections["title"])[:300],
        "abstract": "\n".join(sections["abstract"])[:8000],
        "methods": "\n".join(sections["methods"])[:20000],
        "body": "\n".join(sections["body"])[:40000],
    }


def ingest_pdf(pdf_bytes: bytes, *, prefer_grobid: bool = True) -> dict:
    """Hash, extract, persist. Returns the persisted record."""
    if len(pdf_bytes) > MAX_BYTES:
        raise ValueError(f"PDF too large: {len(pdf_bytes)} > {MAX_BYTES}")
    digest = sha256_bytes(pdf_bytes)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{digest}.json"

    if cache_path.exists():
        return {"cache_hit": True, "sha256": digest, "path": str(cache_path), **json.loads(cache_path.read_text())}

    if prefer_grobid and not DEMO_MODE and is_grobid_up():
        record = grobid_extract(pdf_bytes)
    else:
        record = pdfplumber_extract(pdf_bytes)

    record.update({"sha256": digest, "ingested_at": time.time(), "n_bytes": len(pdf_bytes)})
    cache_path.write_text(json.dumps(record, indent=2))
    return {"cache_hit": False, "sha256": digest, "path": str(cache_path), **record}
