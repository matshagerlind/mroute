from backend.metrics import coggan_zone, compute_summary, resolve_power_watts
from backend.models import CadenceTarget, PowerTarget, RepeatGroup, StepItem, UserSettings, WorkoutCreate


def test_resolve_power_percent_ftp():
    settings = UserSettings(ftp=250, erg_tolerance_watts=3)
    target, low, high, pct = resolve_power_watts(
        PowerTarget(mode="percent_ftp", value=90), settings
    )
    assert target == 225
    assert low == 222
    assert high == 228
    assert pct == 90.0


def test_resolve_power_absolute_watts():
    settings = UserSettings(ftp=250, erg_tolerance_watts=5)
    target, low, high, pct = resolve_power_watts(
        PowerTarget(mode="watts", value=200), settings
    )
    assert target == 200
    assert low == 195
    assert high == 205
    assert pct == 80.0


def test_coggan_zones():
    assert coggan_zone(50) == 1
    assert coggan_zone(68) == 2
    assert coggan_zone(85) == 3
    assert coggan_zone(100) == 4
    assert coggan_zone(115) == 5
    assert coggan_zone(135) == 6


def test_compute_summary_with_repeats():
    settings = UserSettings(ftp=250, erg_tolerance_watts=3)
    workout = WorkoutCreate(
        name="1h FTP",
        items=[
            StepItem(
                name="Warmup",
                step_type="warmup",
                duration_seconds=600,
                power=PowerTarget(mode="percent_ftp", value=100),
            ),
            RepeatGroup(
                iterations=3,
                steps=[
                    StepItem(
                        name="Work",
                        step_type="interval",
                        duration_seconds=600,
                        power=PowerTarget(mode="percent_ftp", value=100),
                        cadence=CadenceTarget(low=85, high=95),
                    ),
                    StepItem(
                        name="Rec",
                        step_type="recovery",
                        duration_seconds=400,
                        power=PowerTarget(mode="percent_ftp", value=100),
                    ),
                ],
            ),
        ],
    )
    summary = compute_summary(workout, settings)
    # 600 + 3 * (600 + 400) = 3600s = 1h at 100% FTP -> IF=1.0, TSS=100.0
    assert summary.total_duration_seconds == 3600
    assert summary.avg_watts == 250
    assert summary.normalized_power == 250
    assert summary.intensity_factor == 1.0
    assert summary.estimated_tss == 100.0
    assert len(summary.segments) == 1 + 3 * 2
