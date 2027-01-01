from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import PlayerState, Tone, UnlockMode

SAVE_VERSION = 1


class SaveError(ValueError):
    pass


def _dt_to_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _dt_from_iso(value: str | None) -> datetime | None:
    if value is None:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def state_to_dict(state: PlayerState) -> dict[str, Any]:
    return {
        "save_version": state.save_version,
        "current_day_index": state.current_day_index,
        "completed_echoes": list(state.completed_echoes),
        "unlocked_echoes": {k: v.value for k, v in state.unlocked_echoes.items()},
        "tone_history": [t.value for t in state.tone_history],
        "flags": dict(state.flags),
        "tokens": list(state.tokens),
        "full_game_unlocked": state.full_game_unlocked,
        "last_completed_at": _dt_to_iso(state.last_completed_at),
        "memory_flood_unlocked": state.memory_flood_unlocked,
        "story_mode": state.story_mode,
    }


def state_from_dict(data: dict[str, Any]) -> PlayerState:
    version = int(data.get("save_version", 1))
    if version != SAVE_VERSION:
        data = migrate_save(data, version)
    return PlayerState(
        save_version=SAVE_VERSION,
        current_day_index=int(data.get("current_day_index", 1)),
        completed_echoes=list(data.get("completed_echoes", [])),
        unlocked_echoes={k: UnlockMode(v) for k, v in dict(data.get("unlocked_echoes", {})).items()},
        tone_history=[Tone(t) for t in data.get("tone_history", [])],
        flags=dict(data.get("flags", {})),
        tokens=list(data.get("tokens", [])),
        full_game_unlocked=bool(data.get("full_game_unlocked", False)),
        last_completed_at=_dt_from_iso(data.get("last_completed_at")),
        memory_flood_unlocked=bool(data.get("memory_flood_unlocked", False)),
        story_mode=bool(data.get("story_mode", False)),
    )


def migrate_save(data: dict[str, Any], from_version: int) -> dict[str, Any]:
    # Placeholder migration chain. Add migrations as schema evolves.
    if from_version > SAVE_VERSION:
        raise SaveError(f"Save version {from_version} is newer than supported {SAVE_VERSION}")
    migrated = dict(data)
    migrated["save_version"] = SAVE_VERSION
    return migrated


def save_state(state: PlayerState, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(state_to_dict(state), indent=2, ensure_ascii=False)
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)  # atomic on same filesystem
    return path


def load_state(path: str | Path) -> PlayerState:
    path = Path(path)
    if not path.exists():
        return PlayerState()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SaveError(f"Invalid save file: {e}") from e
    if not isinstance(data, dict):
        raise SaveError("Save file must be a JSON object")
    return state_from_dict(data)
