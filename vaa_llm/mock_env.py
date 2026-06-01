from __future__ import annotations

import random
from dataclasses import dataclass, field

from .types import LocalIntersectionState, MovementState, NetworkState, PHASE_CODES, SignalCommand


@dataclass
class MockGridTrafficEnv:
    rows: int = 3
    cols: int = 4
    seed: int = 7
    anomaly_start_step: int = 4
    anomaly_core: tuple[int, int] = (1, 2)
    service_rate: float = 9.0
    arrival_rate: float = 2.2
    anomaly_extra_arrival: float = 7.0
    _step: int = 0
    _queues: dict[str, dict[str, float]] = field(default_factory=dict)
    _current_phase: dict[str, str] = field(default_factory=dict)
    _rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)
        for r in range(self.rows):
            for c in range(self.cols):
                iid = self._iid(r, c)
                self._queues[iid] = {
                    phase: self._rng.uniform(2.0, 9.0) for phase in PHASE_CODES
                }
                self._current_phase[iid] = "NTST"

    def snapshot(self) -> NetworkState:
        intersections: dict[str, LocalIntersectionState] = {}
        for r in range(self.rows):
            for c in range(self.cols):
                iid = self._iid(r, c)
                intersections[iid] = LocalIntersectionState(
                    intersection_id=iid,
                    row=r,
                    col=c,
                    current_phase=self._current_phase[iid],
                    movements={
                        phase: MovementState(queue=max(0.0, queue))
                        for phase, queue in self._queues[iid].items()
                    },
                )
        return NetworkState(step=self._step, intersections=intersections)

    def step(self, commands: list[SignalCommand]) -> dict[str, float]:
        phase_by_id = {command.intersection_id: command.phase for command in commands}
        for iid, phase in phase_by_id.items():
            if iid in self._current_phase and phase in PHASE_CODES:
                self._current_phase[iid] = phase

        core_id = self._iid(*self.anomaly_core)
        neighbor_ids = set(self._neighbors(*self.anomaly_core))

        for iid, queues in self._queues.items():
            chosen = self._current_phase[iid]
            for phase in PHASE_CODES:
                noise = self._rng.uniform(-0.4, 0.8)
                add = max(0.0, self.arrival_rate + noise)
                if self._step >= self.anomaly_start_step and iid == core_id:
                    add += self.anomaly_extra_arrival if phase in ("ETWT", "NTST") else self.anomaly_extra_arrival * 0.35
                elif self._step >= self.anomaly_start_step and iid in neighbor_ids:
                    add += self.anomaly_extra_arrival * 0.25
                queues[phase] += add
            queues[chosen] = max(0.0, queues[chosen] - self.service_rate)

        self._step += 1
        snapshot = self.snapshot()
        return {
            "step": float(self._step),
            "total_queue": snapshot.total_queue(),
            "max_intersection_queue": max(local.total_queue for local in snapshot.intersections.values()),
        }

    def _iid(self, row: int, col: int) -> str:
        return f"intersection_{row}_{col}"

    def _neighbors(self, row: int, col: int) -> list[str]:
        out = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rr, cc = row + dr, col + dc
            if 0 <= rr < self.rows and 0 <= cc < self.cols:
                out.append(self._iid(rr, cc))
        return out
