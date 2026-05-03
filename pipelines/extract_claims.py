"""Claude-driven claim + accession extraction with prompt caching.

Primary model: claude-opus-4-7
Cheap-pass model: claude-haiku-4-5 (regex validation only)

The system prompt is a single ephemeral cache breakpoint (schema + 3 few-shot
examples). TTL is 5 minutes; on a miss we eat one extra round-trip.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from anthropic import Anthropic
from tenacity import retry, stop_after_attempt, wait_exponential


CACHE_DIR = Path("data/cache/claims")
DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"
PRIMARY_MODEL = "claude-opus-4-7"
CHEAP_MODEL = "claude-haiku-4-5"

GEO_RE = re.compile(r"\b(GSE\d{4,7}|GSM\d{4,8}|SRP\d{6,9}|PRJNA\d{4,9})\b", re.IGNORECASE)


SYSTEM_PROMPT = """You are ReplicaScope's claim-extraction engine for biomedical scRNA-seq papers.

Output schema (STRICT JSON, no prose):
{
  "accessions": ["GSE..." | "GSM..." | "SRP..."],
  "claims": [
    {
      "id": "C1",
      "text": "<verbatim 1-sentence claim from the paper>",
      "scope": "marker" | "cluster_count" | "DE" | "effect_size",
      "target_cell_type": "<controlled vocab; e.g. 'Excitatory neurons'>",
      "expected_direction": "up" | "down" | "neither" | "n/a",
      "paper_value": <number | string | list of marker genes>
    }
  ]
}

Few-shot examples:

EXAMPLE A — Mathys 2019, Nature, GSE157827
Input fragment: "Single-nucleus RNA-seq of 24 individuals (GSE157827)... we identified massive differential expression in excitatory neurons in AD..."
Output:
{
  "accessions": ["GSE157827"],
  "claims": [
    {"id":"C1","text":"Massive differential expression in excitatory neurons in AD","scope":"DE","target_cell_type":"Excitatory neurons","expected_direction":"neither","paper_value":1031}
  ]
}

EXAMPLE B — Wilk 2020, GSE150728
Input fragment: "PBMCs from severe COVID-19 (GSE150728); we report an interferon-stimulated gene (ISG) signature in CD14 monocytes..."
Output:
{
  "accessions": ["GSE150728"],
  "claims": [
    {"id":"C1","text":"ISG signature elevated in CD14 monocytes in severe COVID-19","scope":"marker","target_cell_type":"CD14 monocytes","expected_direction":"up","paper_value":["IFI6","ISG15","IFI27","MX1"]}
  ]
}

EXAMPLE C — Generic
Input fragment: "We resolved the dataset (GSE000000) into 14 clusters and report MS4A1 as a B-cell marker."
Output:
{
  "accessions": ["GSE000000"],
  "claims": [
    {"id":"C1","text":"Dataset resolved into 14 clusters","scope":"cluster_count","target_cell_type":"all","expected_direction":"n/a","paper_value":14},
    {"id":"C2","text":"MS4A1 as a B-cell marker","scope":"marker","target_cell_type":"B cells","expected_direction":"up","paper_value":["MS4A1"]}
  ]
}

Now extract from the user's paper. Output JSON only."""


def regex_accessions(text: str) -> list[str]:
    """Cheap regex first pass."""
    return sorted({m.upper() for m in GEO_RE.findall(text or "")})


def cache_key(sha256: str) -> Path:
    return CACHE_DIR / f"{sha256}.json"


def load_cached(sha256: str) -> dict | None:
    p = cache_key(sha256)
    if p.exists():
        return json.loads(p.read_text())
    return None


def save_cached(sha256: str, payload: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_key(sha256).write_text(json.dumps(payload, indent=2))


def _build_user_prompt(tei: dict) -> str:
    title = tei.get("title", "")
    abstract = tei.get("abstract", "")
    methods = tei.get("methods", "")[:6000]
    return f"TITLE: {title}\n\nABSTRACT:\n{abstract}\n\nMETHODS (truncated):\n{methods}"


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=4))
def call_claude(client: Anthropic, model: str, user: str) -> str:
    """One Claude call with the system-prompt cache breakpoint."""
    msg = client.messages.create(
        model=model,
        max_tokens=2000,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user}],
    )
    # Concatenate text blocks. Claude returns a list of blocks; only text matters here.
    return "".join(getattr(b, "text", "") for b in msg.content)


def _extract_json_object(s: str) -> dict:
    """Pull the first {...} JSON object out of a model reply."""
    s = s.strip()
    if s.startswith("```"):
        s = s.split("```", 2)[1]
        if s.startswith("json"):
            s = s[4:]
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"no JSON object in reply: {s[:200]!r}")
    return json.loads(s[start : end + 1])


def extract_claims(
    tei: dict,
    sha256: str,
    *,
    use_live: bool | None = None,
    client: Anthropic | None = None,
) -> dict:
    """Return {accessions, claims, model, cache_hit, banner_amendment?}."""
    if use_live is None:
        use_live = not DEMO_MODE

    cached = load_cached(sha256)
    if not use_live and cached:
        return {**cached, "cache_hit": True}

    # Live path
    client = client or Anthropic()
    user = _build_user_prompt(tei)
    banner_amendment = None

    try:
        text = call_claude(client, PRIMARY_MODEL, user)
        payload = _extract_json_object(text)
    except Exception as e:
        # Fall back to cache + banner amendment per R4 mitigation.
        if cached:
            payload = cached
            banner_amendment = "Live extraction unavailable — using cached claims."
        else:
            raise RuntimeError(f"Claude extract failed and no cache: {e}") from e

    # Cheap-pass regex sanity check on accessions.
    body = (tei.get("abstract", "") + "\n" + tei.get("methods", ""))
    regex_hits = regex_accessions(body)
    if regex_hits:
        payload.setdefault("accessions", [])
        for h in regex_hits:
            if h not in payload["accessions"]:
                payload["accessions"].append(h)

    payload["model"] = PRIMARY_MODEL
    payload["extracted_at"] = time.time()
    save_cached(sha256, payload)
    return {**payload, "cache_hit": False, "banner_amendment": banner_amendment}
