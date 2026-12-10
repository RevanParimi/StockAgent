"""AUD-100c: the SPA catch-all served index.html with HTTP 200 for ANY path,
masking phantom API routes (rl-data.jsx shipped against 5 nonexistent routes
for a month). Unknown API-namespace paths must 404 loudly."""
from fastapi.testclient import TestClient

from services.api.server import app

c = TestClient(app, raise_server_exceptions=False)


def test_unknown_api_paths_404():
    for path in ("/ui/rl/nope", "/ui/nope", "/api/nope", "/scheduler/nope",
                 "/analytics/nope", "/portfolio/nope/nope", "/delivery/nope",
                 "/discovery/nope", "/history/x/y/z/nope", "/ws/nope"):
        r = c.get(path)
        assert r.status_code == 404, f"{path} -> {r.status_code} (should be 404)"
        assert "text/html" not in r.headers.get("content-type", ""), path


def test_root_and_real_files_still_served():
    assert c.get("/").status_code == 200
    assert "text/html" in c.get("/").headers["content-type"]
    assert c.get("/rl-data.jsx").status_code == 200
    assert c.get("/manifest.json").status_code == 200
    # SA-001: the chat Markdown boundary is a real script, not the SPA fallback.
    boundary = c.get("/chat-markdown.js")
    assert boundary.status_code == 200
    assert "javascript" in boundary.headers["content-type"]
    assert "saRenderChatMarkdown" in boundary.text


def test_registered_api_routes_unaffected(monkeypatch, tmp_path):
    # Stub the RL adapter so the request never constructs a PredictionStore
    # against the real data dir (mkdir-on-init pollution, AUD-024 class).
    import services.api.routes.rl_monitor as rlm
    monkeypatch.setattr(rlm, "_managed", lambda: [])
    monkeypatch.setattr(rlm, "_BASE_DIR_OVERRIDE", str(tmp_path))
    assert c.get("/health").status_code == 200
    assert c.get("/ui/rl/tickers").status_code == 200  # real route, not catch-all


def test_the_ui_spec_is_not_served():
    """PR-040 (BACKLOG B-8): the catch-all serves any file in the frontend
    folder, so the internal UI spec moved out of it. Its old path now gets the
    app's own page, not the document."""
    r = c.get("/UI_SPEC.md")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert r.text == c.get("/").text


def test_the_apps_files_are_asked_about_on_every_open():
    """FIX-062: without a Cache-Control phones kept the old screens after a deploy. Each file says
    "ask first", and an unchanged one is answered with a 304 and no body."""
    for path in ("/", "/index.html", "/portfolio.jsx", "/sw.js", "/styles.css"):
        first = c.get(path)
        assert first.headers["cache-control"] == "no-cache", path
        again = c.get(path, headers={"If-None-Match": first.headers["etag"]})
        assert (again.status_code, again.content) == (304, b""), path
        assert again.headers["cache-control"] == "no-cache", path
        assert c.get(path, headers={"If-None-Match": '"another"'}).content == first.content, path
