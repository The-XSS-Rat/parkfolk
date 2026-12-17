"""The server hands index.html to unknown page URLs so reloads and invite links work."""
from fastapi.testclient import TestClient

from conftest import make_settings
from parkgame.api.app import create_app


def test_spa_fallback_and_static(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Parkfolk</title>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    (tmp_path.parent / "secret.txt").write_text("nope")
    with TestClient(create_app(make_settings(client_dist=tmp_path))) as c:
        for url in ("/", "/game/12", "/join/ABCD1234"):
            r = c.get(url)
            assert r.status_code == 200 and "Parkfolk" in r.text
        assert c.get("/assets/app.js").text == "console.log(1)"
        assert c.get("/favicon.svg").text == "<svg/>"
        assert "nope" not in c.get("/..%2Fsecret.txt").text
        r = c.get("/api/nothing-here")
        assert r.status_code == 404 and r.json()["detail"]["code"] == "not_found"
