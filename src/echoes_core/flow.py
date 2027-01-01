"""Guided play-flow helpers shared by the local HTTP server and the CLI.

The flow lets a player finish an entire city from home without touching GPS:
open next signal (Story unlock when locked) -> read memory + clue -> reply with a
tone -> receive the phone's reply and advance -> reach the city's ending.
"""

from __future__ import annotations

from .models import Echo, Tone, UnlockMode
from .session import GameSession

TONE_LABELS = {
    "comfort": "Comfort",
    "confront": "Confront",
    "silence": "Silence",
}

# Human-readable labels for narrative flags set by choices in bundled packs.
# Unknown flags from custom packs fall back to a title-cased label.
FLAG_LABELS = {
    "act1_soft": "You answered Mara gently at the clock",
    "act1_probe": "You pressed Mara for names at the clock",
    "act1_withhold": "You kept quiet and let Mara keep talking",
    "tomas_mentioned": "Tomas is connected to the cinema ticket",
    "note_for_tomas": "Mara hid a note under the bridge for Tomas",
    "two_tickets": "Mara bought two tickets off Old Harbor",
    "act1_complete_care": "You promised to follow Mara's map key with care",
    "act1_complete_truth": "You promised to uncover what happened to Mara",
    "act1_complete_silence": "You chose to keep Mara's secret to yourself",
    "pv_soft": "You told the voice it doesn't have to board the ferry",
    "pv_probe": "You asked why the ferry left without running lights",
    "pv_withhold": "You kept the harbor line open in silence",
    "pv_signal_noted": "The lighthouse is signaling inland to the arcade",
    "pv_mara_initials": "Initials M.R. appeared on the arcade high-score table",
    "af_soft": "You told the station voice it doesn't have to board alone",
    "af_probe": "You questioned what 'home' means on the departure board",
    "af_withhold": "You listened as the split-flap boards fell silent",
    "af_moon_key": "A brass key stamped with a crescent moon turned up",
    "af_key_for_finder": "The photo note says the key was left for the phone's finder",
    "af_waving_window": "Someone waved from the last lit window of the old train",
}


def label_for_flag(flag: str) -> str:
    if flag in FLAG_LABELS:
        return FLAG_LABELS[flag]
    words = flag.replace("_", " ").strip()
    return words[:1].upper() + words[1:] if words else flag


def default_reply(tone: str) -> str:
    """Fallback phone reaction for custom packs without explicit choice `reply` text."""
    return {
        "comfort": "The line softens. For a moment, you can hear someone breathing on the other end.",
        "confront": "Static crackles through the speaker, sharp and sudden, then settles again.",
        "silence": "Neither of you speaks. Somewhere far away, the city keeps moving.",
    }.get(tone, "The line goes quiet for a moment.")


def tone_for_echo(session: GameSession, echo_id: str) -> str | None:
    completed = session.state.completed_echoes
    if echo_id not in completed:
        return None
    idx = completed.index(echo_id)
    if idx < len(session.state.tone_history):
        return session.state.tone_history[idx].value
    return None


def is_full_memory(unlocked_mode: str | None) -> bool:
    return unlocked_mode in (UnlockMode.VISIT.value, UnlockMode.STORY.value)


def describe_echo(session: GameSession, echo: Echo) -> dict:
    loc = session.get_location_for_echo(echo)
    mode = session.state.unlocked_echoes.get(echo.id)
    mode_value = mode.value if mode is not None else None
    full = is_full_memory(mode_value)
    memory = (
        echo.full_memory if full
        else echo.standard_memory if mode_value == UnlockMode.DEDUCTION.value
        else echo.preview
    )
    return {
        "id": echo.id,
        "day_index": echo.day_index,
        "act": echo.act,
        "district": echo.district,
        "title": echo.title,
        "preview": echo.preview,
        "memory": memory,
        "full_memory": echo.full_memory,
        "standard_memory": echo.standard_memory,
        "full_unlocked": full,
        "clue": echo.clue if full else "",
        "unlocked_mode": mode_value,
        "completed": session.state.has_completed(echo.id),
        "tone": tone_for_echo(session, echo.id),
        "location": {
            "id": loc.id,
            "name": loc.name,
            "lat": loc.lat,
            "lng": loc.lng,
            "radius_m": loc.radius_m,
        },
        "choices": [
            {"id": c.id, "tone": c.tone.value, "text": c.text, "reply": c.reply or default_reply(c.tone.value)}
            for c in echo.choices
        ],
    }


def open_for_play(session: GameSession, echo_id: str | None = None) -> Echo | None:
    """Open an echo for immediate play, Story-unlocking it if it isn't unlocked yet.

    When ``echo_id`` is omitted, returns the next unfinished echo (or ``None`` if the
    city is complete). Never touches GPS and never blocks on the 24-hour cooldown.
    """
    if echo_id is None:
        echo = session.next_echo()
        if echo is None:
            return None
    else:
        echo = session.get_echo(echo_id)

    if not session.state.has_completed(echo.id) and echo.id not in session.state.unlocked_echoes:
        session.unlock_story(echo.id)
    return echo


def progress_snapshot(session: GameSession) -> dict:
    ending = session.ending_summary()
    return {
        "completed": len(session.state.completed_echoes),
        "total": len(session.echoes),
        "tokens": len(session.state.tokens),
        "ending": ending.ending_id,
        "ending_summary": ending.summary,
    }


def clue_log(session: GameSession) -> list[dict]:
    items = []
    for echo in session.echoes:
        mode = session.state.unlocked_echoes.get(echo.id)
        full = is_full_memory(mode.value if mode else None)
        items.append({
            "echo_id": echo.id,
            "day_index": echo.day_index,
            "title": echo.title,
            "completed": session.state.has_completed(echo.id),
            "tone": tone_for_echo(session, echo.id),
            "clue": echo.clue if full else None,
        })
    return items


def flag_items(session: GameSession) -> list[dict]:
    return [
        {"id": flag, "label": label_for_flag(flag)}
        for flag, enabled in session.state.flags.items()
        if enabled
    ]
