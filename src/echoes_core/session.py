from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .content import parse_echoes, parse_locations
from .models import Echo, Location, PlayerState, Tone
from .progress import ProgressError, ProgressService


@dataclass(slots=True)
class EchoView:
    echo: Echo
    status: str  # locked_time | locked_paywall | available | unlocked | completed
    can_visit_unlock: bool
    can_deduction_unlock: bool


class GameSession:
    """Small orchestration layer used by CLI/UI prototypes."""

    def __init__(self, pack: dict, state: PlayerState | None = None, service: ProgressService | None = None):
        errors = []
        self.locations: dict[str, Location] = parse_locations(pack.get("locations", []))
        self.echoes: list[Echo] = parse_echoes(pack.get("echoes", []))
        self.echoes_by_id = {e.id: e for e in self.echoes}
        self.state = state or PlayerState()
        self.service = service or ProgressService()

    def get_echo(self, echo_id: str) -> Echo:
        try:
            return self.echoes_by_id[echo_id]
        except KeyError as e:
            raise ProgressError(f"Unknown echo: {echo_id}") from e

    def get_location_for_echo(self, echo: Echo) -> Location:
        return self.locations[echo.location_id]

    def list_echo_views(self, now: datetime) -> list[EchoView]:
        views: list[EchoView] = []
        for echo in self.echoes:
            if self.state.has_completed(echo.id):
                status = "completed"
            elif echo.id in self.state.unlocked_echoes:
                status = "unlocked"
            elif not self.service.can_access_echo(self.state, echo):
                status = "locked_paywall"
            elif self.state.story_mode:
                # Story mode: no location and no daily-time lock.
                status = "available"
            else:
                is_next = echo.day_index == self.state.current_day_index
                is_future = echo.day_index > self.state.current_day_index
                time_available = self.service.is_echo_available_now(self.state, now)
                if is_future and not self.state.memory_flood_unlocked:
                    status = "locked_time"
                elif is_next and not time_available:
                    status = "locked_time"
                else:
                    status = "available"
            views.append(
                EchoView(
                    echo=echo,
                    status=status,
                    can_visit_unlock=status in {"available", "unlocked"},
                    can_deduction_unlock=status in {"available", "unlocked"},
                )
            )
        return views

    def next_echo(self) -> Echo | None:
        for echo in self.echoes:
            if not self.state.has_completed(echo.id):
                return echo
        return None

    def unlock_visit(self, echo_id: str, *, player_lat: float, player_lng: float) -> float:
        echo = self.get_echo(echo_id)
        if not self.service.can_access_echo(self.state, echo):
            raise ProgressError("Echo is locked behind full game entitlement")
        loc = self.get_location_for_echo(echo)
        return self.service.unlock_by_visit(
            self.state,
            echo,
            player_lat=player_lat,
            player_lng=player_lng,
            location_lat=loc.lat,
            location_lng=loc.lng,
            radius_m=loc.radius_m,
        )

    def unlock_deduction(self, echo_id: str) -> None:
        echo = self.get_echo(echo_id)
        if not self.service.can_access_echo(self.state, echo):
            raise ProgressError("Echo is locked behind full game entitlement")
        self.service.unlock_by_deduction(self.state, echo)

    def unlock_story(self, echo_id: str) -> None:
        """Unlock full memory by story/imagined journey without visiting the location."""
        echo = self.get_echo(echo_id)
        if not self.service.can_access_echo(self.state, echo):
            raise ProgressError("Echo is locked behind full game entitlement")
        self.service.unlock_by_story(self.state, echo)

    def set_story_mode(self, enabled: bool) -> None:
        self.state.story_mode = bool(enabled)

    def respond(self, echo_id: str, tone: Tone | str, now: datetime) -> None:
        echo = self.get_echo(echo_id)
        tone = Tone(tone)
        # Ensure the chosen tone is one of the echo's choices (data-driven guard).
        allowed = {c.tone for c in echo.choices}
        if tone not in allowed:
            raise ProgressError(f"Tone {tone} not valid for echo {echo_id}")
        self.service.complete_echo(self.state, echo, tone, now)

    def ending_summary(self):
        return self.service.ending(self.state)
