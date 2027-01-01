from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from echoes_cli.app import main as cli_main
from echoes_cli.server import build_handler
from echoes_core.content import ContentError, load_city_pack, validate_pack
from echoes_core.models import UnlockMode
from echoes_core.packs import discover_packs, resolve_pack_ref
from echoes_core.progress import ProgressError
from echoes_core.save import load_state, save_state
from echoes_core.session import GameSession

REPO_ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2027, 1, 1, 9, 0, tzinfo=timezone.utc)


def _pilot_session() -> GameSession:
    pack = load_city_pack(REPO_ROOT / "content" / "city-packs" / "pilot-city")
    return GameSession(pack)


# ---------------------------------------------------------------------------
# Core story mode / story unlock rules
# ---------------------------------------------------------------------------


def test_story_unlock_gives_full_memory_and_token_without_gps():
    session = _pilot_session()
    echo = session.next_echo()

    session.unlock_story(echo.id)
    assert session.state.unlocked_echoes[echo.id] == UnlockMode.STORY
    session.respond(echo.id, "comfort", NOW)

    assert session.state.completed_echoes == [echo.id]
    assert session.state.tokens == [echo.id]


def test_story_mode_removes_daily_and_day_index_locks():
    session = _pilot_session()
    session.set_story_mode(True)

    views = session.list_echo_views(NOW)
    assert all(v.status == "available" for v in views)

    # Play three consecutive days back-to-back in ten minutes from home.
    for i, echo_id in enumerate(["echo_001", "echo_002", "echo_003"]):
        session.unlock_story(echo_id)
        session.respond(echo_id, "comfort", NOW + timedelta(minutes=i * 5))

    assert session.state.completed_echoes == ["echo_001", "echo_002", "echo_003"]
    assert session.state.tokens == ["echo_001", "echo_002", "echo_003"]


def test_story_unlock_itself_skips_daily_wait_even_outside_story_mode():
    session = _pilot_session()
    # Complete day 1 via visit first (sets last_completed_at = NOW).
    first = session.next_echo()
    loc = session.get_location_for_echo(first)
    session.unlock_visit(first.id, player_lat=loc.lat, player_lng=loc.lng)
    session.respond(first.id, "comfort", NOW)

    # Story mode is still off; day 2 is time-locked for non-story completion...
    assert session.list_echo_views(NOW)[1].status == "locked_time"
    # ...but Story unlock + respond works immediately with no travel or wait.
    second = session.echoes_by_id["echo_002"]
    session.unlock_story(second.id)
    session.respond(second.id, "silence", NOW + timedelta(minutes=2))
    assert session.state.tokens == [first.id, second.id]

    # Non-story unlock is still gated by the scheduler when story mode is off.
    third = session.echoes_by_id["echo_003"]
    session.unlock_deduction(third.id)
    with pytest.raises(ProgressError, match="not available yet"):
        session.respond(third.id, "comfort", NOW + timedelta(minutes=5))


def test_story_mode_does_not_bypass_entitlement_rule():
    from echoes_core.models import Echo

    # Synthetic day-16 echo: beyond the 15-echo free campaign limit.
    echo = Echo(
        id="echo_day_16", day_index=16, act=2, district="Harbor",
        location_id="loc_clock_tower", title="Beyond Act I", preview="Locked",
        full_memory="Locked", standard_memory="Locked", choices=[],
    )
    session = _pilot_session()
    session.set_story_mode(True)
    session.echoes_by_id[echo.id] = echo
    with pytest.raises(ProgressError):
        session.unlock_story(echo.id)


def test_save_round_trip_persists_story_mode_and_story_unlocks(tmp_path):
    session = _pilot_session()
    session.set_story_mode(True)
    session.unlock_story("echo_002")
    save_path = tmp_path / "save.json"
    save_state(session.state, save_path)

    loaded = load_state(save_path)
    assert loaded.story_mode is True
    assert loaded.unlocked_echoes["echo_002"] == UnlockMode.STORY


# ---------------------------------------------------------------------------
# Pack discovery and reference resolution
# ---------------------------------------------------------------------------


def test_discover_packs_includes_bundled_cities_and_example():
    entries = discover_packs()
    ids = {entry["id"] for entry in entries}
    assert {"pilot-city", "port-vesper", "ashford"} <= ids
    for entry in entries:
        assert entry["city"] and entry["title"] and entry["dispatch_message"]
        assert entry["echo_count"] >= 1
        pack = load_city_pack(entry["path"])
        assert validate_pack(pack) == []


def test_discover_packs_skips_invalid_pack_dirs(tmp_path):
    broken = tmp_path / "broken-pack"
    broken.mkdir()
    (broken / "echoes.json").write_text("{not json", encoding="utf-8")
    (broken / "locations.json").write_text("[]", encoding="utf-8")

    entries = discover_packs([str(broken)])
    assert all(Path(e["path"]) != broken.resolve() for e in entries)


def test_resolve_pack_ref_accepts_id_city_name_and_rejects_unknown():
    assert resolve_pack_ref("port-vesper").name == "port-vesper"
    assert resolve_pack_ref("Port Vesper").name == "port-vesper"
    assert resolve_pack_ref("examples/custom-pack").name == "custom-pack"
    assert resolve_pack_ref(None).name == "pilot-city"
    with pytest.raises(ContentError):
        resolve_pack_ref("definitely-not-a-real-city-12345")


