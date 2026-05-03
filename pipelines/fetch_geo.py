"""Resolve a GEO/SRA accession to a local h5ad path.

In DEMO_MODE we read the sha256-pinned cached fixture. In live mode we attempt
GEOparse for series metadata; for the actual matrix data we fall back to the
cached fixture path because real GSE157827 raw counts exceed disk in this env.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


CACHE_ROOT = Path("data/cache")
DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"

ACCESSION_TO_FIXTURE = {
    "GSE157827": CACHE_ROOT / "GSE157827" / "mathys_demo.h5ad",
    "GSE150728": CACHE_ROOT / "GSE150728" / "wilk_demo.h5ad",
}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def expected_sha256(accession: str) -> str | None:
    sha_path = CACHE_ROOT / accession / f"{ACCESSION_TO_FIXTURE[accession].stem}.sha256"
    if sha_path.exists():
        return sha_path.read_text().split()[0].strip()
    return None


def fetch(accession: str) -> dict:
    """Return {accession, h5ad_path, cache_hit, sha256, sha256_match}."""
    accession = accession.upper().strip()
    fixture = ACCESSION_TO_FIXTURE.get(accession)
    if fixture is None:
        raise FileNotFoundError(
            f"Unknown demo accession {accession!r}. "
            f"Add a cached fixture at data/cache/{accession}/ or run live mode."
        )
    if not fixture.exists():
        raise FileNotFoundError(
            f"Cached fixture missing: {fixture}. Run `make freeze-fixture`."
        )

    digest = sha256_of(fixture)
    expected = expected_sha256(accession)
    return {
        "accession": accession,
        "h5ad_path": str(fixture),
        "cache_hit": True,
        "sha256": digest,
        "sha256_match": expected is None or digest == expected,
        "expected_sha256": expected,
    }


def fetch_metadata_live(accession: str) -> dict:
    """Best-effort live GEO metadata fetch. Used by /run for traceability."""
    try:
        import GEOparse  # type: ignore
        gse = GEOparse.get_GEO(geo=accession, destdir=str(CACHE_ROOT / "geo_meta"), silent=True)
        return {"accession": accession, "title": gse.metadata.get("title", [""])[0]}
    except Exception as e:
        return {"accession": accession, "error": repr(e)}
