<p align="center">
  <img src="docs/banner.jpg" alt="mroute — Structured Cycling Workouts, Garmin Connect & MCP" width="100%" />
</p>

<h1 align="center">mroute</h1>

<p align="center">
  <strong>Local-first structured cycling workout builder for ERG smart trainers, Garmin Connect, and AI agents (MCP).</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%20%E2%80%93%203.13-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11-3.13" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/MCP-Model%20Context%20Protocol-007CC3?style=flat-square" alt="MCP" />
  <img src="https://img.shields.io/badge/platform-Linux%20%7C%20macOS%20%7C%20Windows-444444?style=flat-square" alt="Linux | macOS | Windows" />
  <img src="https://img.shields.io/badge/license-MIT-2ea44f?style=flat-square" alt="MIT License" />
</p>

<p align="center">
  <a href="#features">Features</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#garmin-connect-sync">Garmin Connect</a> •
  <a href="#mcp-server">MCP Server</a> •
  <a href="#project-structure">Architecture</a> •
  <a href="#development">Development</a>
</p>

---

## Overview

**mroute** is a lightweight, self-hosted web app for designing structured indoor cycling workouts without a subscription or cloud lock-in. Build interval sessions visually in `% FTP` or absolute watts, preview real-time training metrics, export standard `.fit` workout files, or sync and schedule directly to your **Garmin Connect** calendar.

It also ships with a built-in **Model Context Protocol (MCP)** server so AI coding assistants can inspect your FTP, create structured workouts, and push them to Garmin Connect directly from your terminal or editor.

<p align="center">
  <img src="docs/screenshot.png" alt="mroute workout builder interface showing Sweet Spot 3×10m power profile and structured blocks" width="100%" />
</p>

---

## Features

| Capability | Details |
| :--- | :--- |
| **Visual Workout Builder** | Compose warmup, interval, recovery, cooldown, rest, and nested repeat blocks with drag-free precision. |
| **ERG Power & Cadence Targets** | Define targets in `% FTP` or absolute `watts` with configurable ERG tolerance bands (`± W`) and optional cadence ranges. |
| **Live Training Metrics** | Automatic calculation of total duration, average watts, Normalized Power (`NP`), Intensity Factor (`IF`), and estimated `TSS`. |
| **Preset Templates** | Built-in structured cycling templates ready to load, customize, and save. |
| **Garmin Connect Sync** | Direct SSO login (including MFA), workout upload, and calendar scheduling straight to your Garmin device. |
| **Offline `.fit` Export** | Generate Garmin-compatible `.fit` workout files entirely in memory for manual device transfer. |
| **Local-First Storage** | Workouts and FTP settings are stored as plain JSON files on disk—no database or external account required. |
| **MCP Integration** | Built-in stdio MCP server (`backend.mcp_server`) with workspace-scoped plugin config. |

---

## Quick Start

### Option A: One-Command Install (Recommended)

Works identically on **Linux**, **macOS**, and **Windows**—no manual Python or virtual environment setup needed.

