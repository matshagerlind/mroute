import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from backend.mcp_server import create_mcp_server
from backend.models import UserSettings, Workout
from backend.storage import LocalStorage


class FakeGarmin:
    def __init__(self) -> None:
        self.synced: list[tuple[str, Optional[str]]] = []

    def get_status(self) -> dict:
        return {"connected": True, "display_name": "Test Rider", "mfa_pending": False}

    def sync_workout(
        self, workout: Workout, settings: UserSettings, schedule_date: Optional[str] = None
    ) -> dict:
        self.synced.append((workout.name, schedule_date))
        return {
            "garmin_workout_id": "445566",
            "scheduled": bool(schedule_date),
            "schedule_date": schedule_date,
        }


def _extract_result(res):
    """Extract structured dict from MCP CallToolResult."""
    if getattr(res, "structured_content", None) is not None:
        return res.structured_content
    if getattr(res, "content", None):
        return json.loads(res.content[0].text)
    return res


def test_mcp_workout_lifecycle(tmp_path: Path):
    store = LocalStorage(base_dir=tmp_path / "data")
    garmin = FakeGarmin()
    server = create_mcp_server(storage=store, garmin=garmin)

    async def run():
        tools = await server.list_tools()
        names = {t.name for t in tools}
        assert {
            "get_settings",
            "update_settings",
            "list_workouts",
            "list_templates",
            "get_workout",
            "create_workout",
            "update_workout",
            "delete_workout",
            "sync_workout_to_garmin",
        }.issubset(names)

        created = _extract_result(
            await server.call_tool(
                "create_workout",
                {
                    "name": "MCP Zone 2 30m",
                    "description": "Easy spin created via MCP",
                    "items": [
                        {
                            "type": "step",
                            "name": "Warm Up",
                            "step_type": "warmup",
                            "duration_seconds": 300,
                            "power": {"mode": "percent_ftp", "value": 55},
                        },
                        {
                            "type": "step",
                            "name": "Steady Z2",
                            "step_type": "interval",
                            "duration_seconds": 1200,
                            "power": {"mode": "percent_ftp", "value": 68},
                            "cadence": {"low": 85, "high": 95},
                        },
                        {
                            "type": "step",
                            "name": "Cool Down",
                            "step_type": "cooldown",
                            "duration_seconds": 300,
                            "power": {"mode": "percent_ftp", "value": 50},
                        },
                    ],
                },
            )
        )
        wid = created["workout"]["id"]
        assert created["summary"]["total_duration_seconds"] == 1800

        # Verify persisted in LocalStorage
        fetched = _extract_result(await server.call_tool("get_workout", {"workout_id": wid}))
        assert fetched["workout"]["name"] == "MCP Zone 2 30m"

        # Sync to Garmin
        synced = _extract_result(
            await server.call_tool(
                "sync_workout_to_garmin",
                {"workout_id": wid, "schedule_date": "2026-12-20"},
            )
        )
        assert synced["garmin_workout_id"] == "445566"
        assert garmin.synced == [("MCP Zone 2 30m", "2026-12-20")]

        # Delete
        deleted = _extract_result(await server.call_tool("delete_workout", {"workout_id": wid}))
        assert deleted["deleted"] is True

    asyncio.run(run())


def test_mcp_stdio_handshake():
    """Verify the exact stdio command in mcp_config.json speaks clean JSON-RPC."""
    env = {**os.environ, "PYDANTIC_DISABLE_PLUGINS": "1"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "backend.mcp_server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "1.0"},
            },
        }
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(init_req) + "\n")
        proc.stdin.flush()

        line = proc.stdout.readline()
        resp = json.loads(line)
        assert resp["id"] == 1
        assert resp["result"]["serverInfo"]["name"] == "mroute"

        proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        )
        proc.stdin.write(
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n"
        )
        proc.stdin.flush()

        tools_line = proc.stdout.readline()
        tools_resp = json.loads(tools_line)
        tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
        assert "create_workout" in tool_names
        assert "sync_workout_to_garmin" in tool_names
    finally:
        proc.terminate()
        proc.wait(timeout=5)
