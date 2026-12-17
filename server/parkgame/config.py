"""Server settings, read from PARKGAME_* environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    database_url: str = field(
        default_factory=lambda: os.environ.get(
            "PARKGAME_DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'parkgame.db'}"
        )
    )
    # Enables /api/test/* endpoints and small guest counts. Never in production.
    test_mode: bool = field(default_factory=lambda: _flag("PARKGAME_TEST_MODE", False))
    # Run the simulation worker as a thread inside the API process (dev default).
    embedded_worker: bool = field(default_factory=lambda: _flag("PARKGAME_EMBEDDED_WORKER", True))
    # Process jobs synchronously when a turn closes (used by tests).
    inline_jobs: bool = field(default_factory=lambda: _flag("PARKGAME_INLINE_JOBS", False))
    turn_hours: float = field(
        default_factory=lambda: float(os.environ.get("PARKGAME_TURN_HOURS", "24"))
    )
    # Multiplier on visitor counts (test mode uses a small value for speed).
    visitor_scale: float = field(
        default_factory=lambda: float(os.environ.get("PARKGAME_VISITOR_SCALE", "1.0"))
    )
    # Days simulated per month (30; tests use fewer for speed).
    sim_days: int = field(default_factory=lambda: int(os.environ.get("PARKGAME_SIM_DAYS", "30")))
    client_dist: Path = field(
        default_factory=lambda: Path(
            os.environ.get("PARKGAME_CLIENT_DIST", str(ROOT.parent / "client" / "dist"))
        )
    )
    secure_cookies: bool = field(default_factory=lambda: _flag("PARKGAME_SECURE_COOKIES", False))
