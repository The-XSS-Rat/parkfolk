"""Shared helpers for API tests (tests/ is on sys.path via pytest's rootdir insertion)."""


def code_of(resp) -> str:
    return resp.json()["detail"]["code"]


def ok(resp):
    assert resp.status_code == 200, resp.text
    return resp.json()


def path_line(x, y0, y1):
    return [[x, y] for y in range(min(y0, y1), max(y0, y1) + 1)]