# ---------------------------------------------------------------------------
# Local HTTP server: city selector, journey proposal, story unlock, isolated saves
# ---------------------------------------------------------------------------


@pytest.fixture()
def server(tmp_path):
    base_save = tmp_path / "save.json"
    handler = build_handler(str(REPO_ROOT / "content" / "city-packs" / "pilot-city"), str(base_save))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}", base_save, tmp_path
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def _get(url: str):
    with urllib.request.urlopen(url, timeout=10) as res:
        return res.status, json.loads(res.read().decode("utf-8"))


def _post(url: str, payload: dict):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def test_server_city_selector_journey_dispatch_and_isolated_saves(server):
    base_url, base_save, tmp_path = server
    _, initial = _get(f"{base_url}/api/state")
    assert initial["active_pack_id"] == "pilot-city"
    assert initial["journey_proposal"] is not None
    assert initial["journey_proposal"]["id"] != "pilot-city"
    assert initial["journey_proposal"]["dispatch_message"]
    assert initial["state"]["story_mode"] is False

    # Take the fictional journey to Port Vesper via dispatch.
    proposal_id = initial["journey_proposal"]["id"]
    status, body = _post(f"{base_url}/api/packs/select", {"pack_id": proposal_id})
    assert status == 200 and body["ok"] is True
    assert body["active_pack_id"] == proposal_id

    # Explicit switch to port-vesper with story mode on.
    status, body = _post(
        f"{base_url}/api/packs/select", {"pack_id": "port-vesper", "story_mode": True}
    )
    assert status == 200 and body["active_pack_id"] == "port-vesper"

    _, state = _get(f"{base_url}/api/state")
    assert state["active_pack"]["city"] == "Port Vesper"
    assert state["state"]["story_mode"] is True
    assert len(state["echoes"]) == 3
    assert all(e["status"] == "available" for e in state["echoes"])

    # Play an echo with zero GPS coordinates.
    target = state["echoes"][1]["id"]
    status, unlocked = _post(f"{base_url}/api/unlock/story", {"echo_id": target})
    assert status == 200 and unlocked["mode"] == "story"
    _, echo_detail = _get(f"{base_url}/api/echo/{target}")
    assert echo_detail["unlocked_mode"] == "story"
    assert echo_detail["full_memory"] != echo_detail["standard_memory"]

    status, responded = _post(f"{base_url}/api/respond", {"echo_id": target, "tone": "confront"})
    assert status == 200 and responded["tokens"] == 1

    # Per-city save file exists and does not touch the default pilot save.
    other_save = tmp_path / "save--port-vesper.json"
    assert other_save.is_file()
    assert not base_save.exists()

    # Switch back to pilot-city: progress there is untouched.
    _post(f"{base_url}/api/packs/select", {"pack_id": "pilot-city"})
    _, pilot_state = _get(f"{base_url}/api/state")
    assert pilot_state["state"]["completed"] == 0
    assert pilot_state["state"]["story_mode"] is False

    # Switch back to Port Vesper: progress is restored from its own save.
    _post(f"{base_url}/api/packs/select", {"pack_id": "port-vesper"})
    _, restored = _get(f"{base_url}/api/state")
    assert restored["state"]["completed"] == 1
    assert restored["state"]["tokens"] == 1
    assert next(p for p in restored["packs"] if p["id"] == "port-vesper")["completed"] == 1


def test_server_mode_toggle_and_error_codes(server):
    base_url, _, _ = server
    status, body = _post(f"{base_url}/api/mode", {"story_mode": True})
    assert status == 200 and body["story_mode"] is True
    _, state = _get(f"{base_url}/api/state")
    assert all(e["status"] == "available" for e in state["echoes"])

    status, _ = _post(f"{base_url}/api/mode", {"story_mode": "yes"})
    assert status == 400

    status, _ = _post(f"{base_url}/api/packs/select", {"pack_id": "nope-city"})
    assert status == 404

    status, _ = _post(f"{base_url}/api/packs/select", {})
    assert status == 400

    status, _ = _get(f"{base_url}/api/packs")
    assert status == 200


# ---------------------------------------------------------------------------
# CLI parity
# ---------------------------------------------------------------------------


def test_cli_packs_and_story_commands(tmp_path, capsys):
    assert cli_main(["packs", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {p["id"] for p in data["packs"]} >= {"pilot-city", "port-vesper", "ashford"}

    save = tmp_path / "cli.json"
    # Select city by id, turn on Story mode, play two echoes back-to-back with no GPS.
    assert cli_main(["--pack", "ashford", "--save", str(save), "--story", "list", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert [e["id"] for e in listed["echoes"]] == ["af_001", "af_002", "af_003"]
    assert all(e["status"] == "available" for e in listed["echoes"])

    assert cli_main(["--pack", "ashford", "--save", str(save), "story", "af_001"]) == 0
    assert "by story" in capsys.readouterr().out
    assert cli_main(["--pack", "ashford", "--save", str(save), "respond", "af_001", "comfort"]) == 0
    assert "tokens=1 completed=1" in capsys.readouterr().out

    # Story unlock alone (story_mode already persisted true) lets day 2 complete immediately.
    assert cli_main(["--pack", "ashford", "--save", str(save), "story", "af_002"]) == 0
    capsys.readouterr()
    assert cli_main(["--pack", "ashford", "--save", str(save), "respond", "af_002", "silence"]) == 0
    assert "tokens=2 completed=2" in capsys.readouterr().out
