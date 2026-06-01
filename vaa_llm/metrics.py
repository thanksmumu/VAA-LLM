from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import mean

from .types import GlobalGuidance


def write_step_metrics(rows: list[dict], output_path: str | Path) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = sorted({key for row in rows for key in row.keys()})
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict], guidance_log: list[GlobalGuidance], output_path: str | Path) -> dict:
    total_queue = [float(row["total_queue"]) for row in rows]
    max_queue = [float(row["max_intersection_queue"]) for row in rows]
    summary = {
        "steps": len(rows),
        "mean_total_queue": mean(total_queue) if total_queue else 0.0,
        "max_total_queue": max(total_queue) if total_queue else 0.0,
        "mean_max_intersection_queue": mean(max_queue) if max_queue else 0.0,
        "max_intersection_queue": max(max_queue) if max_queue else 0.0,
        "perception_calls": len(guidance_log),
        "last_anomaly_ids": guidance_log[-1].anomaly_ids if guidance_log else [],
        "last_severity": guidance_log[-1].severity if guidance_log else 0.0,
    }
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
