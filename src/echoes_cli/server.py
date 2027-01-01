from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from echoes_core import flow
from echoes_core.content import ContentError, load_city_pack, validate_pack
from echoes_core.models import UnlockMode
from echoes_core.packs import discover_packs, resolve_pack_ref
from echoes_core.progress import ProgressError
from echoes_core.save import load_state, save_state
from echoes_core.session import GameSession

WEB_DIR = Path(__file__).resolve().parent / "web"


def _json(handler: BaseHTTPRequestHandler, status: int, payload: dict):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _bytes(handler: BaseHTTPRequestHandler, status: int, body: bytes, content_type: str, headers: dict | None = None):
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    for key, value in (headers or {}).items():
        handler.send_header(key, value)
    handler.end_headers()
    handler.wfile.write(body)


def _location_views(session: GameSession) -> list[dict]:
    locations = []
    for loc in session.locations.values():
        linked = [echo for echo in session.echoes if echo.location_id == loc.id]
        locations.append({
            "id": loc.id,
            "name": loc.name,
            "lat": loc.lat,
            "lng": loc.lng,
            "radius_m": loc.radius_m,
            "district": linked[0].district if linked else "",
            "echo_ids": [echo.id for echo in linked],
        })
    return locations


def _load_valid_pack(pack_dir: str | Path) -> dict:
    try:
        pack = load_city_pack(pack_dir)
    except ContentError as e:
        raise ContentError(f"Invalid content: {e}") from e
    errors = validate_pack(pack)
    if errors:
        raise ContentError("Invalid content: " + "; ".join(errors))
    return pack


def _save_for_pack(base_save: Path, pack_id: str, default_pack_id: str) -> Path:
    """Per-city save files so switching cities never overwrites another city's progress.

    The initial/default pack keeps ``--save`` so existing saves remain compatible.
    """
    if pack_id == default_pack_id:
        return base_save
    safe_id = "".join(ch for ch in pack_id if ch.isalnum() or ch in ("-", "_")) or "pack"
    return base_save.with_name(f"{base_save.stem}--{safe_id}{base_save.suffix}")


class _ServerContext:
    """Mutable runtime state shared by Handler instances (supports switching cities)."""

    def __init__(self, pack_dir: str | None, save_path: str, extra_pack_dirs: list[str | Path] | None = None):
        self.base_save = Path(save_path)
        self.default_pack_dir = resolve_pack_ref(pack_dir).resolve()
        self.default_pack_id = self.default_pack_dir.name
        self.extra_pack_dirs = list(extra_pack_dirs or [])
        if pack_dir:
            self.extra_pack_dirs.append(pack_dir)
        self.packs: dict[str, dict] = {}
        self.active_id = ""
        self.session: GameSession | None = None
        self.pack_dir: Path = self.default_pack_dir
        self.save_path = self.base_save
        self._refresh_catalog()
        self._switch_to(self.default_pack_id)

    def _refresh_catalog(self) -> None:
        entries = discover_packs(self.extra_pack_dirs)
        default_path = self.default_pack_dir.as_posix()
        default_entry = next((entry for entry in entries if entry["path"] == default_path), None)
        if default_entry is None:
            default_entry = self._build_fallback_entry(self.default_pack_dir)
        self.default_pack_id = default_entry["id"]
        # Put the starting/default city first so selectors list it first.
        ordered = [default_entry] + [e for e in entries if e["path"] != default_path]
        self.packs = {entry["id"]: entry for entry in ordered}

    def _build_fallback_entry(self, path: Path) -> dict:
        pack = _load_valid_pack(path)
        name = path.name.replace("-", " ").title()
        return {
            "id": path.name,
            "city": name,
            "title": f"{name} mysteries",
            "tagline": "",
            "sender": "Unknown sender",
            "dispatch_message": f"Unknown sender: Pretend you've arrived in {name}. The mystery comes to you.",
            "echo_count": len(pack["echoes"]),
            "location_count": len(pack["locations"]),
            "path": path.resolve().as_posix(),
        }

    def _switch_to(self, pack_id: str, story_mode: bool | None = None) -> dict:
        entry = self.packs.get(pack_id)
        if entry is None:
            raise KeyError(pack_id)
        path = Path(entry["path"])
        self.active_id = entry["id"]
        self.pack_dir = path
        self.save_path = _save_for_pack(self.base_save, self.active_id, self.default_pack_id)
        pack = _load_valid_pack(path)
        state = load_state(self.save_path)
        if story_mode is not None:
            state.story_mode = story_mode
        self.session = GameSession(pack, state=state)
        return entry

    def save_now(self) -> None:
        if self.session is not None:
            save_state(self.session.state, self.save_path)

    def pack_public(self, entry: dict) -> dict:
        save_file = _save_for_pack(self.base_save, entry["id"], self.default_pack_id)
        try:
            st = load_state(save_file)
            pack = _load_valid_pack(Path(entry["path"]))
            ids = {raw["id"] for raw in pack["echoes"]}
            completed = sum(1 for eid in st.completed_echoes if eid in ids)
        except (OSError, ValueError, ContentError):
            completed = 0
        return {
            "id": entry["id"],
            "city": entry["city"],
            "title": entry["title"],
            "tagline": entry["tagline"],
            "sender": entry["sender"],
            "dispatch_message": entry["dispatch_message"],
            "echo_count": entry["echo_count"],
            "completed": completed,
            "active": entry["id"] == self.active_id,
        }


