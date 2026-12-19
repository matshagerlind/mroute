from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Optional

from garminconnect import (
    Garmin,
    GarminConnectAuthenticationError,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
)

from backend.metrics import resolve_power_watts
from backend.models import RepeatGroup, StepItem, UserSettings, Workout

STEP_TYPE_MAP: dict[str, tuple[int, str]] = {
    "warmup": (1, "warmup"),
    "cooldown": (2, "cooldown"),
    "interval": (3, "interval"),
    "recovery": (4, "recovery"),
    "rest": (5, "rest"),
}


def _build_executable_step(
    step: StepItem,
    step_order: int,
    settings: UserSettings,
    child_step_id: Optional[int] = None,
) -> dict[str, Any]:
    step_type_id, step_type_key = STEP_TYPE_MAP.get(step.step_type, (3, "interval"))

    dto: dict[str, Any] = {
        "type": "ExecutableStepDTO",
        "stepOrder": step_order,
        "stepType": {
            "stepTypeId": step_type_id,
            "stepTypeKey": step_type_key,
        },
        "endCondition": {
            "conditionTypeId": 2,
            "conditionTypeKey": "time",
        },
        "endConditionValue": float(step.duration_seconds),
        "description": step.name or None,
    }

    if child_step_id is not None:
        dto["childStepId"] = child_step_id

    if step.power is not None:
        _, low_w, high_w, _ = resolve_power_watts(step.power, settings)
        dto["targetType"] = {
            "workoutTargetTypeId": 2,
            "workoutTargetTypeKey": "power.zone",
        }
        dto["targetValueOne"] = float(low_w)
        dto["targetValueTwo"] = float(high_w)
    else:
        dto["targetType"] = {
            "workoutTargetTypeId": 1,
            "workoutTargetTypeKey": "no.target",
        }

    if step.cadence is not None:
        dto["secondaryTargetType"] = {
            "workoutTargetTypeId": 4,
            "workoutTargetTypeKey": "cadence",
        }
        dto["secondaryTargetValueOne"] = float(step.cadence.low)
        dto["secondaryTargetValueTwo"] = float(step.cadence.high)

    return dto


def build_garmin_workout_payload(
    workout: Workout, settings: UserSettings
) -> dict[str, Any]:
    """Translate a Workout into Garmin Connect's workout-service JSON DTO."""
    workout_steps: list[dict[str, Any]] = []
    step_order = 1
    next_child_group_id = 1

    for item in workout.items:
        if isinstance(item, RepeatGroup):
            if not item.steps:
                continue
            group_child_id = next_child_group_id
            next_child_group_id += 1

            child_steps: list[dict[str, Any]] = []
            child_order = 1
            for sub_step in item.steps:
                child_steps.append(
                    _build_executable_step(
                        sub_step,
                        step_order=child_order,
                        settings=settings,
                        child_step_id=group_child_id,
                    )
                )
                child_order += 1

            workout_steps.append(
                {
                    "type": "RepeatGroupDTO",
                    "stepOrder": step_order,
                    "stepType": {
                        "stepTypeId": 6,
                        "stepTypeKey": "repeat",
                    },
                    "childStepId": group_child_id,
                    "numberOfIterations": item.iterations,
                    "workoutSteps": child_steps,
                    "smartRepeat": False,
                }
            )
            step_order += 1
        else:
            workout_steps.append(
                _build_executable_step(item, step_order=step_order, settings=settings)
            )
            step_order += 1

    return {
        "workoutName": workout.name,
        "description": workout.description or "Created with mroute",
        "sportType": {
            "sportTypeId": 2,
            "sportTypeKey": "cycling",
        },
        "workoutSegments": [
            {
                "segmentOrder": 1,
                "sportType": {
                    "sportTypeId": 2,
                    "sportTypeKey": "cycling",
                },
                "workoutSteps": workout_steps,
            }
        ],
    }


