"""Walk .kiro/ → write .kiro/manifest.json with counts + per-file titles.

The "How this was built" tab reads this file.  Run after any change
under .kiro/.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


KIRO = Path(".kiro")
KINDS = ("specs", "steering", "hooks", "mcp")


def _title_of(path: Path) -> str:
    if path.suffix == ".md":
        for line in path.read_text().splitlines():
            line = line.strip()
            if line.startswith("# "):
                return line[2:].strip()
        return path.stem
    if path.suffix == ".json":
        try:
            data = json.loads(path.read_text())
            return data.get("name") or data.get("description") or path.stem
        except json.JSONDecodeError:
            return path.stem
    return path.stem


def build() -> dict:
    out: dict = {"counts": {}, "specs": [], "steering": [], "hooks": [], "mcp": []}
    for kind in KINDS:
        d = KIRO / kind
        files: list[Path] = []
        if d.exists():
            files = sorted(p for p in d.rglob("*") if p.is_file() and p.suffix in {".md", ".json"})
        entries = [{"file": str(p), "title": _title_of(p)} for p in files]
        out[kind] = entries
        out["counts"][kind] = len(entries)
    return out


def main() -> None:
    manifest = build()
    target = KIRO / "manifest.json"
    target.write_text(json.dumps(manifest, indent=2) + "\n")
    counts = manifest["counts"]
    print(
        f"wrote {target}: "
        f"{counts['specs']} specs · {counts['steering']} steering · "
        f"{counts['hooks']} hooks · {counts['mcp']} MCP"
    )


if __name__ == "__main__":
    main()
