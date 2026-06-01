from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


PHASE_CODES = ("ETWT", "NTST", "ELWL", "NLSL")


@dataclass(frozen=True)
class MovementState:
    """Queue state for one protected movement group."""

    queue: float
    wait: float = 0.0
    speed: float = 0.0


@dataclass(frozen=True)
class LocalIntersectionState:
    """Local traffic state exposed to the LLMLight-style phase agent."""

    intersection_id: str
    row: int | None = None
    col: int | None = None
    current_phase: str = "NTST"
    movements: dict[str, MovementState] = field(default_factory=dict)

    @property
    def total_queue(self) -> float:
        return sum(move.queue for move in self.movements.values())

    def movement_queues(self) -> dict[str, float]:
        return {phase: self.movements.get(phase, MovementState(0.0)).queue for phase in PHASE_CODES}


@dataclass(frozen=True)
class NetworkState:
    """Snapshot used by global perception and local control."""

    step: int
    intersections: dict[str, LocalIntersectionState]

    def total_queue(self) -> float:
        return sum(state.total_queue for state in self.intersections.values())


@dataclass(frozen=True)
class GlobalGuidance:
    """Vision-derived global context injected into local LLMLight agents."""

    anomaly_ids: list[str] = field(default_factory=list)
    corridor_ids: list[str] = field(default_factory=list)
    severity: float = 0.0
    summary: str = ""
    reason_by_intersection: dict[str, str] = field(default_factory=dict)

    def context_for(self, intersection_id: str) -> str:
        tags: list[str] = []
        if intersection_id in self.anomaly_ids:
            tags.append("ANOMALY_CORE")
        if intersection_id in self.corridor_ids:
            tags.append("CONGESTED_CORRIDOR")
        reason = self.reason_by_intersection.get(intersection_id, "")
        pieces = []
        if tags:
            pieces.append(f"global tags: {', '.join(tags)}")
        if self.summary:
            pieces.append(f"network summary: {self.summary}")
        if reason:
            pieces.append(f"local global-context reason: {reason}")
        if not pieces:
            pieces.append("global tags: NORMAL")
        pieces.append("Use this context only to choose the next phase; green duration is fixed by the controller.")
        return " | ".join(pieces)


@dataclass(frozen=True)
class SignalCommand:
    intersection_id: str
    phase: str
    duration_seconds: float


@dataclass(frozen=True)
class LLMUsage:
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PhaseDecision:
    command: SignalCommand
    source: str
    raw_response: str = ""
    usage: LLMUsage | None = None
