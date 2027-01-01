from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class Tone(str, Enum):
    COMFORT = "comfort"
    CONFRONT = "confront"
    SILENCE = "silence"


class UnlockMode(str, Enum):
    VISIT = "visit"
    DEDUCTION = "deduction"
    STORY = "story"


@dataclass(slots=True)
class Choice:
    id: str
    tone: Tone
    text: str
    flags: list[str] = field(default_factory=list)
    reply: str = ""


@dataclass(slots=True)
class Echo:
    id: str
    day_index: int
    act: int
    district: str
    location_id: str
    title: str
    preview: str
    full_memory: str
    standard_memory: str
    choices: list[Choice]
    clue: str = ""


@dataclass(slots=True)
class Location:
    id: str
    name: str
    lat: float
    lng: float
    radius_m: float = 40.0


@dataclass(slots=True)
class PlayerState:
    save_version: int = 1
    current_day_index: int = 1
    completed_echoes: list[str] = field(default_factory=list)
    unlocked_echoes: dict[str, UnlockMode] = field(default_factory=dict)
    tone_history: list[Tone] = field(default_factory=list)
    flags: dict[str, Any] = field(default_factory=dict)
    tokens: list[str] = field(default_factory=list)
    full_game_unlocked: bool = False
    last_completed_at: datetime | None = None
    memory_flood_unlocked: bool = False
    story_mode: bool = False

    def has_completed(self, echo_id: str) -> bool:
        return echo_id in self.completed_echoes

    def has_token(self, echo_id: str) -> bool:
        return echo_id in self.tokens
