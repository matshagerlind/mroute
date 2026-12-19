from __future__ import annotations

from typing import Optional

from mcp.server.mcpserver import MCPServer

from backend.garmin_service import GarminService
from backend.metrics import compute_summary
from backend.models import UserSettings, WorkoutBase, WorkoutCreate, WorkoutItem
from backend.storage import LocalStorage
from backend.templates import get_preset_templates


def create_mcp_server(
    storage: LocalStorage | None = None,
    garmin: GarminService | None = None,
) -> MCPServer:
    store = storage or LocalStorage()
    garmin_svc = garmin or GarminService()

    server = MCPServer(
        name="mroute",
        instructions=(
            "Manage cycling workouts in mroute. Workouts are composed of ordered items: "
            "each item is either a StepItem (type='step', step_type in warmup|interval|recovery|cooldown|rest, "
            "duration_seconds, power={mode:'percent_ftp'|'watts', value:number}, optional cadence={low, high}) "
            "or a RepeatGroup (type='repeat', iterations, steps=[StepItem, ...]). "
            "Created workouts are saved immediately to mroute's local library and can be synced to Garmin Connect."
        ),
    )

    @server.tool()
    def get_settings() -> dict:
        """Return the user's current FTP (watts), ERG tolerance (± watts), and Garmin Connect status."""
        return {
            "settings": store.get_settings().model_dump(),
            "garmin": garmin_svc.get_status(),
        }

    @server.tool()
    def update_settings(ftp: int, erg_tolerance_watts: int = 3) -> dict:
        """Update the user's FTP (50-600 W) and ERG tolerance band (0-50 W)."""
        saved = store.save_settings(
            UserSettings(ftp=ftp, erg_tolerance_watts=erg_tolerance_watts)
        )
        return saved.model_dump()

    @server.tool()
    def list_workouts() -> list[dict]:
        """List all saved workouts in mroute with duration, TSS, IF, NP, and Garmin sync status."""
        settings = store.get_settings()
        results: list[dict] = []
        for w in store.list_workouts():
            s = compute_summary(w, settings)
            results.append(
                {
                    "id": w.id,
                    "name": w.name,
                    "description": w.description,
                    "updated_at": w.updated_at,
                    "garmin_workout_id": w.garmin_workout_id,
                    "total_duration_seconds": s.total_duration_seconds,
                    "estimated_tss": s.estimated_tss,
                    "intensity_factor": s.intensity_factor,
                    "normalized_power": s.normalized_power,
                    "avg_watts": s.avg_watts,
                }
            )
        return results

    @server.tool()
    def list_templates() -> list[dict]:
        """List built-in preset cycling workout templates with their computed metrics."""
        settings = store.get_settings()
        results: list[dict] = []
        for tpl in get_preset_templates():
            w = WorkoutBase.model_validate(tpl["workout"])
            s = compute_summary(w, settings)
            results.append(
                {
                    "template_id": tpl["template_id"],
                    "category": tpl["category"],
                    "name": w.name,
                    "description": w.description,
                    "total_duration_seconds": s.total_duration_seconds,
                    "estimated_tss": s.estimated_tss,
                    "intensity_factor": s.intensity_factor,
                }
            )
        return results

    @server.tool()
    def get_workout(workout_id: str) -> dict:
        """Get the full definition and computed summary of a saved workout by ID."""
        w = store.get_workout(workout_id)
        if w is None:
            raise ValueError(f"Workout '{workout_id}' not found")
        s = compute_summary(w, store.get_settings())
        return {"workout": w.model_dump(), "summary": s.model_dump()}

    @server.tool()
    def create_workout(
        name: str,
        items: list[WorkoutItem],
        description: str = "",
    ) -> dict:
        """Create and save a new structured cycling workout in mroute.

        Each item in `items` is either:
        - StepItem: {"type": "step", "name": "Warm Up", "step_type": "warmup", "duration_seconds": 300,
          "power": {"mode": "percent_ftp", "value": 60}, "cadence": {"low": 85, "high": 95}}
        - RepeatGroup: {"type": "repeat", "iterations": 3, "steps": [StepItem, ...]}
        """
        payload = WorkoutCreate(name=name, description=description, items=items)
        w = store.create_workout(payload)
        s = compute_summary(w, store.get_settings())
        return {"workout": w.model_dump(), "summary": s.model_dump()}

    @server.tool()
    def update_workout(
        workout_id: str,
        name: str,
        items: list[WorkoutItem],
        description: str = "",
    ) -> dict:
        """Update an existing saved cycling workout in mroute."""
        payload = WorkoutCreate(name=name, description=description, items=items)
        w = store.update_workout(workout_id, payload)
        if w is None:
            raise ValueError(f"Workout '{workout_id}' not found")
        s = compute_summary(w, store.get_settings())
        return {"workout": w.model_dump(), "summary": s.model_dump()}

    @server.tool()
    def delete_workout(workout_id: str) -> dict:
        """Delete a saved workout by ID."""
        if not store.delete_workout(workout_id):
            raise ValueError(f"Workout '{workout_id}' not found")
        return {"deleted": True, "id": workout_id}

    @server.tool()
    def sync_workout_to_garmin(
        workout_id: str,
        schedule_date: Optional[str] = None,
    ) -> dict:
        """Upload a saved workout to Garmin Connect and optionally schedule it (YYYY-MM-DD)."""
        w = store.get_workout(workout_id)
        if w is None:
            raise ValueError(f"Workout '{workout_id}' not found")
        res = garmin_svc.sync_workout(w, store.get_settings(), schedule_date)
        if res.get("garmin_workout_id"):
            store.set_garmin_workout_id(workout_id, res["garmin_workout_id"])
        return res

    return server


def main() -> None:
    server = create_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
