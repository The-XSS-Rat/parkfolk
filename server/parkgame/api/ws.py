"""WebSocket push: month_ready, turn_locked, game_over for the signed-in user."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..auth import user_for_token
from .deps import COOKIE

router = APIRouter()


@router.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
    app = websocket.app
    with app.state.sessionmaker() as db:
        user = user_for_token(db, websocket.cookies.get(COOKIE))
        uid = user.id if user else None
    if uid is None:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    hub = app.state.hub
    hub.attach(uid, websocket)
    try:
        await websocket.send_json({"type": "hello", "user_id": uid})
        while True:
            msg = await websocket.receive_text()  # clients may send "ping"
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        hub.detach(uid, websocket)
