from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from echoes_core import flow
from echoes_core.content import ContentError, load_city_pack, validate_pack
from echoes_core.packs import discover_packs, resolve_pack_ref
from echoes_core.progress import ProgressError
from echoes_core.save import load_state, save_state
from echoes_core.session import GameSession


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _load_session(pack_dir: str | None, save_path: str) -> tuple[GameSession, Path]:
    try:
        pack_path = Path(resolve_pack_ref(pack_dir)).resolve()
        pack = load_city_pack(pack_path)
    except ContentError as e:
        raise SystemExit(f"Content invalid:\n{e}") from e
    errors = validate_pack(pack)
    if errors:
        raise SystemExit("Content invalid:\n" + "\n".join(errors))
    save = Path(save_path)
    state = load_state(save)
    session = GameSession(pack, state=state)
    session.pack_dir = str(pack_path)
    return session, save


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


def _read_tone_interactive(choices) -> str | None:
    lookup = {"1": "comfort", "2": "confront", "3": "silence"}
    while True:
        try:
            raw = input("Your reply [1/2/3 or comfort/confront/silence, q to save & quit]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if raw in ("q", "quit", "exit"):
            return None
        if raw in lookup:
            raw = lookup[raw]
        if raw in {c.tone.value for c in choices}:
            return raw
        print("Please enter 1, 2, or 3 (or comfort / confront / silence).")


def cmd_play(args) -> int:
    """Guided end-to-end loop: open signal -> read memory & clue -> reply -> next echo."""
    session, save = _prepare_session(args)
    pack_dir = Path(session.pack_dir).resolve().as_posix()
    all_packs = discover_packs([args.pack] if args.pack else None)
    active_entry = next((e for e in all_packs if Path(e["path"]).resolve().as_posix() == pack_dir), None)
    sender = active_entry["sender"] if active_entry else "Unknown sender"
    city = active_entry["city"] if active_entry else Path(pack_dir).name
    pack_title = active_entry["title"] if active_entry else ""

    scripted: list[str] = []
    if getattr(args, "tones", None):
        scripted = [t.strip().lower() for t in args.tones.split(",") if t.strip()]
        bad = [t for t in scripted if t not in ("comfort", "confront", "silence")]
        if bad:
            print(f"Error: invalid tone(s) in --tones: {', '.join(bad)}")
            return 2

    limit = getattr(args, "limit", None)
    played = 0
    heading = f"{city} - {pack_title}" if pack_title else city
    print(f"=== {heading} | Play from anywhere (no GPS, no travel) ===")

    while True:
        if limit is not None and played >= limit:
            break
        echo = flow.open_for_play(session, None)
        if echo is None:
            break
        save_state(session.state, save)
        loc = session.get_location_for_echo(echo)
        detail = flow.describe_echo(session, echo)

        print()
        print(f"--- Echo {len(session.state.completed_echoes) + 1} of {len(session.echoes)} (Day {echo.day_index}): {echo.title} ---")
        print(f"Imagined place: {loc.name} ({echo.district})")
        print(f"[Incoming message] {echo.preview}")
        print()
        print(detail["memory"])
        if detail["clue"]:
            print(f"Clue uncovered: {detail['clue']}")
        print()
        print("How do you answer?")
        for i, choice in enumerate(echo.choices, start=1):
            print(f"  {i}. [{choice.tone.value.capitalize()}] {choice.text}")

        if scripted:
            tone = scripted.pop(0)
        else:
            tone = _read_tone_interactive(echo.choices)
            if tone is None:
                break

        tokens_before = len(session.state.tokens)
        flags_before = {k for k, v in session.state.flags.items() if v}
        session.respond(echo.id, tone, _now())
        save_state(session.state, save)
        chosen = next(c for c in echo.choices if c.tone.value == tone)
        ending = session.ending_summary()

        print(f"> You ({tone}): {chosen.text}")
        print(f"{sender}: {chosen.reply or flow.default_reply(tone)}")
        if len(session.state.tokens) > tokens_before:
            print(f"+1 token (tokens={len(session.state.tokens)})")
        else:
            print(f"No token for this unlock mode (tokens={len(session.state.tokens)})")
        new_threads = [
            flow.label_for_flag(flag) for flag, enabled in session.state.flags.items()
            if enabled and flag not in flags_before
        ]
        for thread in new_threads:
            print(f"New thread: {thread}")
        print(f"Ending tendency: {ending.ending_id} - {ending.summary}")
        played += 1

    progress = flow.progress_snapshot(session)
    print()
    if progress["total"] > 0 and progress["completed"] >= progress["total"]:
        print(f"CITY COMPLETE: {city} ({progress['completed']}/{progress['total']} echoes, {progress['tokens']} tokens)")
        print(f"Ending: {progress['ending']} - {progress['ending_summary']}")
        others = [
            e for e in discover_packs()
            if Path(e["path"]).resolve().as_posix() != pack_dir
        ]
        if others:
            other = others[0]
            print()
            print(other["dispatch_message"])
            print(f"Continue the journey: py play.py --pack {other['id']} play")
    else:
        nxt = session.next_echo()
        nxt_label = f" (next: {nxt.title})" if nxt else ""
        print(f"Progress saved to {save}: {progress['completed']}/{progress['total']} completed{nxt_label}. Run `py play.py play` to continue.")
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

    s = sub.add_parser("play", help="Play the city end-to-end from anywhere (guided loop, Story unlocks, no GPS)")
    s.add_argument("--tones", default=None, help="Comma-separated tones (comfort,confront,silence) to play non-interactively")
    s.add_argument("--limit", type=int, default=None, help="Stop after this many echoes (progress is saved)")
    s.set_defaults(func=cmd_play)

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