class GarminService:
    def __init__(self, token_dir: Path | None = None) -> None:
        self.token_dir = token_dir or (Path.home() / ".mroute" / "garmin_tokens")
        self._client: Optional[Garmin] = None
        self._pending_mfa_client: Optional[Garmin] = None
        self._pending_mfa_state: Optional[dict[str, Any]] = None

    def _ensure_token_dir(self) -> None:
        self.token_dir.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            try:
                os.chmod(self.token_dir, 0o700)
            except OSError:
                pass

    def _has_saved_tokens(self) -> bool:
        return self.token_dir.exists() and any(self.token_dir.iterdir())

    def _ensure_client(self) -> Optional[Garmin]:
        if self._client is not None:
            return self._client
        if not self._has_saved_tokens():
            return None
        try:
            client = Garmin()
            client.login(tokenstore=str(self.token_dir))
            self._client = client
            return client
        except Exception:
            self._client = None
            return None

    def get_status(self) -> dict[str, Any]:
        client = self._ensure_client()
        if client is None:
            return {
                "connected": False,
                "display_name": None,
                "mfa_pending": self._pending_mfa_state is not None,
            }
        display_name = getattr(client, "full_name", None) or getattr(
            client, "display_name", None
        )
        return {
            "connected": True,
            "display_name": display_name or "Garmin Account",
            "mfa_pending": False,
        }

    def login(self, email: str, password: str) -> dict[str, Any]:
        self._ensure_token_dir()
        client = Garmin(email=email, password=password, return_on_mfa=True)
        try:
            mfa_status, client_state = client.login(tokenstore=str(self.token_dir))
        except (
            GarminConnectAuthenticationError,
            GarminConnectTooManyRequestsError,
            GarminConnectConnectionError,
        ) as exc:
            raise RuntimeError(str(exc)) from exc

        if mfa_status == "needs_mfa":
            self._pending_mfa_client = client
            self._pending_mfa_state = client_state
            return {"connected": False, "mfa_required": True, "display_name": None}

        try:
            client.client.dump(str(self.token_dir))
        except Exception:
            pass
        self._client = client
        self._pending_mfa_client = None
        self._pending_mfa_state = None
        display_name = getattr(client, "full_name", None) or getattr(
            client, "display_name", None
        )
        return {
            "connected": True,
            "mfa_required": False,
            "display_name": display_name or email,
        }

    def submit_mfa(self, code: str) -> dict[str, Any]:
        if self._pending_mfa_client is None or self._pending_mfa_state is None:
            raise RuntimeError("No pending MFA login session.")
        client = self._pending_mfa_client
        state = self._pending_mfa_state
        try:
            client.resume_login(state, code.strip())
            self._ensure_token_dir()
            client.client.dump(str(self.token_dir))
        except Exception as exc:
            raise RuntimeError(f"MFA verification failed: {exc}") from exc

        self._client = client
        self._pending_mfa_client = None
        self._pending_mfa_state = None
        display_name = getattr(client, "full_name", None) or getattr(
            client, "display_name", None
        )
        return {
            "connected": True,
            "mfa_required": False,
            "display_name": display_name or "Garmin Account",
        }

    def logout(self) -> None:
        self._client = None
        self._pending_mfa_client = None
        self._pending_mfa_state = None
        if self.token_dir.exists():
            shutil.rmtree(self.token_dir, ignore_errors=True)

    def sync_workout(
        self,
        workout: Workout,
        settings: UserSettings,
        schedule_date: Optional[str] = None,
    ) -> dict[str, Any]:
        client = self._ensure_client()
        if client is None:
            raise RuntimeError("Not connected to Garmin Connect. Please log in first.")

        payload = build_garmin_workout_payload(workout, settings)
        result = client.upload_workout(payload)
        garmin_workout_id = str(result.get("workoutId", ""))

        scheduled = False
        if schedule_date and garmin_workout_id:
            client.schedule_workout(garmin_workout_id, schedule_date)
            scheduled = True

        return {
            "garmin_workout_id": garmin_workout_id,
            "scheduled": scheduled,
            "schedule_date": schedule_date if scheduled else None,
        }
