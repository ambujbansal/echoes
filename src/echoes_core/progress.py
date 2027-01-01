from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from math import asin, cos, radians, sin, sqrt

from .models import Echo, PlayerState, Tone, UnlockMode
from .scheduler import EchoScheduler
from .tone import evaluate_ending


class ProgressError(RuntimeError):
    pass


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # Earth radius in meters
    r = 6371000.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * r * asin(sqrt(a))


class ProgressService:
    def __init__(self, scheduler: EchoScheduler | None = None, free_echo_limit: int = 15):
        self.scheduler = scheduler or EchoScheduler()
        self.free_echo_limit = free_echo_limit

    def can_access_echo(self, state: PlayerState, echo: Echo) -> bool:
        if echo.day_index <= self.free_echo_limit:
            return True
        return state.full_game_unlocked

    def is_echo_available_now(self, state: PlayerState, now: datetime) -> bool:
        # Story mode removes the daily-time wait so players can play from home/anywhere, anytime.
        if state.story_mode:
            return True
        return self.scheduler.is_available(
            now,
            state.last_completed_at,
            memory_flood_unlocked=state.memory_flood_unlocked,
        )

    def unlock_by_story(self, state: PlayerState, echo: Echo) -> None:
        """Armchair/story unlock: full mystery memory without visiting the place."""
        state.unlocked_echoes[echo.id] = UnlockMode.STORY

    def unlock_by_visit(
        self,
        state: PlayerState,
        echo: Echo,
        *,
        player_lat: float,
        player_lng: float,
        location_lat: float,
        location_lng: float,
        radius_m: float = 40.0,
    ) -> float:
        dist = haversine_m(player_lat, player_lng, location_lat, location_lng)
        if dist > radius_m:
            raise ProgressError(f"Too far from location: {dist:.1f}m > {radius_m:.1f}m")
        state.unlocked_echoes[echo.id] = UnlockMode.VISIT
        return dist

    def unlock_by_deduction(self, state: PlayerState, echo: Echo) -> None:
        state.unlocked_echoes[echo.id] = UnlockMode.DEDUCTION

    def complete_echo(self, state: PlayerState, echo: Echo, choice_tone: Tone, now: datetime) -> None:
        if not self.can_access_echo(state, echo):
            raise ProgressError("Echo is locked behind full game entitlement")
        is_story_unlock = state.unlocked_echoes.get(echo.id) == UnlockMode.STORY
        if not is_story_unlock and not self.is_echo_available_now(state, now):
            raise ProgressError("Next echo is not available yet")
        if echo.id not in state.unlocked_echoes:
            raise ProgressError("Echo must be unlocked before completion")
        if state.has_completed(echo.id):
            raise ProgressError("Echo already completed")

        state.completed_echoes.append(echo.id)
        state.tone_history.append(choice_tone)
        state.last_completed_at = now
        state.current_day_index = max(state.current_day_index, echo.day_index + 1)

        if (
            state.unlocked_echoes.get(echo.id) in (UnlockMode.VISIT, UnlockMode.STORY)
            and not state.has_token(echo.id)
        ):
            state.tokens.append(echo.id)

        # Record story flags from the chosen response so later scenes/Acts can branch on them.
        for choice in echo.choices:
            if choice.tone == choice_tone:
                for flag in choice.flags:
                    state.flags[flag] = True
                break

        # Unlock memory flood after Act III (day 45) as per GDD mitigation idea.
        if echo.day_index >= 45:
            state.memory_flood_unlocked = True

    def ending(self, state: PlayerState):
        return evaluate_ending(state.tone_history, all_tokens=len(state.tokens) >= 60)

    @staticmethod
    def to_dict(state: PlayerState) -> dict:
        data = asdict(state)
        if state.last_completed_at is not None:
            data["last_completed_at"] = state.last_completed_at.isoformat()
        data["tone_history"] = [t.value for t in state.tone_history]
        data["unlocked_echoes"] = {k: v.value for k, v in state.unlocked_echoes.items()}
        return data
