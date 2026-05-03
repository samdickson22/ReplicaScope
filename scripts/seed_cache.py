"""Seed all caches needed for the offline demo path.

Outputs:
  data/papers/demo_paper.pdf            — tiny synthetic PDF for upload
  data/cache/grobid_tei/{sha256}.json   — TEI-shaped JSON for that PDF
  data/cache/claims/{sha256}.json       — canonical Mathys-style claims

The PDF is hand-crafted bytes (no reportlab dep).  Its sha256 is stable
across runs because the byte stream is fully deterministic.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


# Minimal but valid PDF 1.4 with a single page of plain text.  Built byte
# by byte so no third-party PDF writer is required.
def _build_demo_pdf() -> bytes:
    text_lines = [
        "ReplicaScope demo paper - Mathys 2019 stand-in",
        "Single-nucleus transcriptomic analysis of Alzheimer's disease",
        "",
        "Accession: GSE157827",
        "",
        "Abstract",
        "We profiled 80,660 single-nucleus transcriptomes from the prefrontal",
        "cortex of 24 individuals, 12 with high Alzheimer's disease pathology",
        "and 12 with no/low pathology. Unsupervised clustering resolved the",
        "data into 12 major cell-type populations including excitatory neurons,",
        "inhibitory neurons, astrocytes, microglia, oligodendrocytes, OPCs",
        "and endothelial cells. We identified 1031 differentially expressed",
        "genes in excitatory neurons between AD and control donors at FDR<0.05.",
        "Excitatory-neuron clusters were marked by SLC17A7, CAMK2A, and RBFOX3",
        "expression. Inhibitory neurons expressed GAD1 and GAD2.",
        "",
        "Methods",
        "Nuclei were captured with 10x Genomics Chromium and aligned with",
        "Cell Ranger. Downstream analysis used Scanpy 1.10 with harmonypy",
        "batch correction across 24 donors, leiden clustering at resolution",
        "0.5, and Wilcoxon rank-sum DE testing. We applied no donor-level",
        "pseudobulk aggregation; per-cell tests were used directly.",
        "",
        "Key findings",
        "(1) 1031 DEGs in excitatory neurons (AD vs control).",
        "(2) 12 cell-type clusters resolved by leiden.",
        "(3) Excitatory markers: SLC17A7, CAMK2A, RBFOX3.",
        "(4) Effect sizes in the 0.3-0.8 log2FC range.",
    ]
    content_ops = ["BT", "/F1 12 Tf", "72 720 Td", "14 TL"]
    for line in text_lines:
        safe = line.replace("(", r"\(").replace(")", r"\)")
        content_ops.append(f"({safe}) Tj T*")
    content_ops.append("ET")
    content_stream = "\n".join(content_ops).encode("ascii")

    objs: list[bytes] = []
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objs.append(
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
    )
    objs.append(
        f"<< /Length {len(content_stream)} >>\nstream\n".encode("ascii")
        + content_stream
        + b"\nendstream"
    )
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode("ascii") + body + b"\nendobj\n"

    xref_pos = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n".encode("ascii")
    out += (
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\n".encode("ascii")
        + f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _seed_tei(pdf_bytes: bytes) -> tuple[str, dict]:
    """Run the real ingest pipeline so the TEI JSON cache is produced
    by the same code path that handles user uploads."""
    from pipelines import ingest_pdf as ip

    record = ip.ingest_pdf(pdf_bytes, prefer_grobid=False)
    sha = record["sha256"]
    return sha, record


CANONICAL_CLAIMS = {
    "accessions": ["GSE157827"],
    "claims": [
        {
            "id": "C1",
            "text": "Disease cells show massive differential expression in excitatory neurons in AD",
            "scope": "DE",
            "target_cell_type": "Excitatory neurons",
            "expected_direction": "neither",
            "paper_value": 1031,
        },
        {
            "id": "C2",
            "text": "Single-nucleus dataset resolves into ~12 cell-type clusters",
            "scope": "cluster_count",
            "target_cell_type": "all",
            "expected_direction": "n/a",
            "paper_value": 12,
        },
        {
            "id": "C3",
            "text": "Excitatory-neuron markers include SLC17A7 and CAMK2A",
            "scope": "marker",
            "target_cell_type": "Excitatory neurons",
            "expected_direction": "up",
            "paper_value": ["SLC17A7", "CAMK2A", "RBFOX3"],
        },
    ],
    "model": "seed/canonical",
    "extracted_at": 0.0,
}


def main() -> None:
    pdf_bytes = _build_demo_pdf()
    pdf_sha = hashlib.sha256(pdf_bytes).hexdigest()
    papers_dir = _ROOT / "data" / "papers"
    papers_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = papers_dir / "demo_paper.pdf"
    pdf_path.write_bytes(pdf_bytes)

    sha, _record = _seed_tei(pdf_bytes)
    assert sha == pdf_sha, f"sha mismatch: ingest={sha} bytes={pdf_sha}"

    from pipelines.extract_claims import save_cached
    save_cached(sha, CANONICAL_CLAIMS)

    print(f"demo PDF       → {pdf_path}  ({len(pdf_bytes)} bytes)")
    print(f"sha256         = {sha}")
    print("TEI cached     → data/cache/grobid_tei/{sha}.json")
    print("claims cached  → data/cache/claims/{sha}.json")
    print("Now run: uvicorn app.api.main:app --port 8000")


if __name__ == "__main__":
    main()
