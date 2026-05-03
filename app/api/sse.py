"""Tiny in-process pub/sub for SSE. One event bus per run_id.

Frontend subscribes via GET /status?run_id=...; producers push via emit().
"""

from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._closed: set[str] = set()
        self._buffer: dict[str, list[dict]] = defaultdict(list)

    def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=512)
        self._queues[run_id].append(q)
        return q

    def emit(self, run_id: str, event: dict) -> None:
        if run_id in self._closed:
            return
        self._buffer[run_id].append(event)
        for q in list(self._queues.get(run_id, ())):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass  # drop event for slow consumer; SSE is lossy by design

    def buffer(self, run_id: str) -> list[dict]:
        return list(self._buffer.get(run_id, []))

    def close(self, run_id: str) -> None:
        self._closed.add(run_id)
        closed_event = {"stage": "stream", "status": "closed"}
        self._buffer[run_id].append(closed_event)
        for q in list(self._queues.get(run_id, ())):
            try:
                q.put_nowait(closed_event)
            except asyncio.QueueFull:
                pass


bus = EventBus()


def make_emitter(run_id: str):
    """Return a sync emit fn usable from threadpool-run pipelines."""
    def _emit(event: dict) -> None:
        bus.emit(run_id, event)
    return _emit


async def stream(run_id: str) -> AsyncIterator[dict[str, Any]]:
    """SSE event source. Yields dicts the sse_starlette EventSourceResponse expects."""
    q = bus.subscribe(run_id)
    yield {"event": "heartbeat", "data": json.dumps({"run_id": run_id, "ts": "ready"})}
    while True:
        try:
            ev = await asyncio.wait_for(q.get(), timeout=15.0)
        except asyncio.TimeoutError:
            yield {"event": "heartbeat", "data": "{}"}
            continue
        yield {"event": "stage", "data": json.dumps(ev)}
        if ev.get("stage") == "stream" and ev.get("status") == "closed":
            return
