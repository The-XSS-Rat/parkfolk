"""Domain errors with an HTTP status and a stable error code."""
from __future__ import annotations


class GameError(Exception):
    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra

    def detail(self) -> dict:
        return {"code": self.code, "message": self.message, **self.extra}


def not_found(what: str) -> GameError:
    return GameError(404, "not_found", f"{what} not found")


def forbidden(message: str) -> GameError:
    return GameError(403, "forbidden", message)


def conflict(code: str, message: str) -> GameError:
    return GameError(409, code, message)


def invalid(code: str, message: str) -> GameError:
    return GameError(422, code, message)