def build_handler(pack_dir: str | None, save_path: str, extra_pack_dirs: list[str | Path] | None = None):
    try:
        ctx = _ServerContext(pack_dir, save_path, extra_pack_dirs)
    except ContentError as e:
        raise SystemExit(f"Invalid content: {e}") from e

    def pack_info_payload() -> dict:
        packs = [ctx.pack_public(e) for e in ctx.packs.values()]
        # Fictional journey proposal: another valid city pack the player can step into next.
        active_idx = next((i for i, p in enumerate(packs) if p["active"]), 0)
        others = [p for i, p in enumerate(packs) if i != active_idx]
        # Prefer an unfinished city for the next fictional dispatch proposal.
        next_proposal = next((p for p in others if p["completed"] < p["echo_count"]), None) or (others[0] if others else None)
        return {
            "packs": packs,
            "active_pack_id": ctx.active_id,
            "journey_proposal": next_proposal,
        }

    def flow_payload() -> dict:
        session = ctx.session
        packs_info = pack_info_payload()
        active_pack = next((p for p in packs_info["packs"] if p["active"]), None)
        nxt = session.next_echo()
        return {
            "active_pack_id": ctx.active_id,
            "active_pack": active_pack,
            "journey_proposal": packs_info["journey_proposal"],
            "finished": nxt is None,
            "next_echo_id": nxt.id if nxt else None,
            "next": flow.describe_echo(session, nxt) if nxt else None,
            "progress": flow.progress_snapshot(session),
            "clues": flow.clue_log(session),
            "flags": flow.flag_items(session),
            "story_mode": session.state.story_mode,
        }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):  # quieter
            return

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            return json.loads(raw.decode("utf-8") or "{}")

        def _serve_static(self, path: str) -> bool:
            if path == "/":
                path = "/index.html"
            allowed = {
                "/index.html": ("index.html", "text/html; charset=utf-8"),
                "/styles.css": ("styles.css", "text/css; charset=utf-8"),
                "/app.js": ("app.js", "application/javascript; charset=utf-8"),
                "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json; charset=utf-8"),
                "/sw.js": ("sw.js", "application/javascript; charset=utf-8"),
                "/icon-192.png": ("icon-192.png", "image/png"),
                "/icon-512.png": ("icon-512.png", "image/png"),
            }
            if path not in allowed:
                return False
            name, ctype = allowed[path]
            file_path = WEB_DIR / name
            if not file_path.exists():
                return False
            no_cache = {"Cache-Control": "no-cache"} if path in ("/index.html", "/sw.js", "/manifest.webmanifest") else None
            _bytes(self, 200, file_path.read_bytes(), ctype, no_cache)
            return True

        def do_GET(self):
            parsed = urlparse(self.path)
            if self._serve_static(parsed.path):
                return
            if parsed.path == "/api/health":
                return _json(self, 200, {"ok": True})
            if parsed.path == "/api/locations":
                return _json(self, 200, {"locations": _location_views(ctx.session)})
            if parsed.path == "/api/packs":
                return _json(self, 200, pack_info_payload())
            if parsed.path == "/api/flow":
                return _json(self, 200, flow_payload())
            if parsed.path == "/api/state":
                now = datetime.now().astimezone()
                session = ctx.session
                views = []
                for v in session.list_echo_views(now):
                    e = v.echo
                    views.append({
                        "id": e.id,
                        "day_index": e.day_index,
                        "title": e.title,
                        "district": e.district,
                        "status": v.status,
                        "preview": e.preview,
                        "location_id": e.location_id,
                    })
                ending = session.ending_summary()
                packs_info = pack_info_payload()
                active_pack = next((p for p in packs_info["packs"] if p["active"]), None)
                return _json(self, 200, {
                    "echoes": views,
                    "locations": _location_views(session),
                    "packs": packs_info["packs"],
                    "active_pack_id": ctx.active_id,
                    "active_pack": active_pack,
                    "journey_proposal": packs_info["journey_proposal"],
                    "state": {
                        "tokens": len(session.state.tokens),
                        "completed": len(session.state.completed_echoes),
                        "full_game_unlocked": session.state.full_game_unlocked,
                        "memory_flood_unlocked": session.state.memory_flood_unlocked,
                        "story_mode": session.state.story_mode,
                        "ending": ending.ending_id,
                        "ending_summary": ending.summary,
                    },
                })
            if parsed.path.startswith("/api/echo/"):
                session = ctx.session
                echo_id = parsed.path.rsplit("/", 1)[-1]
                try:
                    echo = session.get_echo(echo_id)
                    loc = session.get_location_for_echo(echo)
                except ProgressError as e:
                    return _json(self, 404, {"error": str(e)})
                return _json(self, 200, {
                    "id": echo.id,
                    "title": echo.title,
                    "preview": echo.preview,
                    "full_memory": echo.full_memory,
                    "standard_memory": echo.standard_memory,
                    "location": {"id": loc.id, "name": loc.name, "lat": loc.lat, "lng": loc.lng, "radius_m": loc.radius_m},
                    "choices": [{"id": c.id, "tone": c.tone.value, "text": c.text, "reply": c.reply} for c in echo.choices],
                    "clue": echo.clue,
                    "unlocked_mode": session.state.unlocked_echoes.get(echo.id).value if echo.id in session.state.unlocked_echoes else None,
                    "completed": session.state.has_completed(echo.id),
                    "tone": flow.tone_for_echo(session, echo.id),
                })
            return _json(self, 404, {"error": "not found"})

        def do_POST(self):
            parsed = urlparse(self.path)
            try:
                if parsed.path == "/api/packs/select":
                    body = self._read_json()
                    pack_id = body.get("pack_id")
                    if not isinstance(pack_id, str) or not pack_id:
                        return _json(self, 400, {"error": "pack_id is required"})
                    story_mode = body.get("story_mode")
                    if story_mode is not None and not isinstance(story_mode, bool):
                        return _json(self, 400, {"error": "story_mode must be a boolean"})
                    try:
                        ctx._switch_to(pack_id, story_mode=story_mode)
                    except KeyError:
                        return _json(self, 404, {"error": f"Unknown city pack: {pack_id}"})
                    ctx.save_now()
                    return _json(self, 200, {"ok": True, **pack_info_payload()})
                if parsed.path == "/api/mode":
                    session = ctx.session
                    body = self._read_json()
                    story_mode = body.get("story_mode")
                    if not isinstance(story_mode, bool):
                        return _json(self, 400, {"error": "story_mode must be a boolean"})
                    session.set_story_mode(story_mode)
                    ctx.save_now()
                    return _json(self, 200, {"ok": True, "story_mode": session.state.story_mode})
                if parsed.path == "/api/play/open":
                    session = ctx.session
                    body = self._read_json()
                    echo_id = body.get("echo_id")
                    if echo_id is not None and (not isinstance(echo_id, str) or not echo_id):
                        return _json(self, 400, {"error": "echo_id must be a non-empty string when provided"})
                    try:
                        echo = flow.open_for_play(session, echo_id)
                    except ProgressError as e:
                        status = 404 if str(e).startswith("Unknown echo") else 400
                        return _json(self, status, {"error": str(e)})
                    ctx.save_now()
                    if echo is None:
                        return _json(self, 200, {"ok": True, "finished": True, "echo": None, "flow": flow_payload()})
                    return _json(self, 200, {"ok": True, "finished": False, "echo": flow.describe_echo(session, echo), "flow": flow_payload()})
                if parsed.path == "/api/unlock/story":
                    session = ctx.session
                    body = self._read_json()
                    session.unlock_story(body["echo_id"])
                    ctx.save_now()
                    return _json(self, 200, {"ok": True, "mode": "story"})
                if parsed.path == "/api/unlock/visit":
                    session = ctx.session
                    body = self._read_json()
                    echo_id = body["echo_id"]
                    echo = session.get_echo(echo_id)
                    loc = session.get_location_for_echo(echo)
                    if "lat" in body and "lng" in body:
                        lat = float(body["lat"])
                        lng = float(body["lng"])
                        demo = False
                    elif body.get("demo") is True:
                        lat, lng = loc.lat, loc.lng
                        demo = True
                    else:
                        return _json(self, 400, {"error": "lat/lng required unless demo=true"})
                    dist = session.unlock_visit(echo_id, player_lat=lat, player_lng=lng)
                    ctx.save_now()
                    return _json(self, 200, {
                        "ok": True,
                        "distance_m": dist,
                        "radius_m": loc.radius_m,
                        "mode": "visit",
                        "demo": demo,
                    })
                if parsed.path == "/api/unlock/deduction":
                    session = ctx.session
                    body = self._read_json()
                    echo_id = body["echo_id"]
                    session.unlock_deduction(echo_id)
                    ctx.save_now()
                    return _json(self, 200, {"ok": True, "mode": "deduction"})
                if parsed.path == "/api/respond":
                    session = ctx.session
                    body = self._read_json()
                    echo = session.get_echo(body["echo_id"])
                    tokens_before = len(session.state.tokens)
                    flags_before = {k for k, v in session.state.flags.items() if v}
                    session.respond(echo.id, body["tone"], datetime.now().astimezone())
                    ctx.save_now()
                    ending = session.ending_summary()
                    chosen = next((c for c in echo.choices if c.tone.value == body["tone"]), None)
                    mode = session.state.unlocked_echoes.get(echo.id)
                    full = mode in (UnlockMode.VISIT, UnlockMode.STORY)
                    nxt = session.next_echo()
                    return _json(self, 200, {
                        "ok": True,
                        "ending": ending.ending_id,
                        "tokens": len(session.state.tokens),
                        "echo_id": echo.id,
                        "tone": body["tone"],
                        "reply": (chosen.reply if chosen and chosen.reply else flow.default_reply(str(body["tone"]))),
                        "token_awarded": len(session.state.tokens) > tokens_before,
                        "clue": echo.clue if full else "",
                        "flags_added": [
                            item for item in flow.flag_items(session) if item["id"] not in flags_before
                        ],
                        "flags": flow.flag_items(session),
                        "completed": len(session.state.completed_echoes),
                        "total": len(session.echoes),
                        "next_echo_id": nxt.id if nxt else None,
                        "next_echo_title": nxt.title if nxt else None,
                        "pack_completed": nxt is None,
                        "ending_summary": ending.summary,
                    })
                if parsed.path == "/api/reset":
                    session = ctx.session
                    story_mode = session.state.story_mode
                    session.state = type(session.state)()
                    session.state.story_mode = story_mode
                    ctx.save_now()
                    return _json(self, 200, {"ok": True})
                if parsed.path == "/api/debug/unlock-all":
                    session = ctx.session
                    session.state.full_game_unlocked = True
                    session.state.memory_flood_unlocked = True
                    ctx.save_now()
                    return _json(self, 200, {"ok": True})
            except ProgressError as e:
                return _json(self, 400, {"error": str(e)})
            except Exception as e:
                return _json(self, 400, {"error": str(e)})
            return _json(self, 404, {"error": "not found"})

    return Handler


def run_server(host: str = "127.0.0.1", port: int = 8765, pack_dir: str | None = None, save_path: str = ".local/save.json", extra_pack_dirs: list[str] | None = None):
    handler = build_handler(pack_dir, save_path, extra_pack_dirs=extra_pack_dirs)
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Echoes local server running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> int:
    p = argparse.ArgumentParser(description="Run local Echoes prototype web server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--pack", default=None, help="Initial city pack directory (defaults to the bundled pilot pack)")
    p.add_argument("--extra-pack", action="append", default=[], help="Additional city pack directory to offer in the in-app city selector (repeatable)")
    p.add_argument("--save", default=".local/save.json")
    args = p.parse_args()
    run_server(host=args.host, port=args.port, pack_dir=args.pack, save_path=args.save, extra_pack_dirs=args.extra_pack)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
