"""The built frontend: "/" picks a language, /ar pages arrive right-to-left, unknown API paths stay JSON."""
import pytest
from fastapi.testclient import TestClient

from app.main import pick_language

INDEX = ('<!doctype html><html lang="en" dir="ltr"><head><title>t</title></head>'
         '<body><div id="root"></div></body></html>')


@pytest.fixture
def site(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.main import create_app
    (tmp_path / "index.html").write_text(INDEX, encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    monkeypatch.setattr(settings, "frontend_dist", tmp_path)
    with TestClient(create_app(), follow_redirects=False) as client:
        yield client


@pytest.mark.parametrize(("cookie", "header", "expected"), [
    ("ar", "en-US,en;q=0.9", "ar"),               # the saved choice wins
    (None, "ar-EG,ar;q=0.9,en;q=0.8", "ar"),      # an Arabic browser
    (None, "fr-FR,en;q=0.5,ar;q=0.9", "ar"),      # quality order, not list order
    (None, "fr-FR,de", "en"),                     # neither language: English
    (None, None, "en"),
    ("xx", "en", "en"),                           # an unknown saved value is ignored
    (None, "ar;q=abc,en", "en"),                  # a broken quality counts as 0
])
def test_pick_language(cookie, header, expected):
    assert pick_language(cookie, header) == expected


def test_root_redirects_by_language(site):
    r = site.get("/", headers={"Accept-Language": "ar-EG,ar;q=0.9"})
    assert r.status_code == 302 and r.headers["location"] == "/ar"
    assert "Accept-Language" in r.headers["vary"]
    site.cookies.set("lang", "en")
    assert site.get("/", headers={"Accept-Language": "ar"}).headers["location"] == "/en"


def test_arabic_pages_are_right_to_left_from_the_server(site):
    assert '<html lang="ar" dir="rtl">' in site.get("/ar/patient/today").text
    assert '<html lang="ar" dir="rtl">' in site.get("/ar").text
    english = site.get("/en/sign-in")
    assert '<html lang="en" dir="ltr">' in english.text
    assert english.headers["cache-control"] == "no-cache"
    assert '<html lang="en" dir="ltr">' in site.get("/arabic-is-not-a-prefix").text


def test_files_and_api_paths(site):
    assert site.get("/assets/app.js").text == "console.log(1)"
    assert site.get("/favicon.svg").text == "<svg/>"
    r = site.get("/api/v1/nothing-here")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_the_ai_runtime_is_sent_compressed_and_kept(site, tmp_path):
    import gzip
    folder = tmp_path / "ort" / "1.22.0"
    folder.mkdir(parents=True)
    body = b"\0asm" + b"x" * 5000
    (folder / "ort.wasm").write_bytes(body)
    (folder / "ort.wasm.gz").write_bytes(gzip.compress(body))
    packed = site.get("/ort/1.22.0/ort.wasm", headers={"Accept-Encoding": "gzip, br"})
    assert packed.status_code == 200 and packed.headers["content-encoding"] == "gzip"
    assert packed.headers["content-type"] == "application/wasm" and packed.content == body   # the client unpacks it
    assert "immutable" in packed.headers["cache-control"] and packed.headers["vary"] == "Accept-Encoding"
    (folder / "ort.mjs").write_text("export {}", encoding="utf-8")
    assert site.get("/ort/1.22.0/ort.mjs").headers["content-type"].startswith("text/javascript")  # a module script
    plain = site.get("/ort/1.22.0/ort.wasm", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in plain.headers and plain.content == body
