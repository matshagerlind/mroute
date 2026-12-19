from __future__ import annotations

from backend.models import CadenceTarget, PowerTarget, RepeatGroup, StepItem, WorkoutCreate


def get_preset_templates() -> list[dict]:
    """Return built-in cycling workout templates."""
    templates: list[tuple[str, str, WorkoutCreate]] = [
        (
            "sweet-spot-3x10",
            "Sweet Spot",
            WorkoutCreate(
                name="Sweet Spot 3×10m",
                description="Classic aerobic efficiency builder: 3×10 min at 90% FTP with 5 min recoveries.",
                items=[
                    StepItem(
                        id="ss-wu",
                        name="Warm Up",
                        step_type="warmup",
                        duration_seconds=600,
                        power=PowerTarget(mode="percent_ftp", value=58),
                        cadence=CadenceTarget(low=85, high=95),
                    ),
                    RepeatGroup(
                        id="ss-rep",
                        iterations=3,
                        steps=[
                            StepItem(
                                id="ss-work",
                                name="Sweet Spot",
                                step_type="interval",
                                duration_seconds=600,
                                power=PowerTarget(mode="percent_ftp", value=90),
                                cadence=CadenceTarget(low=85, high=95),
                            ),
                            StepItem(
                                id="ss-rec",
                                name="Recovery",
                                step_type="recovery",
                                duration_seconds=300,
                                power=PowerTarget(mode="percent_ftp", value=55),
                            ),
                        ],
                    ),
                    StepItem(
                        id="ss-cd",
                        name="Cool Down",
                        step_type="cooldown",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=50),
                    ),
                ],
            ),
        ),
        (
            "vo2-5x3",
            "VO2 Max",
            WorkoutCreate(
                name="VO2 Max 5×3m",
                description="High-intensity aerobic ceiling intervals at 115% FTP with high cadence.",
                items=[
                    StepItem(
                        id="vo2-wu",
                        name="Warm Up",
                        step_type="warmup",
                        duration_seconds=600,
                        power=PowerTarget(mode="percent_ftp", value=60),
                    ),
                    RepeatGroup(
                        id="vo2-rep",
                        iterations=5,
                        steps=[
                            StepItem(
                                id="vo2-work",
                                name="VO2 Interval",
                                step_type="interval",
                                duration_seconds=180,
                                power=PowerTarget(mode="percent_ftp", value=115),
                                cadence=CadenceTarget(low=95, high=105),
                            ),
                            StepItem(
                                id="vo2-rec",
                                name="Easy Spin",
                                step_type="recovery",
                                duration_seconds=180,
                                power=PowerTarget(mode="percent_ftp", value=50),
                            ),
                        ],
                    ),
                    StepItem(
                        id="vo2-cd",
                        name="Cool Down",
                        step_type="cooldown",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=48),
                    ),
                ],
            ),
        ),
        (
            "threshold-2x15",
            "Threshold",
            WorkoutCreate(
                name="FTP Threshold 2×15m",
                description="Sustained threshold blocks right at 100% FTP.",
                items=[
                    StepItem(
                        id="th-wu",
                        name="Warm Up",
                        step_type="warmup",
                        duration_seconds=600,
                        power=PowerTarget(mode="percent_ftp", value=60),
                    ),
                    RepeatGroup(
                        id="th-rep",
                        iterations=2,
                        steps=[
                            StepItem(
                                id="th-work",
                                name="Threshold",
                                step_type="interval",
                                duration_seconds=900,
                                power=PowerTarget(mode="percent_ftp", value=100),
                                cadence=CadenceTarget(low=85, high=95),
                            ),
                            StepItem(
                                id="th-rec",
                                name="Recovery",
                                step_type="recovery",
                                duration_seconds=300,
                                power=PowerTarget(mode="percent_ftp", value=55),
                            ),
                        ],
                    ),
                    StepItem(
                        id="th-cd",
                        name="Cool Down",
                        step_type="cooldown",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=50),
                    ),
                ],
            ),
        ),
        (
            "z2-endurance-60",
            "Endurance",
            WorkoutCreate(
                name="Zone 2 Endurance 60m",
                description="Steady aerobic base ride at 68% FTP.",
                items=[
                    StepItem(
                        id="z2-wu",
                        name="Warm Up",
                        step_type="warmup",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=55),
                    ),
                    StepItem(
                        id="z2-main",
                        name="Steady Z2",
                        step_type="interval",
                        duration_seconds=3000,
                        power=PowerTarget(mode="percent_ftp", value=68),
                        cadence=CadenceTarget(low=85, high=95),
                    ),
                    StepItem(
                        id="z2-cd",
                        name="Cool Down",
                        step_type="cooldown",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=50),
                    ),
                ],
            ),
        ),
        (
            "audiobook-cruise-45",
            "Endurance",
            WorkoutCreate(
                name="Audiobook Cruise 45m",
                description="Smooth, low-distraction Zone 2 ride with few transitions and relaxed cadence—ideal for staying absorbed in an audiobook.",
                items=[
                    StepItem(
                        id="ab-wu",
                        name="Easy Warm Up",
                        step_type="warmup",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=55),
                        cadence=CadenceTarget(low=80, high=90),
                    ),
                    StepItem(
                        id="ab-z2-1",
                        name="Steady Z2 Cruise",
                        step_type="interval",
                        duration_seconds=900,
                        power=PowerTarget(mode="percent_ftp", value=65),
                        cadence=CadenceTarget(low=82, high=92),
                    ),
                    StepItem(
                        id="ab-z2-2",
                        name="Mid-Ride Z2 Flow",
                        step_type="interval",
                        duration_seconds=900,
                        power=PowerTarget(mode="percent_ftp", value=70),
                        cadence=CadenceTarget(low=82, high=92),
                    ),
                    StepItem(
                        id="ab-z2-3",
                        name="Easy Z2 Settle",
                        step_type="interval",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=63),
                        cadence=CadenceTarget(low=80, high=90),
                    ),
                    StepItem(
                        id="ab-cd",
                        name="Cool Down",
                        step_type="cooldown",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=50),
                    ),
                ],
            ),
        ),
        (
            "over-unders-3x9",
            "Over-Unders",
            WorkoutCreate(
                name="Over-Unders 3×9m",
                description="Alternating 2 min under (95%) and 1 min over (105%) threshold to build lactate clearance.",
                items=[
                    StepItem(
                        id="ou-wu",
                        name="Warm Up",
                        step_type="warmup",
                        duration_seconds=600,
                        power=PowerTarget(mode="percent_ftp", value=58),
                    ),
                    RepeatGroup(
                        id="ou-set1",
                        iterations=3,
                        steps=[
                            StepItem(
                                id="ou-under1",
                                name="Under",
                                step_type="interval",
                                duration_seconds=120,
                                power=PowerTarget(mode="percent_ftp", value=95),
                            ),
                            StepItem(
                                id="ou-over1",
                                name="Over",
                                step_type="interval",
                                duration_seconds=60,
                                power=PowerTarget(mode="percent_ftp", value=105),
                            ),
                        ],
                    ),
                    StepItem(
                        id="ou-rec1",
                        name="Recovery",
                        step_type="recovery",
                        duration_seconds=240,
                        power=PowerTarget(mode="percent_ftp", value=55),
                    ),
                    RepeatGroup(
                        id="ou-set2",
                        iterations=3,
                        steps=[
                            StepItem(
                                id="ou-under2",
                                name="Under",
                                step_type="interval",
                                duration_seconds=120,
                                power=PowerTarget(mode="percent_ftp", value=95),
                            ),
                            StepItem(
                                id="ou-over2",
                                name="Over",
                                step_type="interval",
                                duration_seconds=60,
                                power=PowerTarget(mode="percent_ftp", value=105),
                            ),
                        ],
                    ),
                    StepItem(
                        id="ou-cd",
                        name="Cool Down",
                        step_type="cooldown",
                        duration_seconds=300,
                        power=PowerTarget(mode="percent_ftp", value=50),
                    ),
                ],
            ),
        ),
    ]

    return [
        {"template_id": tid, "category": cat, "workout": w.model_dump()}
        for tid, cat, w in templates
    ]
