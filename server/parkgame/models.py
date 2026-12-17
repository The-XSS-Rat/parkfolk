"""Database tables."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # progression (design §5.1a)
    points: Mapped[int] = mapped_column(Integer, default=0)
    unlocks: Mapped[list] = mapped_column(JSON, default=list)  # unlock keys
    completed: Mapped[list] = mapped_column(JSON, default=list)  # [{scenario, difficulty, mode}]
    clan_id: Mapped[int | None] = mapped_column(ForeignKey("clans.id"), nullable=True)
    clan: Mapped["Clan | None"] = relationship(back_populates="members", foreign_keys=[clan_id])


class Clan(Base):
    __tablename__ = "clans"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    tag: Mapped[str] = mapped_column(String(5), unique=True)
    points: Mapped[int] = mapped_column(Integer, default=0)
    unlocks: Mapped[list] = mapped_column(JSON, default=list)
    completed: Mapped[list] = mapped_column(JSON, default=list)  # [{scenario, difficulty}]
    invite_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    leader_user_id: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    members: Mapped[list[User]] = relationship(
        back_populates="clan", foreign_keys="User.clan_id", order_by="User.id"
    )


class SessionToken(Base):
    __tablename__ = "sessions"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user: Mapped[User] = relationship()


class Game(Base):
    __tablename__ = "games"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    mode: Mapped[str] = mapped_column(String(8), default="vs")  # solo|coop|vs|clan_vs
    scenario: Mapped[str] = mapped_column(String(32), default="meadow")
    difficulty: Mapped[str] = mapped_column(String(8), default="normal")
    status: Mapped[str] = mapped_column(String(10), default="lobby")  # lobby|running|finished
    invite_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    host_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    month: Mapped[int] = mapped_column(Integer, default=0)  # current turn month (1-based once running)
    max_months: Mapped[int] = mapped_column(Integer, default=12)
    turn_hours: Mapped[float] = mapped_column(Float, default=24.0)
    goal_metric: Mapped[str] = mapped_column(String(12), default="park_value")
    goal_target: Mapped[int] = mapped_column(Integer, default=0)
    deadline: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    processing: Mapped[bool] = mapped_column(Boolean, default=False)
    last_result_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    winner_park_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    players: Mapped[list["Player"]] = relationship(
        back_populates="game", order_by="Player.id", cascade="all, delete-orphan"
    )
    parks: Mapped[list["ParkRecord"]] = relationship(
        back_populates="game", order_by="ParkRecord.id", cascade="all, delete-orphan"
    )


class ParkRecord(Base):
    __tablename__ = "parks"
    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    committed: Mapped[dict] = mapped_column(JSON)  # state at start of current turn
    draft: Mapped[dict] = mapped_column(JSON)  # state being edited this turn
    clan_id: Mapped[int | None] = mapped_column(ForeignKey("clans.id"), nullable=True)
    # best value of the goal metric so far (guests: best single month)
    goal_best: Mapped[int] = mapped_column(Integer, default=0)
    outcome: Mapped[str | None] = mapped_column(String(8), nullable=True)  # won|lost at game end
    game: Mapped[Game] = relationship(back_populates="parks")


class Player(Base):
    __tablename__ = "players"
    __table_args__ = (UniqueConstraint("game_id", "user_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    park_id: Mapped[int | None] = mapped_column(ForeignKey("parks.id"), nullable=True)
    is_host: Mapped[bool] = mapped_column(Boolean, default=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    points_awarded: Mapped[int | None] = mapped_column(Integer, nullable=True)
    game: Mapped[Game] = relationship(back_populates="players")
    user: Mapped[User] = relationship()


class MonthResultRecord(Base):
    __tablename__ = "month_results"
    __table_args__ = (UniqueConstraint("park_id", "month"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    park_id: Mapped[int] = mapped_column(ForeignKey("parks.id", ondelete="CASCADE"))
    month: Mapped[int] = mapped_column(Integer)
    result: Mapped[dict] = mapped_column(JSON)
    end_state: Mapped[dict] = mapped_column(JSON)  # park state after the month (money, rating...)


class ReplayRecord(Base):
    __tablename__ = "replays"
    __table_args__ = (UniqueConstraint("park_id", "month", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    park_id: Mapped[int] = mapped_column(ForeignKey("parks.id", ondelete="CASCADE"), index=True)
    month: Mapped[int] = mapped_column(Integer)
    day: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(JSON)


class Job(Base):
    """One month simulation for one park."""

    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    park_id: Mapped[int] = mapped_column(ForeignKey("parks.id", ondelete="CASCADE"))
    month: Mapped[int] = mapped_column(Integer)
    payload: Mapped[dict] = mapped_column(JSON)  # region inputs for this park
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued|running|done|failed
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Outbox(Base):
    """Notification emails waiting for a real email provider (logged in dev)."""

    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    to_email: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    sent: Mapped[bool] = mapped_column(Boolean, default=False)
