from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .llm_client import OpenAICompatibleClient
from .types import GlobalGuidance, NetworkState


GLOBAL_SYSTEM_PROMPT = """You are a traffic network anomaly perception module.
You inspect a road-network heatmap and the structured intersection state.
Return only valid JSON. Do not choose green duration.
"""


GLOBAL_USER_PROMPT = """Task:
1. Detect abnormal queue concentration in the current network.
2. Identify the anomaly core intersections and the affected corridor intersections.
3. Provide short local reasons that can be injected into LLMLight local phase agents.

Return JSON with this schema:
{
  "anomaly_ids": ["intersection_id"],
  "corridor_ids": ["intersection_id"],
  "severity": 0.0,
  "summary": "one sentence",
  "reason_by_intersection": {"intersection_id": "short reason"}
}

Constraints:
- severity is in [0, 1].
- anomaly_ids should be the smallest set of intersections that explain the abnormal accumulation.
- corridor_ids may include upstream/downstream neighbors affected by the abnormal pattern.
- Do not output green duration.
"""


@dataclass
class VLMGlobalPerception:
    model: str = "gpt-5.5"
    client: OpenAICompatibleClient | None = None
    use_mock: bool = True

    def perceive(self, state: NetworkState, image_path: str | Path | None = None) -> GlobalGuidance:
        if self.use_mock:
            return heuristic_global_guidance(state)
        if self.client is None:
            self.client = OpenAICompatibleClient()
        response = self.client.chat(
            model=self.model,
            system=GLOBAL_SYSTEM_PROMPT,
            user_text=f"{GLOBAL_USER_PROMPT}\n\nStructured state:\n{_state_json(state)}",
            image_path=image_path,
            temperature=0.0,
        )
        return parse_global_guidance(response.text)


def heuristic_global_guidance(state: NetworkState, top_k: int = 2) -> GlobalGuidance:
    ranked = sorted(state.intersections.values(), key=lambda item: item.total_queue, reverse=True)
    if not ranked:
        return GlobalGuidance(summary="empty network state")
    max_queue = ranked[0].total_queue
    avg_queue = state.total_queue() / max(1, len(ranked))
    threshold = max(avg_queue * 1.45, avg_queue + 5.0)
    anomaly = [item.intersection_id for item in ranked[:top_k] if item.total_queue >= threshold]
    if not anomaly and max_queue > avg_queue * 1.2:
        anomaly = [ranked[0].intersection_id]
    anomaly_set = set(anomaly)
    corridor = []
    for item in ranked:
        if item.intersection_id in anomaly_set:
            continue
        if item.total_queue >= avg_queue * 1.05:
            corridor.append(item.intersection_id)
        if len(corridor) >= 4:
            break
    severity = 0.0 if avg_queue <= 0 else min(1.0, max(0.0, (max_queue - avg_queue) / max_queue))
    reasons = {
        item.intersection_id: f"total queue {item.total_queue:.1f}, above network average {avg_queue:.1f}"
        for item in ranked
        if item.intersection_id in anomaly_set or item.intersection_id in corridor
    }
    summary = f"largest queue is {max_queue:.1f}; network average queue is {avg_queue:.1f}"
    return GlobalGuidance(
        anomaly_ids=anomaly,
        corridor_ids=corridor,
        severity=severity,
        summary=summary,
        reason_by_intersection=reasons,
    )


def parse_global_guidance(text: str) -> GlobalGuidance:
    payload = _extract_json_object(text)
    return GlobalGuidance(
        anomaly_ids=[str(x) for x in payload.get("anomaly_ids", [])],
        corridor_ids=[str(x) for x in payload.get("corridor_ids", [])],
        severity=max(0.0, min(1.0, float(payload.get("severity", 0.0)))),
        summary=str(payload.get("summary", "")),
        reason_by_intersection={
            str(k): str(v) for k, v in dict(payload.get("reason_by_intersection", {})).items()
        },
    )


def _extract_json_object(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError(f"No JSON object found in model response: {text[:200]}")
        return json.loads(match.group(0))


def _state_json(state: NetworkState) -> str:
    data = {
        "step": state.step,
        "intersections": {
            iid: {
                "row": local.row,
                "col": local.col,
                "current_phase": local.current_phase,
                "movement_queues": local.movement_queues(),
                "total_queue": local.total_queue,
            }
            for iid, local in state.intersections.items()
        },
    }
    return json.dumps(data, ensure_ascii=True, indent=2)
