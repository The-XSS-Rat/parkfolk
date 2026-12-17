import pytest
from fastapi.testclient import TestClient

from parkgame.api.app import create_app
from parkgame.config import Settings


def make_settings(**kw) -> Settings:
    base = dict(database_url="sqlite:///:memory:", test_mode=True, embedded_worker=False,
                inline_jobs=True, turn_hours=24, visitor_scale=0.05, sim_days=2)
    base.update(kw)
    return Settings(**base)


@pytest.fixture
def app():
    return create_app(make_settings())


@pytest.fixture
def client_factory(app):
    """Each call gives a separate browser (own cookie jar) against the same server."""
    clients = []

    def make(username: str | None = None, password: str = "correct-horse") -> TestClient:
        c = TestClient(app)
        clients.append(c)
        if username:
            r = c.post("/api/auth/register",
                       json={"username": username, "email": f"{username}@example.test", "password": password})
            assert r.status_code == 200, r.text
        return c

    yield make
    for c in clients:
        c.close()


@pytest.fixture
def alice(client_factory):
    return client_factory("alice")


@pytest.fixture
def bob(client_factory):
    return client_factory("bob")
