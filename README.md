# mroute

A lightweight local web app for building structured indoor cycling workouts, exporting `.fit` files, and syncing directly to **Garmin Connect** for ERG smart trainers. Also includes a built-in **MCP server** so AI assistants can create and manage workouts in your local library.

## Features

- Visual structured workout builder with warmup, interval, recovery, cooldown, rest, and repeat blocks
- Power targets in `% FTP` or absolute `watts`, plus optional cadence ranges
- Live metrics: total duration, average watts, Normalized Power (NP), Intensity Factor (IF), and estimated TSS
- Built-in preset workout templates
- Direct Garmin Connect login (with MFA support), workout upload, and calendar scheduling
- Offline `.fit` workout export
- Local JSON storage (no external database required)
- Built-in MCP server (`backend.mcp_server`) for AI agent integration

## Requirements

- **Python 3.11 – 3.13** (automatically managed if you use [`uv`](https://docs.astral.sh/uv/))
- Works on **Linux**, **macOS**, and **Windows**

---

## Quick Start (Recommended: `uv`)

`uv` handles Python and dependencies automatically on all platforms.

### 1. Clone the repository

```bash
git clone https://github.com/matshagerlind/mroute.git
cd mroute
```

### 2. Install `uv` (if you don't already have it)

**Linux / macOS:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

*(Restart your terminal after installing `uv` so it is on your `PATH`.)*

### 3. Install dependencies and start the app

**Linux / macOS:**
```bash
./start.sh
```

**Windows (PowerShell):**
```powershell
.\start.ps1
```

Or run manually on **any OS** (Linux, macOS, or Windows):
```bash
uv sync
uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Open **http://127.0.0.1:8000** in your browser.

---

## Alternative Setup (Standard `pip` + `venv`, no `uv`)

If you prefer standard Python (`3.11`, `3.12`, or `3.13`):

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install .
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

---

## Garmin Connect Sync

1. Click **Connect Garmin** in the top bar of the web app.
2. Sign in with your Garmin Connect credentials (MFA is supported).
3. Credentials go directly from your machine to Garmin SSO; OAuth tokens are cached locally in:
   - **Linux / macOS:** `~/.mroute/garmin_tokens`
   - **Windows:** `%USERPROFILE%\.mroute\garmin_tokens`

Your saved workouts and FTP settings are stored locally in `data/workouts/` and `data/settings.json` (git-ignored).

---

## MCP Server (Optional)

`mroute` includes a stdio MCP server exposing tools to list/create/update/delete workouts, read/update FTP settings, list templates, and sync workouts to Garmin Connect.

A workspace plugin is already included at `.agents/plugins/mroute/mcp_config.json`, so compatible agents opened in this folder automatically load the `mroute` MCP tools only for this project:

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

## Running Tests

```bash
uv run pytest
```
