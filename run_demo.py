from __future__ import annotations

import argparse
import json
from pathlib import Path

from vaa_llm.controller import VLMInjectedLLMLightController
from vaa_llm.llmlight_local_agent import LLMLightLocalAgent
from vaa_llm.metrics import summarize, write_step_metrics
from vaa_llm.mock_env import MockGridTrafficEnv
from vaa_llm.vlm_global_perception import VLMGlobalPerception


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    env = MockGridTrafficEnv(rows=args.rows, cols=args.cols, seed=args.seed)
    controller = VLMInjectedLLMLightController(
        decision_interval_seconds=args.decision_interval,
        perception_interval_seconds=args.perception_interval,
        vlm=VLMGlobalPerception(model=args.vlm_model, use_mock=not args.use_real_llm),
        local_agent=LLMLightLocalAgent(model=args.local_model, use_mock=not args.use_real_llm),
        output_dir=output_dir,
        control_scope=args.control_scope,
    )

    rows: list[dict] = []
    guidance_log = []
    last_perception_second = None
    for step in range(args.steps):
        state = env.snapshot()
        sim_seconds = step * args.decision_interval
        decisions = controller.decide(state, sim_seconds=sim_seconds)
        guidance = controller.current_guidance()
        if last_perception_second is None or sim_seconds - last_perception_second >= args.perception_interval:
            guidance_log.append(guidance)
            last_perception_second = sim_seconds
        metrics = env.step([decision.command for decision in decisions])
        rows.append(
            {
                "step": step,
                "sim_seconds": sim_seconds,
                "total_queue": metrics["total_queue"],
                "max_intersection_queue": metrics["max_intersection_queue"],
                "anomaly_ids": ",".join(guidance.anomaly_ids),
                "corridor_ids": ",".join(guidance.corridor_ids),
                "severity": guidance.severity,
                "num_phase_commands": len(decisions),
            }
        )

    write_step_metrics(rows, output_dir / "step_metrics.csv")
    summary = summarize(rows, guidance_log, output_dir / "summary.json")
    print(json.dumps(summary, indent=2))
    print(f"Outputs written to {output_dir}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Standalone VLM-injected LLMLight demo.")
    parser.add_argument("--steps", type=int, default=16)
    parser.add_argument("--rows", type=int, default=3)
    parser.add_argument("--cols", type=int, default=4)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--decision-interval", type=float, default=30.0)
    parser.add_argument("--perception-interval", type=float, default=60.0)
    parser.add_argument("--control-scope", choices=["all", "candidates"], default="all")
    parser.add_argument("--output-dir", default="outputcode/demo_outputs")
    parser.add_argument("--use-real-llm", action="store_true")
    parser.add_argument("--vlm-model", default="gpt-5.5")
    parser.add_argument("--local-model", default="gpt-5.5")
    return parser.parse_args()


if __name__ == "__main__":
    main()