1. **Install [`uv`](https://docs.astral.sh/uv/)** (one-time, if you don't already have it):

   **Linux / macOS:**
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

   **Windows (PowerShell):**
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   *(Restart your terminal after installing `uv`.)*

2. **Install `mroute`:**
   ```bash
   uv tool install git+https://github.com/matshagerlind/mroute.git
   ```

3. **Run it from anywhere:**
   ```bash
   mroute
   ```

   `mroute` starts the local server and **automatically opens [http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser.

   Useful CLI flags:
   - `mroute --port 8080` — use a custom port
   - `mroute --no-browser` — start without opening a browser tab
   - `mroute mcp` — run the stdio MCP server
   - `uv tool upgrade mroute` — update to the latest version

---

### Option B: Clone & Double-Click Launcher

If you want to hack on the code or run directly from a cloned folder:

```bash
git clone https://github.com/matshagerlind/mroute.git
cd mroute
```

- **Linux / macOS:** run `./start.sh`
- **Windows:** double-click `start.bat` (or run `.\start.ps1` in PowerShell)

The launcher automatically installs `uv` if needed, syncs dependencies, starts the server, and opens the app in your browser.

<details>
<summary><strong>Option C: Install with standard <code>pip</code> (without <code>uv</code>)</strong></summary>

Requires Python **3.11 – 3.13**:

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install git+https://github.com/matshagerlind/mroute.git
mroute
```

**Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install git+https://github.com/matshagerlind/mroute.git
mroute
```

</details>

---

## Garmin Connect Sync

1. Click **Connect Garmin** in the top navigation bar.
2. Sign in with your Garmin Connect email and password (MFA verification codes are supported).
3. Save a workout, optionally pick a calendar date, and click **Sync to Garmin**.

### Security & Local Data

- Credentials are sent **directly from your local machine** to Garmin SSO—there is no third-party relay server.
- OAuth session tokens are cached locally:
  - **Linux / macOS:** `~/.mroute/garmin_tokens`
  - **Windows:** `%USERPROFILE%\.mroute\garmin_tokens`
- Your workouts and FTP settings stay local:
  - When installed globally (`uv tool install` / `pip`): stored in `~/.mroute/data` (`%USERPROFILE%\.mroute\data` on Windows)
  - When run from a cloned repo: stored in `./data` (excluded from Git via `.gitignore`)
  - Override anytime via the `MROUTE_DATA_DIR` environment variable

---

## MCP Server

`mroute` includes a stdio MCP server that lets AI assistants manage your workout library and Garmin sync.

### Available Tools

| Tool | Description |
| :--- | :--- |
| `get_settings` | Read current FTP, ERG tolerance (`± W`), and Garmin connection status |
| `update_settings` | Update FTP (`50–600 W`) and ERG tolerance (`0–50 W`) |
| `list_workouts` | List saved workouts with duration, TSS, IF, NP, and Garmin sync status |
| `list_templates` | List built-in preset cycling workout templates |
| `get_workout` | Retrieve the full step structure and summary of a saved workout |
| `create_workout` | Create and save a new structured cycling workout |
| `update_workout` | Update an existing saved workout |
| `delete_workout` | Delete a saved workout by ID |
| `sync_workout_to_garmin` | Upload a saved workout to Garmin Connect and optionally schedule it (`YYYY-MM-DD`) |

### Configuration

A workspace-scoped plugin is included at `.agents/plugins/mroute/mcp_config.json`, so compatible AI agents opened in this repository automatically load the `mroute` tools **only for this folder**:

```json
{
  "mcpServers": {
    "mroute": {
      "command": "uv",
      "args": ["run", "--quiet", "python", "-m", "backend.mcp_server"],
      "env": {
        "PYDANTIC_DISABLE_PLUGINS": "1"
      }
    }
  }
}
```

---

## Project Structure

```text
mroute/
├── backend/
│   ├── cli.py              # CLI entry point (`mroute`, `mroute mcp`) with auto-open browser
│   ├── main.py             # FastAPI application & REST API endpoints
│   ├── mcp_server.py       # Stdio MCP server for AI agents
│   ├── models.py           # Pydantic schemas for workouts, steps & settings
│   ├── metrics.py          # Power zone, NP, IF & TSS calculations
│   ├── fit_exporter.py     # In-memory Garmin .fit workout encoder
│   ├── garmin_service.py   # Garmin Connect SSO, MFA & workout sync
│   ├── storage.py          # Local JSON file persistence
│   └── templates.py        # Built-in cycling workout presets
├── frontend/
│   ├── index.html          # Single-page workout builder UI
│   ├── app.js              # Interactive builder, charts & API client
│   └── styles.css          # Dark-mode styling
├── tests/                  # Pytest suite (API, FIT export, Garmin DTO, MCP, metrics)
├── .agents/plugins/mroute/ # Workspace-scoped MCP plugin config
├── start.sh                # One-command launcher (Linux / macOS)
├── start.bat               # Double-click launcher (Windows)
├── start.ps1               # PowerShell launcher (Windows)
└── pyproject.toml          # Project metadata & dependencies
```

---

## Development

Run the full test suite:

```bash
uv run pytest
```

Run tests with verbose output:

```bash
uv run pytest -v
```

---

## Disclaimer & License

**mroute** is an independent, unofficial open-source project and is not affiliated with, endorsed by, or sponsored by Garmin Ltd. or its subsidiaries. **Garmin** and **Garmin Connect** are trademarks of Garmin Ltd. Garmin Connect sync relies on community-maintained unofficial client libraries (`garminconnect` / `garth`) and is provided as-is.

Licensed under the [MIT License](LICENSE).
