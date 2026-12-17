from helpers import code_of


def test_register_login_me(client_factory):
    c = client_factory("alice")
    assert c.get("/api/auth/me").json()["username"] == "alice"
    c.post("/api/auth/logout")
    assert c.get("/api/auth/me").status_code == 401
    r = c.post("/api/auth/login", json={"username": "ALICE", "password": "correct-horse"})
    assert r.status_code == 200
    assert c.get("/api/auth/me").json() == {"id": r.json()["id"], "username": "alice"}


def test_duplicate_username_409(client_factory):
    client_factory("alice")
    c = client_factory()
    r = c.post("/api/auth/register", json={"username": "Alice", "email": "a@x.test", "password": "12345678"})
    assert r.status_code == 409 and code_of(r) == "username_taken"


def test_bad_password_401(client_factory):
    c = client_factory("alice")
    r = c.post("/api/auth/login", json={"username": "alice", "password": "nope-nope"})
    assert r.status_code == 401 and code_of(r) == "bad_credentials"


def test_me_requires_auth_401(client_factory):
    r = client_factory().get("/api/auth/me")
    assert r.status_code == 401 and code_of(r) == "not_authenticated"


def test_register_validation(client_factory):
    c = client_factory()
    assert code_of(c.post("/api/auth/register", json={"username": "a", "email": "a@x.test",
                                                       "password": "12345678"})) == "bad_username"
    assert code_of(c.post("/api/auth/register", json={"username": "abc", "email": "a@x.test",
                                                       "password": "short"})) == "bad_password"
    r = c.post("/api/auth/register", json={"username": "abc"})
    assert r.status_code == 422 and code_of(r) == "bad_request"


def test_login_rate_limited(client_factory):
    c = client_factory("alice")
    codes = [c.post("/api/auth/login", json={"username": "alice", "password": "wrong-pass"}).status_code
             for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_password_not_stored_plain(app, client_factory):
    client_factory("alice")
    from parkgame.models import User

    with app.state.sessionmaker() as db:
        u = db.query(User).one()
        assert "correct-horse" not in u.password_hash
