from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.fit_exporter import export_workout_to_fit_bytes
from backend.garmin_service import GarminService
from backend.metrics import compute_summary
from backend.models import (
    UserSettings,
    Workout,
    WorkoutBase,
    WorkoutCreate,
    WorkoutSummary,
    WorkoutWithSummary,
)
from backend.storage import LocalStorage
from backend.templates import get_preset_templates

def _resolve_frontend_dir() -> Path:
    repo_frontend = Path(__file__).resolve().parent.parent / "frontend"
    if repo_frontend.exists():
        return repo_frontend
    return Path(__file__).resolve().parent / "frontend"


FRONTEND_DIR = _resolve_frontend_dir()


class GarminLoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class GarminMfaRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=12)


class GarminSyncRequest(BaseModel):
    schedule_date: Optional[str] = None


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or "cycling-workout"


def create_app(
    storage: LocalStorage | None = None,
    garmin: GarminService | None = None,
) -> FastAPI:
    app = FastAPI(title="mroute — Cycling Workout Builder", version="0.1.0")
    store = storage or LocalStorage()
    garmin_svc = garmin or GarminService()

    # Expose on app.state for testing
    app.state.storage = store
    app.state.garmin = garmin_svc

    if FRONTEND_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        index_path = FRONTEND_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="Frontend not built")
        return FileResponse(index_path)

    # --- Settings ---

    @app.get("/api/settings", response_model=UserSettings)
    def get_settings() -> UserSettings:
        return store.get_settings()

    @app.put("/api/settings", response_model=UserSettings)
    def update_settings(payload: UserSettings) -> UserSettings:
        return store.save_settings(payload)

    # --- Templates ---

    @app.get("/api/templates")
    def list_templates() -> list[dict]:
        settings = store.get_settings()
        results = []
        for tpl in get_preset_templates():
            w = WorkoutBase.model_validate(tpl["workout"])
            results.append(
                {
                    **tpl,
                    "summary": compute_summary(w, settings).model_dump(),
                }
            )
        return results

    # --- Workouts CRUD ---

    @app.get("/api/workouts", response_model=list[WorkoutWithSummary])
    def list_workouts() -> list[WorkoutWithSummary]:
        settings = store.get_settings()
        return [
            WorkoutWithSummary(workout=w, summary=compute_summary(w, settings))
            for w in store.list_workouts()
        ]

    @app.get("/api/workouts/{workout_id}", response_model=WorkoutWithSummary)
    def get_workout(workout_id: str) -> WorkoutWithSummary:
        w = store.get_workout(workout_id)
        if w is None:
            raise HTTPException(status_code=404, detail="Workout not found")
        return WorkoutWithSummary(
            workout=w, summary=compute_summary(w, store.get_settings())
        )

    @app.post("/api/workouts", response_model=WorkoutWithSummary, status_code=201)
    def create_workout(payload: WorkoutCreate) -> WorkoutWithSummary:
        w = store.create_workout(payload)
        return WorkoutWithSummary(
            workout=w, summary=compute_summary(w, store.get_settings())
        )

    @app.put("/api/workouts/{workout_id}", response_model=WorkoutWithSummary)
    def update_workout(workout_id: str, payload: WorkoutCreate) -> WorkoutWithSummary:
        w = store.update_workout(workout_id, payload)
        if w is None:
            raise HTTPException(status_code=404, detail="Workout not found")
        return WorkoutWithSummary(
            workout=w, summary=compute_summary(w, store.get_settings())
        )

    @app.delete("/api/workouts/{workout_id}")
    def delete_workout(workout_id: str) -> dict:
        if not store.delete_workout(workout_id):
            raise HTTPException(status_code=404, detail="Workout not found")
        return {"deleted": True, "id": workout_id}

    @app.post("/api/workouts/preview", response_model=WorkoutSummary)
    def preview_workout(payload: WorkoutBase) -> WorkoutSummary:
        return compute_summary(payload, store.get_settings())

    # --- FIT Export ---

    @app.post("/api/workouts/{workout_id}/export-fit")
    def export_saved_workout_fit(workout_id: str) -> Response:
        w = store.get_workout(workout_id)
        if w is None:
            raise HTTPException(status_code=404, detail="Workout not found")
        fit_bytes = export_workout_to_fit_bytes(w, store.get_settings())
        filename = f"{_slugify(w.name)}.fit"
        return Response(
            content=fit_bytes,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.post("/api/export-fit")
    def export_unsaved_workout_fit(payload: WorkoutCreate) -> Response:
        w = Workout(**payload.model_dump())
        fit_bytes = export_workout_to_fit_bytes(w, store.get_settings())
        filename = f"{_slugify(w.name)}.fit"
        return Response(
            content=fit_bytes,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # --- Garmin Connect ---

    @app.get("/api/garmin/status")
    def garmin_status() -> dict:
        return garmin_svc.get_status()

    @app.post("/api/garmin/login")
    def garmin_login(req: GarminLoginRequest) -> dict:
        try:
            return garmin_svc.login(req.email, req.password)
        except RuntimeError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    @app.post("/api/garmin/mfa")
    def garmin_mfa(req: GarminMfaRequest) -> dict:
        try:
            return garmin_svc.submit_mfa(req.code)
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/garmin/logout")
    def garmin_logout() -> dict:
        garmin_svc.logout()
        return {"connected": False}

    @app.post("/api/garmin/sync/{workout_id}")
    def garmin_sync(
        workout_id: str, req: GarminSyncRequest | None = None
    ) -> dict:
        w = store.get_workout(workout_id)
        if w is None:
            raise HTTPException(status_code=404, detail="Workout not found")
        schedule_date = req.schedule_date if req else None
        try:
            res = garmin_svc.sync_workout(w, store.get_settings(), schedule_date)
        except RuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=502, detail=f"Garmin sync failed: {exc}"
            ) from exc

        if res.get("garmin_workout_id"):
            store.set_garmin_workout_id(workout_id, res["garmin_workout_id"])
        return res

    return app


app = create_app()
