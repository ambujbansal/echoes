from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

from .models import Choice, Echo, Location, Tone


class ContentError(ValueError):
    pass


def resolve_pack_dir(pack_dir: str | Path | None = None) -> Path:
    """Locate the pilot city pack across repo checkouts, editable installs, and wheels.

    Resolution order when no explicit existing path is passed:
    1. ``ECHOES_PACK`` environment variable
    2. ``content/city-packs/pilot-city`` in the current working directory
    3. ``content/city-packs/pilot-city`` relative to the source checkout
    4. ``share/echoes/content/city-packs/pilot-city`` inside the Python prefix
    """
    if pack_dir is not None:
        candidate = Path(pack_dir).expanduser()
        if candidate.exists():
            return candidate
        legacy_default = "content/city-packs/pilot-city"
        normalized = str(pack_dir).replace("\\", "/").rstrip("/")
        if normalized != legacy_default:
            return candidate

    candidates: list[Path] = []
    env_pack = os.environ.get("ECHOES_PACK")
    if env_pack:
        candidates.append(Path(env_pack).expanduser())
    candidates.append(Path.cwd() / "content" / "city-packs" / "pilot-city")
    candidates.append(Path(__file__).resolve().parents[2] / "content" / "city-packs" / "pilot-city")
    candidates.append(Path(sys.prefix) / "share" / "echoes" / "content" / "city-packs" / "pilot-city")
    if sys.prefix != sys.base_prefix:
        candidates.append(Path(sys.base_prefix) / "share" / "echoes" / "content" / "city-packs" / "pilot-city")
    for candidate in candidates:
        if (candidate / "echoes.json").exists() and (candidate / "locations.json").exists():
            return candidate
    return candidates[0]


