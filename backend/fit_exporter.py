from __future__ import annotations

import time
from typing import List

from fit_tool.fit_file_builder import FitFileBuilder
from fit_tool.profile.messages.file_id_message import FileIdMessage
from fit_tool.profile.messages.workout_message import WorkoutMessage
from fit_tool.profile.messages.workout_step_message import WorkoutStepMessage
from fit_tool.profile.profile_type import (
    FileType,
    Intensity,
    Manufacturer,
    Sport,
    SubSport,
    WorkoutStepDuration,
    WorkoutStepTarget,
)

from backend.metrics import resolve_power_watts
from backend.models import RepeatGroup, StepItem, UserSettings, Workout

INTENSITY_MAP = {
    "warmup": Intensity.WARMUP,
    "interval": Intensity.ACTIVE,
    "recovery": Intensity.RECOVERY,
    "cooldown": Intensity.COOLDOWN,
    "rest": Intensity.REST,
}

# FIT spec: custom power values > 1000 represent absolute watts + 1000
FIT_WATTS_OFFSET = 1000


def _make_step_message(
    step: StepItem, index: int, settings: UserSettings
) -> WorkoutStepMessage:
    msg = WorkoutStepMessage()
    msg.message_index = index
    msg.workout_step_name = (step.name or step.step_type.capitalize())[:32]
    msg.intensity = INTENSITY_MAP.get(step.step_type, Intensity.ACTIVE)

    msg.duration_type = WorkoutStepDuration.TIME
    msg.duration_time = float(step.duration_seconds)

    if step.power is not None:
        _, low_w, high_w, _ = resolve_power_watts(step.power, settings)
        msg.target_type = WorkoutStepTarget.POWER
        msg.target_value = 0  # 0 = use custom_target_value_low / high
        msg.custom_target_value_low = int(low_w) + FIT_WATTS_OFFSET
        msg.custom_target_value_high = int(high_w) + FIT_WATTS_OFFSET
    else:
        msg.target_type = WorkoutStepTarget.OPEN
        msg.target_value = 0

    if step.cadence is not None:
        msg.secondary_target_type = WorkoutStepTarget.CADENCE
        msg.secondary_target_value = 0
        msg.secondary_custom_target_value_low = int(step.cadence.low)
        msg.secondary_custom_target_value_high = int(step.cadence.high)

    return msg


def export_workout_to_fit_bytes(workout: Workout, settings: UserSettings) -> bytes:
    """Encode a Workout into a valid Garmin .fit workout file."""
    step_messages: List[WorkoutStepMessage] = []

    for item in workout.items:
        if isinstance(item, RepeatGroup):
            if not item.steps:
                continue
            start_index = len(step_messages)
            for sub_step in item.steps:
                step_messages.append(
                    _make_step_message(sub_step, len(step_messages), settings)
                )
            repeat_msg = WorkoutStepMessage()
            repeat_msg.message_index = len(step_messages)
            repeat_msg.duration_type = WorkoutStepDuration.REPEAT_UNTIL_STEPS_CMPLT
            repeat_msg.duration_step = start_index
            repeat_msg.target_repeat_steps = item.iterations
            step_messages.append(repeat_msg)
        else:
            step_messages.append(
                _make_step_message(item, len(step_messages), settings)
            )

    builder = FitFileBuilder(auto_define=True)

    file_id = FileIdMessage()
    file_id.type = FileType.WORKOUT
    file_id.manufacturer = Manufacturer.DEVELOPMENT.value
    file_id.product = 1
    file_id.serial_number = 12345
    file_id.time_created = round(time.time() * 1000)
    builder.add(file_id)

    wkt_msg = WorkoutMessage()
    wkt_msg.sport = Sport.CYCLING
    wkt_msg.sub_sport = SubSport.INDOOR_CYCLING
    wkt_msg.workout_name = workout.name[:64]
    wkt_msg.num_valid_steps = len(step_messages)
    builder.add(wkt_msg)

    for sm in step_messages:
        builder.add(sm)

    fit_file = builder.build()
    return fit_file.to_bytes()
