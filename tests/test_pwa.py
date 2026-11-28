"""The installable web app: manifest, icons, service worker."""

import json
import os
import re

os.environ["DEMO_MODE"] = "1"  # must be set before the app is imported

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def test_manifest_is_installable():
    r = client.get("/manifest.webmanifest")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/manifest+json")
    m = json.loads(r.text)
    # What Chrome needs to offer "Install app"
    assert m["name"] and m["short_name"] and m["start_url"].startswith("/")
    assert m["display"] in ("standalone", "fullscreen", "minimal-ui")
    sizes = {i["sizes"] for i in m["icons"] if "any" in i.get("purpose", "any")}
    assert {"192x192", "512x512"} <= sizes
    assert any(i.get("purpose") == "maskable" for i in m["icons"])
    for img in m["icons"] + m.get("screenshots", []):
        res = client.get(img["src"])
        assert res.status_code == 200 and res.headers["content-type"].startswith("image/"), img["src"]


def test_service_worker_served_from_root():
    r = client.get("/sw.js")
    assert r.status_code == 200
    assert "javascript" in r.headers["content-type"]
    assert r.headers["cache-control"] == "no-cache"


def test_service_worker_precaches_what_the_page_uses():
    """The cached files must exist, and the versioned CSS/JS must match index.html."""
    sw = client.get("/sw.js").text
    shell = re.findall(r'"(/[^"]*)"', sw.split("const SHELL = [", 1)[1].split("];", 1)[0])
    assert "/" in shell
    for path in shell:
        assert client.get(path).status_code == 200, path
    html = client.get("/").text
    for asset in re.findall(r'(/static/(?:style\.css|app\.js)\?v=\d+)', html):
        assert asset in shell, f"{asset} is used by the page but not cached by sw.js"


def test_page_links_manifest_and_install_button():
    html = client.get("/").text
    assert 'rel="manifest" href="/manifest.webmanifest"' in html
    assert 'rel="apple-touch-icon"' in html
    assert 'id="install-app"' in html
