from __future__ import annotations

import re
from dataclasses import dataclass

from .llm_client import OpenAICompatibleClient
from .types import LocalIntersectionState, PHASE_CODES, PhaseDecision, SignalCommand


LOCAL_SYSTEM_PROMPT = """You are an LLMLight-style local traffic signal controller.
Choose exactly one next phase for the current intersection.
Return the phase inside <signal>...</signal>.
"""


@dataclass
class LLMLightLocalAgent:
    model: str = "gpt-5.5"
    client: OpenAICompatibleClient | None = None
    use_mock: bool = True

    def choose_phase(
        self,
        local_state: LocalIntersectionState,
        global_context: str,
        duration_seconds: float,
    ) -> PhaseDecision:
        if self.use_mock:
            phase = heuristic_phase_choice(local_state)
            return PhaseDecision(
                command=SignalCommand(local_state.intersection_id, phase, duration_seconds),
                source="mock-llmlight",
            )
        if self.client is None:
            self.client = OpenAICompatibleClient()
        response = self.client.chat(
            model=self.model,
            system=LOCAL_SYSTEM_PROMPT,
            user_text=_build_prompt(local_state, global_context),
            temperature=0.0,
        )
        phase = parse_phase(response.text)
        return PhaseDecision(
            command=SignalCommand(local_state.intersection_id, phase, duration_seconds),
            source="llm",
            raw_response=response.text,
        )


def heuristic_phase_choice(local_state: LocalIntersectionState) -> str:
    queues = local_state.movement_queues()
    return max(PHASE_CODES, key=lambda phase: queues.get(phase, 0.0))


def parse_phase(text: str) -> str:
    match = re.search(r"<signal>\s*([A-Za-z0-9_]+)\s*</signal>", text)
    candidate = match.group(1).upper() if match else text.strip().upper()
    if candidate not in PHASE_CODES:
        raise ValueError(f"Invalid phase {candidate!r}; expected one of {PHASE_CODES}.")
    return candidate


def _build_prompt(local_state: LocalIntersectionState, global_context: str) -> str:
    queues = local_state.movement_queues()
    return f"""Intersection: {local_state.intersection_id}
Current phase: {local_state.current_phase}
Allowed phases:
- ETWT: east-west through
- NTST: north-south through
- ELWL: east-left/west-left
- NLSL: north-left/south-left

Local movement queues:
{queues}

Injected global visual context:
{global_context}

Choose the next phase only. Do not choose green duration.
Output format: <signal>PHASE_CODE</signal>
"""
