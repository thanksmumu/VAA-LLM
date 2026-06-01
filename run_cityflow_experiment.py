from __future__ import annotations

import argparse
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

from vaa_llm.controller import VLMInjectedLLMLightController
from vaa_llm.llmlight_local_agent import LLMLightLocalAgent
from vaa_llm.types import LocalIntersectionState, MovementState, NetworkState
from vaa_llm.vlm_global_perception import VLMGlobalPerception


def main() -> None:
    args = parse_args()
    if load_dotenv is not None:
        load_dotenv(args.env_file)

    controller = VLMInjectedLLMLightController(
        decision_interval_seconds=args.decision_interval,
        perception_interval_seconds=args.perception_interval,
        vlm=VLMGlobalPerception(model=os.getenv("VLM_MODEL", args.vlm_model), use_mock=not args.use_real_llm),
        local_agent=LLMLightLocalAgent(
            model=os.getenv("LOCAL_LLM_MODEL", args.local_model),
            use_mock=not args.use_real_llm,
        ),
        output_dir=Path(args.output_dir),
        control_scope=args.control_scope,
    )

    raise SystemExit(
        "CityFlow adapter template loaded. Implement build_network_state(engine, roadnet) "
        "and apply_commands(engine, commands) for your public benchmark files, then call "
        "controller.commands(state, sim_seconds)."
    )


def build_network_state(step: int, raw_intersections: list[dict]) -> NetworkState:
    """Convert public benchmark observations into the method's simulator-neutral state.

    Expected item example:
    {
      "id": "intersection_1_2",
      "row": 1,
      "col": 2,
      "current_phase": "NTST",
      "movement_queues": {"ETWT": 12, "NTST": 35, "ELWL": 4, "NLSL": 6}
    }
    """

    intersections = {}
    for item in raw_intersections:
        intersections[item["id"]] = LocalIntersectionState(
            intersection_id=item["id"],
            row=item.get("row"),
            col=item.get("col"),
            current_phase=item.get("current_phase", "NTST"),
            movements={
                phase: MovementState(queue=float(queue))
                for phase, queue in item.get("movement_queues", {}).items()
            },
        )
    return NetworkState(step=step, intersections=intersections)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Template entry for public CityFlow-style experiments.")
    parser.add_argument("--config", required=False, help="Path to public simulator config.")
    parser.add_argument("--output-dir", default="outputcode/cityflow_outputs")
    parser.add_argument("--decision-interval", type=float, default=30.0)
    parser.add_argument("--perception-interval", type=float, default=60.0)
    parser.add_argument("--control-scope", choices=["all", "candidates"], default="all")
    parser.add_argument("--use-real-llm", action="store_true")
    parser.add_argument("--vlm-model", default="gpt-5.5")
    parser.add_argument("--local-model", default="gpt-5.5")
    parser.add_argument("--env-file", default="outputcode/.env")
    return parser.parse_args()


if __name__ == "__main__":
    main()
