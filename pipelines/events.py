"""Stage-event contract for the orchestration trace panel.

Each pipeline stage emits a JSON event of shape:
    {ts, run_id, stage, status, detail?}
status ∈ {"started", "ok", "failed"}
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass, asdict


Emitter = Callable[[dict], None]


@dataclass
class StageEvent:
    ts: float
    run_id: str
    stage: str
    status: str  # "started" | "ok" | "failed"
    detail: dict | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


def make_event(run_id: str, stage: str, status: str, **detail) -> StageEvent:
    return StageEvent(
        ts=time.time(),
        run_id=run_id,
        stage=stage,
        status=status,
        detail=detail or None,
    )


@contextmanager
def stage(emit: Emitter, run_id: str, stage_name: str):
    """Context manager that emits started + ok/failed events around a stage."""
    emit(make_event(run_id, stage_name, "started").to_dict())
    try:
        yield
        emit(make_event(run_id, stage_name, "ok").to_dict())
    except Exception as e:
        emit(make_event(run_id, stage_name, "failed", error=repr(e)).to_dict())
        raise
