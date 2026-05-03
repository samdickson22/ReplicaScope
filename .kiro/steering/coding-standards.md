# Steering — Coding standards

- Python 3.11.  `from __future__ import annotations` at the top of every module.
- Type hints on public functions; `dataclass(frozen=True, slots=True)` where natural.
- Functions do one thing.  No god-objects.  No surprise IO inside pure helpers.
- Determinism is non-negotiable — seeds + thread pinning are set centrally; do not paper over with `try/except`.
- Side effects (HTTP, filesystem, subprocess) live at module edges, not inside compute kernels.
- Never silently swallow exceptions.  If a fallback is intended, name it explicitly (`prefer_grobid → pdfplumber`).
- No new top-level packages without a matching `__init__.py` and a one-line module docstring.
- Tests pass on a cold cache.  If a test needs a fixture, it must be derivable from `scripts/seed_cache.py`.
