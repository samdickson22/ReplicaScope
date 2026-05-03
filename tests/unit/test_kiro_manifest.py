"""The Kiro tab counts header is non-fake: it reflects what's on disk."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.build_kiro_manifest import build


def test_manifest_counts_match_disk(repo_root: Path) -> None:
    manifest = build()
    counts = manifest["counts"]
    for kind in ("specs", "steering", "hooks", "mcp"):
        on_disk = sum(
            1
            for p in (repo_root / ".kiro" / kind).rglob("*")
            if p.is_file() and p.suffix in {".md", ".json"}
        )
        assert counts[kind] == on_disk, f"{kind}: manifest={counts[kind]} disk={on_disk}"


def test_manifest_titles_are_strings() -> None:
    manifest = build()
    for kind in ("specs", "steering", "hooks", "mcp"):
        for entry in manifest[kind]:
            assert isinstance(entry["title"], str) and entry["title"]
            assert Path(entry["file"]).exists()
