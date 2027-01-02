from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from echoes_cli.server import build_handler


@pytest.fixture()
def server(tmp_path):
    handler = build_handler("content/city-packs/pilot-city", str(tmp_path / "save.json"))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=10) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def post_json(url: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def test_state_exposes_map_ready_locations(server):
    status, data = get_json(f"{server}/api/state")
    assert status == 200
    assert len(data["echoes"]) == 5
    assert len(data["locations"]) == 5

    echo_ids = {echo["id"] for echo in data["echoes"]}
    for location in data["locations"]:
        assert set(location) >= {"id", "name", "lat", "lng", "radius_m", "district", "echo_ids"}
        assert isinstance(location["lat"], float)
        assert isinstance(location["lng"], float)
        assert location["radius_m"] > 0
        assert location["echo_ids"]
        assert set(location["echo_ids"]) <= echo_ids


def test_locations_endpoint_matches_state(server):
    _, state = get_json(f"{server}/api/state")
    status, data = get_json(f"{server}/api/locations")
    assert status == 200
    assert data["locations"] == state["locations"]


def test_visit_outside_radius_is_rejected(server):
    _, data = get_json(f"{server}/api/state")
    echo = data["echoes"][0]
    location = next(loc for loc in data["locations"] if echo["id"] in loc["echo_ids"])

    far_lat = location["lat"] + 0.01  # roughly 1.1 km away
    status, body = post_json(f"{server}/api/unlock/visit", {"echo_id": echo["id"], "lat": far_lat, "lng": location["lng"]})
    assert status == 400
    assert "Too far" in body["error"]

    _, echo_data = get_json(f"{server}/api/echo/{echo['id']}")
    assert echo_data["unlocked_mode"] is None


def test_visit_requires_coordinates_or_explicit_demo(server):
    _, data = get_json(f"{server}/api/state")
    echo = data["echoes"][0]

    status, body = post_json(f"{server}/api/unlock/visit", {"echo_id": echo["id"]})
    assert status == 400
    assert "lat/lng required" in body["error"]

    status, body = post_json(f"{server}/api/unlock/visit", {"echo_id": echo["id"], "demo": True})
    assert status == 200
    assert body["demo"] is True
    assert body["distance_m"] == 0


def test_visit_then_respond_updates_state(server):
    _, data = get_json(f"{server}/api/state")
    echo = data["echoes"][0]
    location = next(loc for loc in data["locations"] if echo["id"] in loc["echo_ids"])

    status, body = post_json(
        f"{server}/api/unlock/visit",
        {"echo_id": echo["id"], "lat": location["lat"], "lng": location["lng"]},
    )
    assert status == 200
    assert body["mode"] == "visit"
    assert body["distance_m"] == pytest.approx(0, abs=0.5)
    assert body["radius_m"] == location["radius_m"]

    _, echo_data = get_json(f"{server}/api/echo/{echo['id']}")
    assert echo_data["unlocked_mode"] == "visit"

    status, body = post_json(f"{server}/api/respond", {"echo_id": echo["id"], "tone": "comfort"})
    assert status == 200
    assert body["ok"] is True
    assert body["tokens"] == 1

    _, state = get_json(f"{server}/api/state")
    completed = next(item for item in state["echoes"] if item["id"] == echo["id"])
    assert completed["status"] == "completed"
    assert state["state"]["completed"] == 1
    assert state["state"]["tokens"] == 1


def test_static_shell_is_accessible(server):
    with urllib.request.urlopen(f"{server}/", timeout=10) as response:
        html = response.read().decode("utf-8")
    assert 'class="skip-link"' in html
    assert 'aria-live="polite"' in html
    assert 'aria-pressed="true"' in html
    assert 'id="main"' in html

    with urllib.request.urlopen(f"{server}/app.js", timeout=10) as response:
        script = response.read().decode("utf-8")
    assert "navigator.geolocation" in script
    assert "map-canvas" in script


def test_pwa_manifest_and_icons_are_served(server):
    with urllib.request.urlopen(f"{server}/manifest.webmanifest", timeout=10) as response:
        assert "application/manifest+json" in response.headers["Content-Type"]
        manifest = json.loads(response.read().decode("utf-8"))
    assert manifest["name"] == "Echoes of Yesterday"
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    assert {icon["sizes"] for icon in manifest["icons"]} == {"192x192", "512x512"}

    for icon in manifest["icons"]:
        with urllib.request.urlopen(f"{server}{icon['src']}", timeout=10) as response:
            assert response.headers["Content-Type"] == "image/png"
            assert response.read().startswith(b"\x89PNG\r\n\x1a\n")

    with urllib.request.urlopen(f"{server}/sw.js", timeout=10) as response:
        assert "application/javascript" in response.headers["Content-Type"]
        assert response.headers["Cache-Control"] == "no-cache"
        worker = response.read().decode("utf-8")
    assert "url.pathname.startsWith('/api/')" in worker
    assert "manifest.webmanifest" in worker


def test_index_and_script_wire_up_mobile_web(server):
    with urllib.request.urlopen(f"{server}/", timeout=10) as response:
        html = response.read().decode("utf-8")
    assert 'rel="manifest"' in html
    assert 'manifest.webmanifest' in html
    assert 'rel="apple-touch-icon"' in html
    assert 'name="theme-color"' in html
    assert "viewport-fit=cover" in html

    with urllib.request.urlopen(f"{server}/app.js", timeout=10) as response:
        script = response.read().decode("utf-8")
    assert "navigator.serviceWorker.register('/sw.js')" in script
    assert "Real GPS needs HTTPS" in script
