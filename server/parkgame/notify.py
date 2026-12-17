"""Notifications. M1 writes emails to the outbox table and the log;
a real email provider can later drain the outbox."""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from .models import Outbox, User

log = logging.getLogger("parkgame.notify")


def send(db: Session, user: User, subject: str, body: str) -> Outbox:
    row = Outbox(user_id=user.id, to_email=user.email, subject=subject, body=body)
    db.add(row)
    log.info("email to %s: %s", user.username, subject)
    return row
