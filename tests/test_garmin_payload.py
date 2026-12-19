from backend.garmin_service import build_garmin_workout_payload
from backend.models import CadenceTarget, PowerTarget, RepeatGroup, StepItem, UserSettings, Workout


def test_garmin_payload_structure():
    settings = UserSettings(ftp=250, erg_tolerance_watts=3)
    workout = Workout(
        name="Sweet Spot Test",
        description="ERG mode test",
        items=[
            StepItem(
                name="Warm Up",
                step_type="warmup",
                duration_seconds=600,
                power=PowerTarget(mode="percent_ftp", value=60),
            ),
            RepeatGroup(
                iterations=3,
                steps=[
                    StepItem(
                        name="Sweet Spot",
                        step_type="interval",
                        duration_seconds=600,
                        power=PowerTarget(mode="percent_ftp", value=90),
                        cadence=CadenceTarget(low=85, high=95),
                    ),
                    StepItem(
                        name="Recovery",
                        step_type="recovery",
                        duration_seconds=300,
                        power=PowerTarget(mode="watts", value=140),
                    ),
                ],
            ),
        ],
    )

    payload = build_garmin_workout_payload(workout, settings)
    assert payload["workoutName"] == "Sweet Spot Test"
    assert payload["sportType"]["sportTypeKey"] == "cycling"
    assert payload["sportType"]["sportTypeId"] == 2

    steps = payload["workoutSegments"][0]["workoutSteps"]
    assert len(steps) == 2

    wu = steps[0]
    assert wu["type"] == "ExecutableStepDTO"
    assert wu["stepType"]["stepTypeKey"] == "warmup"
    assert wu["endConditionValue"] == 600.0
    assert wu["targetType"]["workoutTargetTypeKey"] == "power.zone"
    # 60% of 250 = 150W -> 147..153W
    assert wu["targetValueOne"] == 147.0
    assert wu["targetValueTwo"] == 153.0

    rep = steps[1]
    assert rep["type"] == "RepeatGroupDTO"
    assert rep["numberOfIterations"] == 3
    assert len(rep["workoutSteps"]) == 2

    work = rep["workoutSteps"][0]
    # 90% of 250 = 225W -> 222..228W
    assert work["targetValueOne"] == 222.0
    assert work["targetValueTwo"] == 228.0
    assert work["secondaryTargetType"]["workoutTargetTypeKey"] == "cadence"
    assert work["secondaryTargetValueOne"] == 85.0
    assert work["secondaryTargetValueTwo"] == 95.0

    rec = rep["workoutSteps"][1]
    assert rec["targetValueOne"] == 137.0
    assert rec["targetValueTwo"] == 143.0
