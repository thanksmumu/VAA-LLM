from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .llmlight_local_agent import LLMLightLocalAgent
from .renderer import render_network_heatmap
from .types import GlobalGuidance, NetworkState, PhaseDecision, SignalCommand
from .vlm_global_perception import VLMGlobalPerception


@dataclass
class VLMInjectedLLMLightController:
    """Global VLM anomaly context + local LLMLight phase control."""

    decision_interval_seconds: float = 30.0
    perception_interval_seconds: float = 60.0
    vlm: VLMGlobalPerception = field(default_factory=VLMGlobalPerception)
    local_agent: LLMLightLocalAgent = field(default_factory=LLMLightLocalAgent)
    output_dir: Path = Path("demo_outputs")
    control_scope: str = "all"
    _last_guidance: GlobalGuidance = field(default_factory=GlobalGuidance)
    _last_perception_second: float = -1e9

    def decide(self, state: NetworkState, sim_seconds: float) -> list[PhaseDecision]:
        if self._should_refresh_perception(sim_seconds):
            self.output_dir.mkdir(parents=True, exist_ok=True)
            image_path = self.output_dir / f"heatmap_step_{state.step:04d}.png"
            render_network_heatmap(state, image_path)
            self._last_guidance = self.vlm.perceive(state, image_path=image_path)
            self._last_perception_second = sim_seconds

        target_ids = self._target_intersections(state)
        decisions: list[PhaseDecision] = []
        for iid in target_ids:
            local = state.intersections[iid]
            context = self._last_guidance.context_for(iid)
            decisions.append(
                self.local_agent.choose_phase(
                    local_state=local,
                    global_context=context,
                    duration_seconds=self.decision_interval_seconds,
                )
            )
        return decisions

    def current_guidance(self) -> GlobalGuidance:
        return self._last_guidance

    def commands(self, state: NetworkState, sim_seconds: float) -> list[SignalCommand]:
        return [decision.command for decision in self.decide(state, sim_seconds)]

    def _should_refresh_perception(self, sim_seconds: float) -> bool:
        return sim_seconds - self._last_perception_second >= self.perception_interval_seconds

    def _target_intersections(self, state: NetworkState) -> list[str]:
        if self.control_scope == "candidates":
            candidates = list(dict.fromkeys(self._last_guidance.anomaly_ids + self._last_guidance.corridor_ids))
            return [iid for iid in candidates if iid in state.intersections]
        return list(state.intersections.keys())
