from __future__ import annotations

import math
from typing import Iterable

from backend.models import (
    ChartSegment,
    PowerTarget,
    RepeatGroup,
    StepItem,
    UserSettings,
    WorkoutBase,
    WorkoutItem,
    WorkoutSummary,
)


def resolve_power_watts(
    power: PowerTarget | None, settings: UserSettings
) -> tuple[int, int, int, float]:
    """Return (target_watts, low_watts, high_watts, percent_ftp) for a step."""
    ftp = settings.ftp
    tol = settings.erg_tolerance_watts

    if power is None:
        # Open/free ride step defaults to easy Z1 visual representation
        w = round(ftp * 0.50)
        return w, max(0, w - tol), w + tol, 50.0

    if power.mode == "percent_ftp":
        pct = float(power.value)
        target_w = round(ftp * pct / 100.0)
        if power.low is not None and power.high is not None:
            low_w = round(ftp * power.low / 100.0)
            high_w = round(ftp * power.high / 100.0)
        else:
            low_w = max(0, target_w - tol)
            high_w = target_w + tol
    else:
        target_w = round(power.value)
        pct = round((target_w / ftp) * 100.0, 1) if ftp > 0 else 0.0
        if power.low is not None and power.high is not None:
            low_w = round(power.low)
            high_w = round(power.high)
        else:
            low_w = max(0, target_w - tol)
            high_w = target_w + tol

    if low_w > high_w:
        low_w, high_w = high_w, low_w

    return target_w, low_w, high_w, round(pct, 1)


def coggan_zone(percent_ftp: float) -> int:
    """Return Coggan power zone 1..6 from % of FTP."""
    if percent_ftp < 56:
        return 1
    if percent_ftp < 76:
        return 2
    if percent_ftp < 91:
        return 3
    if percent_ftp < 106:
        return 4
    if percent_ftp < 121:
        return 5
    return 6


def expand_items(items: Iterable[WorkoutItem]) -> list[tuple[str, StepItem]]:
    """Flatten workout items (expanding repeat groups) into (parent_item_id, StepItem)."""
    expanded: list[tuple[str, StepItem]] = []
    for item in items:
        if isinstance(item, RepeatGroup):
            for _ in range(item.iterations):
                for step in item.steps:
                    expanded.append((item.id, step))
        else:
            expanded.append((item.id, item))
    return expanded


def compute_summary(workout: WorkoutBase, settings: UserSettings) -> WorkoutSummary:
    segments: list[ChartSegment] = []
    cursor = 0
    total_work_ws = 0.0
    fourth_power_sum = 0.0

    for parent_id, step in expand_items(workout.items):
        target_w, low_w, high_w, pct = resolve_power_watts(step.power, settings)
        dur = step.duration_seconds
        segments.append(
            ChartSegment(
                item_id=parent_id,
                step_id=step.id,
                name=step.name or step.step_type.capitalize(),
                step_type=step.step_type,
                start_seconds=cursor,
                duration_seconds=dur,
                target_watts=target_w,
                low_watts=low_w,
                high_watts=high_w,
                percent_ftp=pct,
                zone=coggan_zone(pct),
                cadence=step.cadence,
            )
        )
        cursor += dur
        total_work_ws += target_w * dur
        fourth_power_sum += (target_w ** 4) * dur

    if cursor == 0:
        return WorkoutSummary(
            total_duration_seconds=0,
            avg_watts=0,
            normalized_power=0,
            intensity_factor=0.0,
            estimated_tss=0.0,
            segments=[],
        )

    avg_watts = round(total_work_ws / cursor)
    np_watts = round(math.pow(fourth_power_sum / cursor, 0.25))
    intensity_factor = round(np_watts / settings.ftp, 2) if settings.ftp > 0 else 0.0
    tss = round((cursor * np_watts * intensity_factor) / (settings.ftp * 36.0), 1) if settings.ftp > 0 else 0.0

    return WorkoutSummary(
        total_duration_seconds=cursor,
        avg_watts=avg_watts,
        normalized_power=np_watts,
        intensity_factor=intensity_factor,
        estimated_tss=tss,
        segments=segments,
    )
