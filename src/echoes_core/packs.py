"""Discover playable city packs for in-app city selection and story travel.

Each pack directory contains ``echoes.json`` and ``locations.json`` (validated by
:func:`echoes_core.content.validate_pack`) and may include an optional ``pack.json``
manifest with display metadata used by the fictional phone-message dispatch:

.. code-block:: json

    {
      "city": "Port Vesper",
      "title": "Salt Signal",
      "tagline": "Harbor bells, a missing ferry, and a borrowed ticket.",
      "sender": "+1 (555) 0148",
      "dispatch_message": "Unknown sender: You don't have to come in person. Close your eyes on the 9:10 ferry..."
    }
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .content import ContentError, load_city_pack, resolve_pack_dir, validate_pack

DEFAULT_DISPATCH_TEMPLATE = (
    "Unknown number: The story isn't tied to your street. Imagine arriving in {city} — "
    "every clue already travelled here with the signal. Open '{title}' whenever you want."
)


def _candidate_roots() -> list[Path]:
    here = Path(__file__).resolve().parents[2]
    roots = [
        Path.cwd() / "content" / "city-packs",
        here / "content" / "city-packs",
        Path(sys.prefix) / "share" / "echoes" / "content" / "city-packs",
    ]
    if sys.prefix != sys.base_prefix:
        roots.append(Path(sys.base_prefix) / "share" / "echoes" / "content" / "city-packs")
    return roots


def _manifest_for(path: Path) -> dict:
    meta_path = path / "pack.json"
    if not meta_path.is_file():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _entry_for(path: Path) -> dict | None:
    resolved = path.resolve()
    try:
        pack = load_city_pack(resolved)
    except ContentError:
        return None
    errors = validate_pack(pack)
    if errors:
        return None

    meta = _manifest_for(resolved)
    fallback_city = resolved.name.replace("-", " ").title()
    city = meta.get("city") if isinstance(meta.get("city"), str) and meta["city"].strip() else fallback_city
    title = meta.get("title") if isinstance(meta.get("title"), str) and meta["title"].strip() else f"{city} mysteries"
    tagline = meta.get("tagline") if isinstance(meta.get("tagline"), str) else ""
    sender = meta.get("sender") if isinstance(meta.get("sender"), str) and meta["sender"].strip() else "Unknown sender"
    dispatch = (
        meta.get("dispatch_message")
        if isinstance(meta.get("dispatch_message"), str) and meta["dispatch_message"].strip()
        else DEFAULT_DISPATCH_TEMPLATE.format(city=city, title=title)
    )
    return {
        "id": resolved.name,
        "city": city,
        "title": title,
        "tagline": tagline,
        "sender": sender,
        "dispatch_message": dispatch,
        "echo_count": len(pack["echoes"]),
        "location_count": len(pack["locations"]),
        "path": resolved.as_posix(),
    }


def discover_packs(pack_dirs: list[str | Path] | None = None) -> list[dict]:
    """Return valid, deduplicated city pack descriptors for the in-app city selector.

    Scans ``content/city-packs/*/``, ``examples/custom-pack`` (if present), any explicit
    ``--pack`` directory passed via ``pack_dirs``, and ``ECHOES_PACK`` if set.
    Never raises on malformed pack folders: invalid packs are simply omitted.
    """
    candidates: list[Path] = []
    seen: set[Path] = set()

    def add(p: Path) -> None:
        resolved = p.resolve()
        if resolved in seen:
            return
        if (resolved / "echoes.json").is_file() and (resolved / "locations.json").is_file():
            seen.add(resolved)
            candidates.append(resolved)

    for root in _candidate_roots():
        if root.is_dir():
            for child in sorted(root.iterdir()):
                if child.is_dir():
                    add(child)

    examples_dir = Path.cwd() / "examples" / "custom-pack"
    if not examples_dir.is_dir():
        examples_dir = Path(__file__).resolve().parents[2] / "examples" / "custom-pack"
    if examples_dir.is_dir():
        add(examples_dir)

    for explicit in pack_dirs or []:
        if explicit is not None:
            add(Path(explicit).expanduser())

    env_pack = os.environ.get("ECHOES_PACK")
    if env_pack:
        add(Path(env_pack).expanduser())

    # Also include the resolved default pack directory even if running outside the repo tree.
    default_dir = resolve_pack_dir(None)
    if (default_dir / "echoes.json").is_file():
        add(default_dir)

    entries: list[dict] = []
    used_ids: set[str] = set()
    for path in candidates:
        entry = _entry_for(path)
        if entry is None:
            continue
        base_id = entry["id"]
        suffix = 2
        while entry["id"] in used_ids:
            entry["id"] = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(entry["id"])
        entries.append(entry)
    return entries


def resolve_pack_ref(pack_ref: str | Path | None = None) -> Path:
    """Resolve a pack reference (directory path, pack id, or city name) to a directory.

    Examples: ``None`` (default pilot pack), ``"examples/custom-pack"``, ``"port-vesper"``,
    or ``"Port Vesper"``. Raises ``ContentError`` if nothing matches.
    """
    if pack_ref is not None:
        direct = Path(pack_ref).expanduser()
        if direct.is_dir():
            return direct.resolve()
        ref = str(pack_ref).strip().casefold()
        for entry in discover_packs([pack_ref]):
            if entry["id"].casefold() == ref or entry["city"].casefold() == ref:
                return Path(entry["path"])
        if Path(pack_ref) != Path("content/city-packs/pilot-city"):
            raise ContentError(f"Unknown city pack: {pack_ref!r}. Run `echoes packs` to list cities.")
    return resolve_pack_dir(pack_ref)
