from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from echoes_core.content import ContentError, load_city_pack, validate_pack
from echoes_core.packs import discover_packs, resolve_pack_ref
from echoes_core.progress import ProgressError
from echoes_core.save import load_state, save_state
from echoes_core.session import GameSession


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _load_session(pack_dir: str | None, save_path: str) -> tuple[GameSession, Path]:
    try:
        pack = load_city_pack(resolve_pack_ref(pack_dir))
    except ContentError as e:
        raise SystemExit(f"Content invalid:\n{e}") from e
    errors = validate_pack(pack)
    if errors:
        raise SystemExit("Content invalid:\n" + "\n".join(errors))
    save = Path(save_path)
    state = load_state(save)
    return GameSession(pack, state=state), save


def _prepare_session(args) -> tuple[GameSession, Path]:
    session, save = _load_session(getattr(args, "pack", None), args.save)
    if getattr(args, "story", False):
        session.set_story_mode(True)
        save_state(session.state, save)
    return session, save


def cmd_list(args) -> int:
    session, _ = _prepare_session(args)
    now = _now()
    views = session.list_echo_views(now)
    ending = session.ending_summary()
    if getattr(args, "json", False):
        payload = {
            "echoes": [
                {
                    "id": view.echo.id,
                    "day_index": view.echo.day_index,
                    "title": view.echo.title,
                    "district": view.echo.district,
                    "status": view.status,
                }
                for view in views
            ],
            "summary": {
                "tokens": len(session.state.tokens),
                "completed": len(session.state.completed_echoes),
                "ending": ending.ending_id,
            },
        }
        print(json.dumps(payload, ensure_ascii=False))
        return 0

    for view in views:
        e = view.echo
        marker = {
            "completed": "[x]",
            "unlocked": "[*]",
            "available": "[ ]",
            "locked_time": "[~]",
            "locked_paywall": "[$]",
        }[view.status]
        print(f"{marker} {e.day_index:02d} {e.id} - {e.title} ({view.status})")
    print("---")
    print(f"tokens={len(session.state.tokens)} completed={len(session.state.completed_echoes)} ending={ending.ending_id}")
    return 0


def cmd_open(args) -> int:
    session, _ = _load_session(args.pack, args.save)
    echo = session.get_echo(args.echo_id)
    loc = session.get_location_for_echo(echo)
    print(f"{echo.title} ({echo.id})")
    print(f"District: {echo.district} | Act {echo.act} | Location: {loc.name}")
    print()
    print(echo.preview)
    print()
    print("Choices:")
    for c in echo.choices:
        print(f"- {c.tone.value}: {c.text}")
    return 0


def cmd_visit(args) -> int:
    session, save = _load_session(args.pack, args.save)
    echo = session.get_echo(args.echo_id)
    loc = session.get_location_for_echo(echo)
    # Demo behavior: simulate being at the location.
    dist = session.unlock_visit(args.echo_id, player_lat=loc.lat, player_lng=loc.lng)
    save_state(session.state, save)
    print(f"Unlocked {echo.id} by visit (distance {dist:.1f}m). State saved.")
    return 0


def cmd_deduction(args) -> int:
    session, save = _prepare_session(args)
    session.unlock_deduction(args.echo_id)
    save_state(session.state, save)
    print(f"Unlocked {args.echo_id} by deduction (standard memory, no token). State saved.")
    return 0


def cmd_story(args) -> int:
    session, save = _prepare_session(args)
    try:
        session.unlock_story(args.echo_id)
    except ProgressError as e:
        print(f"Error: {e}")
        return 2
    save_state(session.state, save)
    print(f"Unlocked {args.echo_id} by story (full memory, no travel needed). State saved.")
    return 0


def cmd_packs(args) -> int:
    entries = discover_packs([args.pack] if args.pack else None)
    if getattr(args, "json", False):
        print(json.dumps({"packs": entries}, ensure_ascii=False))
        return 0
    for entry in entries:
        print(f"{entry['id']}  |  {entry['city']} — {entry['title']} ({entry['echo_count']} echoes)")
        print(f"    {entry['tagline']}")
    return 0


def cmd_respond(args) -> int:
    session, save = _prepare_session(args)
    try:
        session.respond(args.echo_id, args.tone, _now())
    except ProgressError as e:
        print(f"Error: {e}")
        return 2
    save_state(session.state, save)
    ending = session.ending_summary()
    print(f"Recorded response for {args.echo_id}.")
    print(f"tokens={len(session.state.tokens)} completed={len(session.state.completed_echoes)} ending={ending.ending_id}")
    return 0


def cmd_reset(args) -> int:
    save = Path(args.save)
    if save.exists():
        save.unlink()
    print(f"Removed save: {save}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Echoes of Yesterday local CLI")
    p.add_argument("--pack", default=None, help="City pack directory, pack id, or city name (defaults to the bundled pilot pack; see `packs` command)")
    p.add_argument("--story", action="store_true", help="Enable Story mode (play from anywhere, anytime; removes daily-time locks and persists in save)")
    p.add_argument("--save", default=".local/save.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("list", help="List echoes and status")
    s.add_argument("--json", action="store_true", help="Output JSON instead of text")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("open", help="Show echo details")
    s.add_argument("echo_id")
    s.set_defaults(func=cmd_open)

    s = sub.add_parser("visit", help="Simulate visit unlock at the echo location")
    s.add_argument("echo_id")
    s.set_defaults(func=cmd_visit)

    s = sub.add_parser("deduction", help="Unlock via deduction path")
    s.add_argument("echo_id")
    s.set_defaults(func=cmd_deduction)

    s = sub.add_parser("story", help="Unlock full memory by story/imagined journey without visiting")
    s.add_argument("echo_id")
    s.set_defaults(func=cmd_story)

    s = sub.add_parser("packs", help="List city packs available for selection")
    s.add_argument("--json", action="store_true", help="Output JSON instead of text")
    s.set_defaults(func=cmd_packs)

    s = sub.add_parser("respond", help="Respond with a tone and complete echo")
    s.add_argument("echo_id")
    s.add_argument("tone", choices=["comfort", "confront", "silence"])
    s.set_defaults(func=cmd_respond)

    s = sub.add_parser("reset", help="Delete local save")
    s.set_defaults(func=cmd_reset)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
