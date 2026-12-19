from pathlib import Path
from typing import Optional

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.models import UserSettings, Workout
from backend.storage import LocalStorage


class FakeGarminService:
    def __init__(self) -> None:
        self.connected = False
        self.display_name: Optional[str] = None
        self.synced: list[tuple[str, Optional[str]]] = []

    def get_status(self) -> dict:
        return {
            "connected": self.connected,
            "display_name": self.display_name,
            "mfa_pending": False,
        }

    def login(self, email: str, password: str) -> dict:
        if password == "mfa":
            return {"connected": False, "mfa_required": True, "display_name": None}
        self.connected = True
        self.display_name = email
        return {"connected": True, "mfa_required": False, "display_name": email}

    def submit_mfa(self, code: str) -> dict:
        self.connected = True
        self.display_name = "MFA Rider"
        return {"connected": True, "mfa_required": False, "display_name": "MFA Rider"}

    def logout(self) -> None:
        self.connected = False
        self.display_name = None

    def sync_workout(
        self, workout: Workout, settings: UserSettings, schedule_date: Optional[str] = None
    ) -> dict:
        if not self.connected:
            raise RuntimeError("Not connected")
        self.synced.append((workout.name, schedule_date))
        return {
            "garmin_workout_id": "99887766",
            "scheduled": bool(schedule_date),
            "schedule_date": schedule_date,
        }


def make_client(tmp_path: Path) -> tuple[TestClient, FakeGarminService]:
    storage = LocalStorage(base_dir=tmp_path / "data")
    garmin = FakeGarminService()
    app = create_app(storage=storage, garmin=garmin)
    return TestClient(app), garmin


def test_settings_and_templates(tmp_path: Path):
    client, _ = make_client(tmp_path)

    r = client.get("/api/settings")
    assert r.status_code == 200
    assert r.json()["ftp"] == 250

    r = client.put("/api/settings", json={"ftp": 280, "erg_tolerance_watts": 4})
    assert r.status_code == 200
    assert r.json() == {"ftp": 280, "erg_tolerance_watts": 4}

    r = client.get("/api/templates")
    assert r.status_code == 200
    templates = r.json()
    assert len(templates) >= 6
    assert templates[0]["summary"]["total_duration_seconds"] > 0

    audiobook = next(t for t in templates if t["template_id"] == "audiobook-cruise-45")
    assert audiobook["summary"]["total_duration_seconds"] == 2700


def test_workout_crud_fit_and_garmin_sync(tmp_path: Path):
    client, garmin = make_client(tmp_path)

    payload = {
        "name": "Test Threshold",
        "description": "2x10m",
        "items": [
            {
                "type": "step",
                "name": "Warm Up",
                "step_type": "warmup",
                "duration_seconds": 300,
                "power": {"mode": "percent_ftp", "value": 60},
            },
            {
                "type": "repeat",
                "iterations": 2,
                "steps": [
                    {
                        "type": "step",
                        "name": "Work",
                        "step_type": "interval",
                        "duration_seconds": 600,
                        "power": {"mode": "percent_ftp", "value": 100},
                    }
                ],
            },
        ],
    }

    # Create
    r = client.post("/api/workouts", json=payload)
    assert r.status_code == 201
    wid = r.json()["workout"]["id"]
    assert r.json()["summary"]["total_duration_seconds"] == 1500

    # Export FIT
    r_fit = client.post(f"/api/workouts/{wid}/export-fit")
    assert r_fit.status_code == 200
    assert len(r_fit.content) > 50
    assert "test-threshold.fit" in r_fit.headers["content-disposition"]

    # Sync before login -> 400
    r_sync_fail = client.post(f"/api/garmin/sync/{wid}", json={"schedule_date": "2026-12-19"})
    assert r_sync_fail.status_code == 400

    # Login with MFA flow
    r_login = client.post("/api/garmin/login", json={"email": "rider@example.com", "password": "mfa"})
    assert r_login.status_code == 200
    assert r_login.json()["mfa_required"] is True

    r_mfa = client.post("/api/garmin/mfa", json={"code": "123456"})
    assert r_mfa.status_code == 200
    assert r_mfa.json()["connected"] is True

    # Sync after login
    r_sync = client.post(f"/api/garmin/sync/{wid}", json={"schedule_date": "2026-12-19"})
    assert r_sync.status_code == 200
    assert r_sync.json()["garmin_workout_id"] == "99887766"
    assert r_sync.json()["scheduled"] is True
    assert garmin.synced == [("Test Threshold", "2026-12-19")]

    # Delete
    r_del = client.delete(f"/api/workouts/{wid}")
    assert r_del.status_code == 200
    assert client.get(f"/api/workouts/{wid}").status_code == 404
