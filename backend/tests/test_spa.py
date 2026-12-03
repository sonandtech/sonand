from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import create_app


async def test_spa_fallback(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>spa</html>")
    (tmp_path / "assets" / "app.js").write_text("js")
    (tmp_path.parent / "secret.txt").write_text("nao")
    monkeypatch.setattr(get_settings(), "static_dir", str(tmp_path))
    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://acme.sonand.test"
    ) as c:
        assert (await c.get("/chamados/12")).text == "<html>spa</html>"
        r = await c.get("/assets/app.js")
        assert r.text == "js" and "immutable" in r.headers["cache-control"]
        assert (await c.get("/../secret.txt")).text == "<html>spa</html>"
        assert (await c.get("/api/nao-existe")).status_code == 404
        assert (await c.get("/api/health")).json() == {"status": "ok"}
