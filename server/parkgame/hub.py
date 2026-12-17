"""In-process push hub: delivers JSON messages to connected WebSockets by user id.

Safe to call `publish` from any thread (request threads, the worker thread)."""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any, Iterable

log = logging.getLogger("parkgame.hub")


class Hub:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.conns: dict[int, set[Any]] = defaultdict(set)
        self.sent: list[tuple[int, dict]] = []  # recent messages, for tests and debugging

    def attach(self, user_id: int, ws: Any) -> None:
        self.loop = asyncio.get_running_loop()
        self.conns[user_id].add(ws)

    def detach(self, user_id: int, ws: Any) -> None:
        self.conns[user_id].discard(ws)

    def publish(self, user_ids: Iterable[int], msg: dict) -> None:
        uids = list(dict.fromkeys(user_ids))
        for uid in uids:
            self.sent.append((uid, msg))
        del self.sent[:-200]
        if self.loop is None or self.loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self._send(uids, msg), self.loop)
        except RuntimeError:  # loop shutting down
            pass

    async def _send(self, uids: list[int], msg: dict) -> None:
        for uid in uids:
            for ws in list(self.conns.get(uid, ())):
                try:
                    await ws.send_json(msg)
                except Exception:  # connection gone
                    self.conns[uid].discard(ws)
