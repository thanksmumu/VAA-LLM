from __future__ import annotations

from pathlib import Path

from .types import NetworkState, PHASE_CODES


def render_network_heatmap(state: NetworkState, output_path: str | Path) -> Path:
    """Render a compact heatmap image. Pillow is the only non-stdlib dependency."""

    from PIL import Image, ImageDraw, ImageFont

    output_path = Path(output_path)
    rows = [local.row for local in state.intersections.values() if local.row is not None]
    cols = [local.col for local in state.intersections.values() if local.col is not None]
    max_row = max(rows) if rows else 0
    max_col = max(cols) if cols else len(state.intersections) - 1
    cell = 150
    margin = 36
    width = (max_col + 1) * cell + margin * 2
    height = (max_row + 1) * cell + margin * 2
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    max_queue = max((local.total_queue for local in state.intersections.values()), default=1.0)

    for local in state.intersections.values():
        row = local.row if local.row is not None else 0
        col = local.col if local.col is not None else 0
        x0 = margin + col * cell
        y0 = margin + row * cell
        ratio = local.total_queue / max(1.0, max_queue)
        color = _heat_color(ratio)
        draw.rectangle([x0, y0, x0 + cell - 10, y0 + cell - 10], fill=color, outline=(45, 45, 45), width=2)
        draw.text((x0 + 8, y0 + 8), local.intersection_id, fill=(0, 0, 0), font=font)
        draw.text((x0 + 8, y0 + 24), f"Q={local.total_queue:.1f}", fill=(0, 0, 0), font=font)
        y = y0 + 44
        for phase in PHASE_CODES:
            q = local.movement_queues().get(phase, 0.0)
            draw.text((x0 + 8, y), f"{phase}: {q:.1f}", fill=(0, 0, 0), font=font)
            y += 16
        _draw_phase_arrow(draw, x0, y0, cell, local.current_phase)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path)
    return output_path


def _heat_color(ratio: float) -> tuple[int, int, int]:
    ratio = max(0.0, min(1.0, ratio))
    red = int(255 * ratio)
    green = int(220 * (1.0 - ratio))
    blue = int(80 * (1.0 - ratio))
    return red, green, blue


def _draw_phase_arrow(draw, x0: int, y0: int, cell: int, phase: str) -> None:
    cx = x0 + cell - 45
    cy = y0 + cell - 45
    if phase in ("ETWT", "ELWL"):
        draw.line([cx - 24, cy, cx + 24, cy], fill=(0, 0, 0), width=3)
        draw.polygon([(cx + 24, cy), (cx + 14, cy - 6), (cx + 14, cy + 6)], fill=(0, 0, 0))
    else:
        draw.line([cx, cy + 24, cx, cy - 24], fill=(0, 0, 0), width=3)
        draw.polygon([(cx, cy - 24), (cx - 6, cy - 14), (cx + 6, cy - 14)], fill=(0, 0, 0))