def _load_json_file(path: Path):
    if not path.is_file():
        raise ContentError(f"Missing required file: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ContentError(f"Cannot read {path}: {e}") from e
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ContentError(f"Invalid JSON in {path}: line {e.lineno}, column {e.colno}: {e.msg}") from e


def load_city_pack(pack_dir: str | Path | None = None) -> dict:
    pack_path = resolve_pack_dir(pack_dir)
    echoes = _load_json_file(pack_path / "echoes.json")
    locations = _load_json_file(pack_path / "locations.json")
    return {"echoes": echoes, "locations": locations}


def parse_locations(raw_locations: list[dict]) -> dict[str, Location]:
    locations: dict[str, Location] = {}
    for raw in raw_locations:
        loc = Location(
            id=raw["id"],
            name=raw["name"],
            lat=float(raw["lat"]),
            lng=float(raw["lng"]),
            radius_m=float(raw.get("radius_m", 40)),
        )
        locations[loc.id] = loc
    return locations


def parse_echoes(raw_echoes: list[dict]) -> list[Echo]:
    echoes: list[Echo] = []
    for raw in raw_echoes:
        choices = [
            Choice(
                id=c["id"],
                tone=Tone(c["tone"]),
                text=c["text"],
                flags=c.get("flags", []),
                reply=c.get("reply", "") or "",
            )
            for c in raw.get("choices", [])
        ]
        echoes.append(
            Echo(
                id=raw["id"],
                day_index=int(raw["day_index"]),
                act=int(raw["act"]),
                district=raw["district"],
                location_id=raw["location_id"],
                title=raw["title"],
                preview=raw["preview"],
                full_memory=raw.get("full_memory", raw["preview"]),
                standard_memory=raw.get("standard_memory", raw["preview"]),
                choices=choices,
                clue=raw.get("clue", "") or "",
            )
        )
    return sorted(echoes, key=lambda e: e.day_index)


VALID_TONES = ("comfort", "confront", "silence")


def _is_non_empty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _as_finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _is_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def validate_pack(pack: dict) -> list[str]:
    """Return actionable validation errors for a city pack (empty list means valid).

    Never raises on malformed types; guarantees that a pack with no errors can be
    loaded by ``parse_locations``, ``parse_echoes``, and ``GameSession`` and that
    every echo is reachable under the scheduler's day-index progression.
    """
    if not isinstance(pack, dict):
        return ["Pack root must be a JSON object with 'locations' and 'echoes' arrays"]

    errors: list[str] = []
    raw_locations = pack.get("locations")
    raw_echoes = pack.get("echoes")

    if not isinstance(raw_locations, list):
        errors.append(f"'locations' must be a JSON array of location objects, got {type(raw_locations).__name__}")
        raw_locations = []
    elif not raw_locations:
        errors.append("Pack must define at least one location")

    if not isinstance(raw_echoes, list):
        errors.append(f"'echoes' must be a JSON array of echo objects, got {type(raw_echoes).__name__}")
        raw_echoes = []
    elif not raw_echoes:
        errors.append("Pack must define at least one echo")

    loc_ids: set[str] = set()
    for idx, loc in enumerate(raw_locations):
        if not isinstance(loc, dict):
            errors.append(f"locations[{idx}] must be a JSON object, got {type(loc).__name__}")
            continue

        raw_id = loc.get("id")
        lid = raw_id if _is_non_empty_str(raw_id) else None
        label = lid if lid is not None else f"locations[{idx}]"
        if lid is None:
            errors.append(f"Location at index {idx} must have a non-empty string id")
        elif lid in loc_ids:
            errors.append(f"Duplicate location id: {lid}")
        else:
            loc_ids.add(lid)

        if not _is_non_empty_str(loc.get("name")):
            errors.append(f"Missing or empty name for location {label}")

        for field, low, high in (("lat", -90.0, 90.0), ("lng", -180.0, 180.0)):
            value = loc.get(field)
            number = _as_finite_number(value)
            if number is None or not (low <= number <= high):
                errors.append(
                    f"Invalid {field} for location {label}: {value!r} "
                    f"(expected finite number in [{low:g}, {high:g}])"
                )

        radius = loc.get("radius_m", 40.0)
        rnum = _as_finite_number(radius)
        if rnum is None or rnum <= 0:
            errors.append(f"Invalid radius_m for location {label}: {radius!r} (expected finite number > 0)")

    echo_ids: set[str] = set()
    days: dict[int, str] = {}
    for idx, echo in enumerate(raw_echoes):
        if not isinstance(echo, dict):
            errors.append(f"echoes[{idx}] must be a JSON object, got {type(echo).__name__}")
            continue

        raw_eid = echo.get("id")
        eid = raw_eid if _is_non_empty_str(raw_eid) else None
        label = eid if eid is not None else f"echoes[{idx}]"
        if eid is None:
            errors.append(f"Echo at index {idx} must have a non-empty string id")
        elif eid in echo_ids:
            errors.append(f"Duplicate echo id: {eid}")
        else:
            echo_ids.add(eid)

        location_id = echo.get("location_id")
        if not _is_non_empty_str(location_id):
            errors.append(f"Echo {label} must have a non-empty string location_id")
        elif location_id not in loc_ids:
            errors.append(f"Echo {label} references unknown location {location_id}")

        day = echo.get("day_index")
        if not _is_positive_int(day):
            errors.append(f"Invalid day_index for echo {label}: {day!r} (expected integer >= 1)")
        else:
            if day in days:
                errors.append(f"Duplicate day_index: {day} (echoes {days[day]} and {label})")
            else:
                days[day] = label

        act = echo.get("act")
        if not _is_positive_int(act):
            errors.append(f"Invalid act for echo {label}: {act!r} (expected integer >= 1)")

        for field in ("district", "title", "preview", "full_memory", "standard_memory"):
            if not _is_non_empty_str(echo.get(field)):
                errors.append(f"Echo {label} must have a non-empty string {field}")

        if "clue" in echo and not isinstance(echo["clue"], str):
            errors.append(f"Echo {label} clue must be a string when present")

        choices = echo.get("choices")
        if not isinstance(choices, list):
            errors.append(f"Echo {label} choices must be a JSON array")
            continue

        choice_ids: set[str] = set()
        tones: list[str] = []
        for cidx, choice in enumerate(choices):
            if not isinstance(choice, dict):
                errors.append(f"Echo {label} choice at index {cidx} must be a JSON object")
                continue

            raw_cid = choice.get("id")
            cid = raw_cid if _is_non_empty_str(raw_cid) else None
            clabel = cid if cid is not None else f"at index {cidx}"
            if cid is None:
                errors.append(f"Echo {label} choice at index {cidx} must have a non-empty string id")
            elif cid in choice_ids:
                errors.append(f"Echo {label} has duplicate choice id: {cid}")
            else:
                choice_ids.add(cid)

            tone = choice.get("tone")
            if isinstance(tone, str) and tone in VALID_TONES:
                tones.append(tone)
            else:
                errors.append(
                    f"Echo {label} choice {clabel} has invalid tone: {tone!r} "
                    "(expected comfort, confront, or silence)"
                )

            if not _is_non_empty_str(choice.get("text")):
                errors.append(f"Echo {label} choice {clabel} must have non-empty text")

            if "flags" in choice:
                flags = choice["flags"]
                if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
                    errors.append(f"Echo {label} choice {clabel} flags must be an array of strings")

            if "reply" in choice and not isinstance(choice["reply"], str):
                errors.append(f"Echo {label} choice {clabel} reply must be a string when present")

        missing_tones = [t for t in VALID_TONES if t not in tones]
        if missing_tones:
            errors.append(
                f"Echo {label} must have comfort/confront/silence choices; "
                f"missing {', '.join(missing_tones)}"
            )
        for tone in VALID_TONES:
            count = tones.count(tone)
            if count > 1:
                errors.append(
                    f"Echo {label} has {count} choices with tone '{tone}'; expected exactly one per tone"
                )

    if days:
        if 1 not in days:
            errors.append(
                "Unreachable schedule: no echo has day_index 1, but new saves start at current_day_index 1 "
                "and cannot unlock a later first day"
            )
        missing_days = [d for d in range(1, max(days) + 1) if d not in days]
        if missing_days:
            preview = ", ".join(str(d) for d in missing_days[:10])
            if len(missing_days) > 10:
                preview += ", ..."
            errors.append(
                f"Unreachable schedule: non-contiguous day_index values (missing day(s): {preview}); "
                "current_day_index advances to completed day_index + 1, so echoes after a gap stay locked_time"
            )

    return errors


def export_pack_template(pack: dict) -> str:
    return json.dumps(pack, indent=2, ensure_ascii=False)
