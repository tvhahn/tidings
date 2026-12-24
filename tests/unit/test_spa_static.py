"""Caching and compression of the bundled dashboard's static files."""

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.main import SpaStaticFiles

FOREVER = "public, max-age=31536000, immutable"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>app</p>")
    (tmp_path / "assets" / "main-abc.js").write_text("run()")
    (tmp_path / "assets" / "main-abc.js.br").write_bytes(b"packed")
    (tmp_path / "assets" / "plain-abc.js").write_text("plain()")
    app = FastAPI()
    app.mount("/", SpaStaticFiles(directory=str(tmp_path), html=True))
    return TestClient(app)


def _raw(client: TestClient, path: str, encoding: str) -> tuple[bytes, dict[str, str]]:
    with client.stream("GET", path, headers={"Accept-Encoding": encoding}) as response:
        assert response.status_code == 200
        return b"".join(response.iter_raw()), dict(response.headers)


def test_hashed_assets_are_kept_forever_and_pages_are_revalidated(client: TestClient) -> None:
    assert client.get("/assets/plain-abc.js").headers["cache-control"] == FOREVER
    assert client.get("/").headers["cache-control"] == "no-cache"
    deep_link = client.get("/transactions")
    assert deep_link.text == "<p>app</p>"
    assert deep_link.headers["cache-control"] == "no-cache"


def test_brotli_copy_is_served_only_to_browsers_that_take_it(client: TestClient) -> None:
    body, headers = _raw(client, "/assets/main-abc.js", "gzip, br")
    assert body == b"packed"
    assert headers["content-encoding"] == "br"
    assert "javascript" in headers["content-type"]
    assert "Accept-Encoding" in headers["vary"]
    body, headers = _raw(client, "/assets/main-abc.js", "gzip")
    assert body == b"run()"
    assert "content-encoding" not in headers


def test_missing_asset_is_a_404_not_the_app_page(client: TestClient) -> None:
    assert client.get("/assets/main-old.js").status_code == 404
