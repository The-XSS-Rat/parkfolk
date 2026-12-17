"""Run the game server: API + embedded simulation worker + built client (if present).

    python run.py                 # http://127.0.0.1:8000
    PARKGAME_TEST_MODE=1 python run.py   # enables /api/test/* for e2e tests
"""
import logging
import os

import uvicorn

from parkgame.api.app import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
app = create_app()

if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("PARKGAME_HOST", "127.0.0.1"),
                port=int(os.environ.get("PARKGAME_PORT", "8000")))
