from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from echoes_cli.app import main as cli_main
from echoes_cli.server import build_handler
from echoes_core import flow
from echoes_core.content import load_city_pack, validate_pack
from echoes_core.models import PlayerState, Tone
from echoes_core.progress import ProgressError, ProgressService
from echoes_core.save import load_state, save_state
from echoes_core.session import GameSession

REPO_ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)


def _session(pack_name="pilot-city") -> GameSession:
    pack = load_city_pack(REPO_ROOT / "content" / "city-packs" / pack_name)
    return GameSession(pack, state=PlayerState())


# ---------------------------------------------------------------------------
# Core flow rules and flag/clue/reply data
# ---------------------------------------------------------------------------


def test_complete_echo_records_choice_flags_and_roundtrips(tmp_path):
    session = _session()
    echo = session.next_echo()
    session.unlock_story(echo.id)
    session.respond(echo.id, Tone.COMFORT, NOW)

    assert session.state.flags.get("act1_soft") is True
    assert "act1_probe" not in session.state.flags
    assert flow.tone_for_echo(session, echo.id) == "comfort"
    assert flow.tone_for_echo(session, "echo_002") is None

    save_path = tmp_path / "flags.json"
    save_state(session.state, save_path)
    reloaded = load_state(save_path)
    assert reloaded.flags.get("act1_soft") is True


def test_open_for_play_story_unlocks_without_travel_or_cooldown():
    session = _session()
    assert session.state.story_mode is False

    first = flow.open_for_play(session, None)
    assert first.id == "echo_001"
    session.respond(first.id, "comfort", NOW)

    # Story mode is OFF and only seconds have passed, yet the flow opens echo 2.
    second = flow.open_for_play(session, None)
    assert second.id == "echo_002"
    assert session.state.unlocked_echoes[second.id].value == "story"
    assert flow.is_full_memory(session.state.unlocked_echoes[second.id].value) is True
    session.respond(second.id, "confront", NOW)

    # Explicit echo_id works too and leaves next unfinished order intact.
    third = flow.open_for_play(session, "echo_003")
    assert third.id == "echo_003"
    assert flow.open_for_play(session).id == "echo_003"


def test_open_for_play_respects_entitlement_paywall():
    from dataclasses import replace

    session = _session()
    echo = session.echoes[-1]

    day16 = replace(echo, id="echo_day_16", day_index=16)
    session.echoes.append(day16)
    session.echoes_by_id[day16.id] = day16
    with pytest.raises(ProgressError, match="entitlement"):
        flow.open_for_play(session, day16.id)


def test_bundled_packs_have_clues_and_replies_and_validate():
    for name in ("pilot-city", "port-vesper", "ashford"):
        raw = load_city_pack(REPO_ROOT / "content" / "city-packs" / name)
        assert validate_pack(raw) == []
        session = GameSession(raw)
        for echo in session.echoes:
            assert echo.clue.strip(), f"{echo.id} missing clue"
            opened = flow.describe_echo(session, flow.open_for_play(session, echo.id))
            assert opened["clue"] == echo.clue
            assert opened["full_unlocked"] is True
            assert all(c["reply"].strip() for c in opened["choices"])


def test_validator_rejects_non_string_clue_and_reply():
    pack = load_city_pack(REPO_ROOT / "content" / "city-packs" / "pilot-city")
    pack["echoes"][0]["clue"] = 42
    pack["echoes"][0]["choices"][0]["reply"] = ["not", "a", "string"]
    errors = validate_pack(pack)
    assert any("clue must be a string" in e for e in errors)
    assert any("reply must be a string" in e for e in errors)


def test_flag_labels_fallback_for_custom_flags():
    assert flow.label_for_flag("custom_clue_flag") == "Custom clue flag"


# ---------------------------------------------------------------------------
# HTTP flow endpoints
# ---------------------------------------------------------------------------


@pytest.fixture()
def server(tmp_path):
    handler = build_handler(str(REPO_ROOT / "content" / "city-packs" / "pilot-city"), str(tmp_path / "save.json"))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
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


