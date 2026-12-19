from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from backend.models import UserSettings, Workout, WorkoutCreate


def _default_data_dir() -> Path:
    env_dir = os.environ.get("MROUTE_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    repo_root = Path(__file__).resolve().parent.parent
    if (repo_root / "pyproject.toml").exists() or (repo_root / "data").exists():
        return repo_root / "data"
    return Path.home() / ".mroute" / "data"


class LocalStorage:
    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or _default_data_dir()
        self.workouts_dir = self.base_dir / "workouts"
        self.settings_path = self.base_dir / "settings.json"
        self.workouts_dir.mkdir(parents=True, exist_ok=True)

    def get_settings(self) -> UserSettings:
        if not self.settings_path.exists():
            return UserSettings()
        data = json.loads(self.settings_path.read_text(encoding="utf-8"))
        return UserSettings.model_validate(data)

    def save_settings(self, settings: UserSettings) -> UserSettings:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(
            settings.model_dump_json(indent=2), encoding="utf-8"
        )
        return settings

    def _workout_path(self, workout_id: str) -> Path:
        safe_id = "".join(c for c in workout_id if c.isalnum() or c in ("-", "_"))
        if not safe_id:
            raise ValueError("Invalid workout ID")
        return self.workouts_dir / f"{safe_id}.json"

    def list_workouts(self) -> list[Workout]:
        workouts: list[Workout] = []
        for path in sorted(self.workouts_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                workouts.append(Workout.model_validate(data))
            except Exception:
                continue
        workouts.sort(key=lambda w: w.updated_at, reverse=True)
        return workouts

    def get_workout(self, workout_id: str) -> Optional[Workout]:
        try:
            path = self._workout_path(workout_id)
        except ValueError:
            return None
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return Workout.model_validate(data)

    def create_workout(self, payload: WorkoutCreate) -> Workout:
        workout = Workout(**payload.model_dump())
        self._workout_path(workout.id).write_text(
            workout.model_dump_json(indent=2), encoding="utf-8"
        )
        return workout

    def update_workout(self, workout_id: str, payload: WorkoutCreate) -> Optional[Workout]:
        existing = self.get_workout(workout_id)
        if existing is None:
            return None
        updated = Workout(
            id=existing.id,
            created_at=existing.created_at,
            updated_at=datetime.now(timezone.utc).isoformat(),
            garmin_workout_id=existing.garmin_workout_id,
            **payload.model_dump(),
        )
        self._workout_path(updated.id).write_text(
            updated.model_dump_json(indent=2), encoding="utf-8"
        )
        return updated

    def set_garmin_workout_id(self, workout_id: str, garmin_id: str) -> Optional[Workout]:
        existing = self.get_workout(workout_id)
        if existing is None:
            return None
        existing.garmin_workout_id = str(garmin_id)
        existing.updated_at = datetime.now(timezone.utc).isoformat()
        self._workout_path(existing.id).write_text(
            existing.model_dump_json(indent=2), encoding="utf-8"
        )
        return existing

    def delete_workout(self, workout_id: str) -> bool:
        try:
            path = self._workout_path(workout_id)
        except ValueError:
            return False
        if not path.exists():
            return False
        path.unlink()
        return True
