"""SA-028 step 1: the page a user is served is compiled ahead.

The served page asks for no Babel, no development React and no other host for its code. These read
the build's own output (node scripts/frontend/build.mjs), the Dockerfile that runs it and the
headers the server sends the files with. The browser behaviour, the returning visitor included, is
in tests/frontend/client_build.test.mjs.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.node_output import failure

REPO = Path(__file__).resolve().parents[2]
PROTO = REPO / "src" / "frontend" / "prototypes"
BUILD = REPO / "scripts" / "frontend" / "build.mjs"


def _node() -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH")
    if not (REPO / "node_modules" / "esbuild").exists():
        pytest.skip("node_modules missing: run `npm ci`")
    return node


def _build(src: Path, out: Path) -> subprocess.CompletedProcess:
    return subprocess.run([_node(), str(BUILD), str(src), str(out)], cwd=REPO, capture_output=True,
                          text=True, encoding="utf-8", timeout=300)


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("client") / "dist"
    proc = _build(PROTO, out)
    assert proc.returncode == 0, failure(proc.stdout + proc.stderr)
    return out


def _page(built: Path) -> str:
    return (built / "index.html").read_text(encoding="utf-8")


def _script_srcs(html: str) -> list[str]:
    return re.findall(r'<script\b[^>]*\bsrc="([^"]+)"', html)


def test_the_served_page_asks_for_no_babel_no_development_react_and_no_other_host(built):
    html = _page(built)
    srcs = _script_srcs(html)
    assert len(srcs) > 15, srcs
    assert [s for s in srcs if not s.startswith("/assets/")] == []
    assert "text/babel" not in html
    assert not re.search(r"babel\.min\.js|react(-dom)?\.development", html)
    for js in (built / "assets").glob("*.js"):
        text = js.read_text(encoding="utf-8")
        assert "react.development.js" not in text and "react-dom.development.js" not in text, js.name
    assert not (list(built.glob("*.jsx")) or list((built / "assets").glob("*.jsx")))
    assert not list(built.rglob("babel*"))


def test_every_built_file_is_named_by_its_own_bytes(built):
    files = list((built / "assets").iterdir())
    assert files
    for f in files:
        m = re.fullmatch(r"[\w.-]+\.([0-9a-f]{10})\.(js|css)", f.name)
        assert m, f.name
        assert hashlib.sha256(f.read_bytes()).hexdigest().startswith(m.group(1)), f.name
    html = _page(built)
    for ref in re.findall(r"/assets/[\w.-]+\.(?:js|css)", html + (built / "sw.js").read_text(encoding="utf-8")):
        assert (built / ref.lstrip("/")).is_file(), ref


def test_the_libraries_are_the_pinned_versions_from_the_lock_file(built):
    lock = json.loads((REPO / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    pins = dict(re.findall(r"(?:unpkg\.com|jsdelivr\.net/npm)/((?:@[\w-]+/)?[\w-]+)@(\d+\.\d+\.\d+)/",
                           (PROTO / "index.html").read_text(encoding="utf-8")))
    assert set(pins) == {"react", "react-dom", "@babel/standalone", "marked", "dompurify"}
    for pkg, version in pins.items():
        assert lock[f"node_modules/{pkg}"]["version"] == version, pkg
    served = {f.name.rsplit(".", 2)[0]: f.read_bytes() for f in (built / "assets").iterdir()}
    for stem, rel in {"react.production.min": "react/umd/react.production.min.js",
                      "react-dom.production.min": "react-dom/umd/react-dom.production.min.js",
                      "marked.min": "marked/marked.min.js", "purify.min": "dompurify/dist/purify.min.js"}.items():
        assert served[stem] == (REPO / "node_modules" / rel).read_bytes(), stem
    for stem in ("marked.min", "purify.min", "react.production.min", "react-dom.production.min"):
        assert re.search(rf'src="/assets/{re.escape(stem)}\.[0-9a-f]{{10}}\.js" integrity="sha384-', _page(built)), stem


def test_the_boundary_keeps_its_order_before_any_app_code(built):
    html = _page(built)
    order = ["/assets/marked.min.", "delete window.marked;", "/assets/purify.min.",
             "/assets/chat-markdown.", "/assets/data.", "/assets/sphere.", "/assets/app."]
    at = [html.find(needle) for needle in order]
    assert all(i >= 0 for i in at) and at == sorted(at), list(zip(order, at))


def test_the_operator_screens_stay_files_of_their_own(built):
    html = _page(built)
    listed = re.findall(r"'([^']+)'", re.search(r"window\.SA_OPERATOR_FILES = \[([^\]]*)\]", html).group(1))
    assert len(listed) == 5 and all(f.startswith("/assets/") for f in listed), listed
    assert not set(listed) & set(_script_srcs(html))
    sw = (built / "sw.js").read_text(encoding="utf-8")
    assert not [f for f in listed if f in sw], "the worker keeps no operator file ahead"


def test_the_same_source_builds_the_same_bytes(built, tmp_path):
    again = tmp_path / "again"
    assert _build(PROTO, again).returncode == 0
    files = lambda root: {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert files(again) == files(built)


@pytest.mark.parametrize("old, new", [
    ("sha384-/TQbtLCAerC3", "sha384-/TQbtLCAerC4"),   # marked's bytes are not the pinned ones
    ("dompurify@3.4.16/", "dompurify@3.4.15/"),        # another version than the one installed
    ('src="settings.jsx"', 'src="missing.jsx"'),
])
def test_the_build_fails_rather_than_serve_something_else(tmp_path, old, new):
    src = tmp_path / "src"
    shutil.copytree(PROTO, src)
    index = src / "index.html"
    text = index.read_text(encoding="utf-8")
    assert old in text
    index.write_text(text.replace(old, new), encoding="utf-8")
    proc = _build(src, tmp_path / "dist")
    assert proc.returncode != 0, proc.stdout
    assert not (tmp_path / "dist" / "index.html").exists()


def _stages() -> list[str]:
    text = (REPO / "Dockerfile").read_text(encoding="utf-8")
    return ["FROM " + s for s in re.split(r"(?m)^FROM ", text)[1:]]


def test_the_image_builds_the_client_and_holds_no_node():
    stages = _stages()
    assert len(stages) == 2
    build, running = stages
    assert re.match(r"FROM node:[\w.-]+@sha256:[0-9a-f]{64} AS client\n", build)
    assert "npm ci --omit=dev --ignore-scripts" in build
    assert "scripts/frontend/build.mjs" in build
    assert running.startswith("FROM python:3.11-slim@sha256:")
    assert "COPY --from=client /client/dist/ ./frontend/prototypes/" in running
    assert "COPY src/frontend" not in running, "the image serves the built files, not the source"
    assert not re.search(r"\b(npm|node|nodejs)\b", "\n".join(
        line for line in running.splitlines() if not line.startswith("#")))
    ignored = [line.strip() for line in (REPO / ".dockerignore").read_text(encoding="utf-8").splitlines()]
    assert not {"package.json", "package-lock.json"} & set(ignored)


def test_built_files_are_kept_for_a_year_and_compressed(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from services.api.server import hashed_assets

    (tmp_path / "app.0123456789.js").write_text("const x = 1;\n" * 200, encoding="utf-8")
    app = FastAPI()
    app.mount("/assets", hashed_assets(tmp_path))
    client = TestClient(app)
    first = client.get("/assets/app.0123456789.js", headers={"Accept-Encoding": "gzip"})
    assert first.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert first.headers["content-encoding"] == "gzip"
    assert "javascript" in first.headers["content-type"]
    missing = client.get("/assets/app.ffffffffff.js")
    assert missing.status_code == 404
    assert "immutable" not in missing.headers.get("cache-control", "")