def test_server_play_flow_completes_entire_city_without_gps(server):
    status, flow_state = _get(f"{server}/api/flow")
    assert status == 200
    assert flow_state["finished"] is False
    assert flow_state["next_echo_id"] == "echo_001"
    assert flow_state["progress"]["completed"] == 0
    assert all(c["clue"] is None for c in flow_state["clues"])

    tones = ["comfort", "confront", "silence", "comfort", "confront"]
    seen_ids = []
    for i, tone in enumerate(tones):
        status, opened = _post(f"{server}/api/play/open", {})
        assert status == 200 and opened["ok"] is True and opened["finished"] is False
        echo = opened["echo"]
        assert echo["full_unlocked"] is True and echo["clue"]
        seen_ids.append(echo["id"])

        status, res = _post(f"{server}/api/respond", {"echo_id": echo["id"], "tone": tone})
        assert status == 200 and res["ok"] is True
        assert res["reply"].strip()
        assert res["token_awarded"] is True
        assert res["completed"] == i + 1
        assert res["pack_completed"] is (i == len(tones) - 1)
        if not res["pack_completed"]:
            assert res["next_echo_id"] and res["next_echo_id"] != echo["id"]

    assert seen_ids == ["echo_001", "echo_002", "echo_003", "echo_004", "echo_005"]

    status, done = _get(f"{server}/api/flow")
    assert status == 200
    assert done["finished"] is True
    assert done["next_echo_id"] is None
    assert done["progress"]["tokens"] == 5
    assert all(c["clue"] for c in done["clues"])
    assert len(done["flags"]) >= 4

    # Opening when finished is a clean no-op, not an error.
    status, opened = _post(f"{server}/api/play/open", {})
    assert status == 200 and opened["finished"] is True and opened["echo"] is None


def test_server_play_flow_errors_and_city_switch(server):
    assert _post(f"{server}/api/play/open", {"echo_id": "missing"})[0] == 404
    assert _post(f"{server}/api/play/open", {"echo_id": 123})[0] == 400

    status, _ = _post(f"{server}/api/packs/select", {"pack_id": "port-vesper", "story_mode": False})
    assert status == 200
    _, flow_state = _get(f"{server}/api/flow")
    assert flow_state["active_pack_id"] == "port-vesper"
    assert flow_state["progress"]["total"] == 3
    assert flow_state["next_echo_id"] == "pv_001"


# ---------------------------------------------------------------------------
# CLI `play` loop
# ---------------------------------------------------------------------------


def test_cli_play_scripted_full_city(tmp_path, capsys):
    save = tmp_path / "cli_play.json"
    rc = cli_main([
        "--pack", "port-vesper", "--save", str(save),
        "play", "--tones", "comfort,confront,silence",
    ])
    out = capsys.readouterr().out
    assert rc == 0
    assert "Clue uncovered:" in out
    assert "+1 token" in out
    assert "CITY COMPLETE: Port Vesper (3/3 echoes, 3 tokens)" in out
    assert "Continue the journey: py play.py --pack" in out

    loaded = load_state(save)
    assert loaded.completed_echoes == ["pv_001", "pv_002", "pv_003"]
    assert loaded.flags.get("pv_signal_noted") is True


def test_cli_play_resumes_across_runs(tmp_path, capsys):
    save = tmp_path / "resume.json"
    assert cli_main(["--pack", "ashford", "--save", str(save), "play", "--limit", "1", "--tones", "comfort"]) == 0
    assert "Progress saved to" in capsys.readouterr().out

    # Second run picks up af_002 automatically (no GPS, story_mode not needed).
    assert cli_main(["--pack", "ashford", "--save", str(save), "play", "--tones", "confront,silence"]) == 0
    out = capsys.readouterr().out
    assert "--- Echo 2 of 3 (Day 2): Key Without a Number ---" in out
    assert "--- Echo 3 of 3 (Day 3): Snow on the Tracks ---" in out
    assert "--- Echo 1 of 3 (Day 1): Departure Board ---" not in out
    assert "CITY COMPLETE: Ashford (3/3 echoes, 3 tokens)" in out


def test_cli_play_interactive_quit_and_invalid_tones(tmp_path, monkeypatch, capsys):
    save = tmp_path / "interactive.json"
    answers = iter(["2", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))

    assert cli_main(["--pack", "pilot-city", "--save", str(save), "play"]) == 0
    out = capsys.readouterr().out
    assert "You (confront)" in out
    assert load_state(save).completed_echoes == ["echo_001"]

    assert cli_main(["--save", str(save), "play", "--tones", "dance"]) == 2
