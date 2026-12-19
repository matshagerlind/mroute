from garmin_fit_sdk import Decoder, Stream

from backend.fit_exporter import FIT_WATTS_OFFSET, export_workout_to_fit_bytes
from backend.models import CadenceTarget, PowerTarget, RepeatGroup, StepItem, UserSettings, Workout


def test_fit_export_roundtrip_with_official_sdk():
    settings = UserSettings(ftp=250, erg_tolerance_watts=3)
    workout = Workout(
        name="VO2 Test",
        items=[
            StepItem(
                name="Warm Up",
                step_type="warmup",
                duration_seconds=600,
                power=PowerTarget(mode="percent_ftp", value=60),
            ),
            RepeatGroup(
                iterations=4,
                steps=[
                    StepItem(
                        name="VO2 Work",
                        step_type="interval",
                        duration_seconds=180,
                        power=PowerTarget(mode="percent_ftp", value=115),
                        cadence=CadenceTarget(low=95, high=105),
                    ),
                    StepItem(
                        name="Recover",
                        step_type="recovery",
                        duration_seconds=180,
                        power=PowerTarget(mode="percent_ftp", value=50),
                    ),
                ],
            ),
        ],
    )

    fit_bytes = export_workout_to_fit_bytes(workout, settings)
    assert len(fit_bytes) > 50

    stream_check = Stream.from_byte_array(bytearray(fit_bytes))
    decoder_check = Decoder(stream_check)
    assert decoder_check.is_fit()
    assert decoder_check.check_integrity()

    stream = Stream.from_byte_array(bytearray(fit_bytes))
    decoder = Decoder(stream)
    messages, errors = decoder.read()
    assert errors == []

    file_id = messages["file_id_mesgs"][0]
    assert file_id["type"] == "workout"

    wkt_msg = messages["workout_mesgs"][0]
    assert wkt_msg["sport"] == "cycling"
    assert wkt_msg["sub_sport"] == "indoor_cycling"
    assert wkt_msg["wkt_name"] == "VO2 Test"
    # 1 warmup + 2 repeat child steps + 1 repeat marker = 4 FIT steps
    assert wkt_msg["num_valid_steps"] == 4

    steps = messages["workout_step_mesgs"]
    assert len(steps) == 4

    # Step 0: Warm Up 600s, 150W (147..153W)
    assert steps[0]["duration_type"] == "time"
    assert steps[0]["duration_time"] == 600.0
    assert steps[0]["target_type"] == "power"
    assert steps[0]["custom_target_power_low"] == 147 + FIT_WATTS_OFFSET
    assert steps[0]["custom_target_power_high"] == 153 + FIT_WATTS_OFFSET

    # Step 1: VO2 Work 180s, 288W (285..291W), Cadence 95..105 RPM
    assert steps[1]["duration_time"] == 180.0
    assert steps[1]["custom_target_power_low"] == 285 + FIT_WATTS_OFFSET
    assert steps[1]["custom_target_power_high"] == 291 + FIT_WATTS_OFFSET
    assert steps[1]["secondary_target_type"] == "cadence"
    assert steps[1]["secondary_custom_target_cadence_low"] == 95
    assert steps[1]["secondary_custom_target_cadence_high"] == 105

    # Step 3: Repeat marker
    assert steps[3]["duration_type"] == "repeat_until_steps_cmplt"
    assert steps[3]["duration_step"] == 1
    assert steps[3]["repeat_steps"] == 4
