# BrowserPilot AI

**A read-only browser research assistant that turns public web pages into structured, source-linked notes.**

BrowserPilot accepts a short research instruction and up to three public URLs, visits each page in a clean Playwright session, and returns its title, description, headings, and a readable text excerpt. Tasks and results persist in SQLite and are visible in a live-updating dashboard.

> **Portfolio MVP:** The workflow is deterministic; it does not currently call an LLM or discover websites from a prompt. Provide the public URLs you want it to inspect. This keeps the demo reproducible and makes its current capabilities explicit.

## Features

- React + TypeScript dashboard with task status, progress, execution logs, and extracted page results
- FastAPI API with request validation, task history, and persisted SQLite records
- Isolated, read-only Playwright browser contexts for public pages
- Public-URL validation, restricted ports, and request-level checks against local/private network destinations
- Docker Compose development environment and focused API tests

## Run locally

Requirements: Node.js 20.19+ or 22.12+, Python 3.10+, and Chromium dependencies for Playwright.

### Backend

From the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r backend\requirements-dev.txt
py -m playwright install chromium
py -m uvicorn backend.app.main:app --reload --port 8000
```

### Frontend

In another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs).

### Docker

```powershell
docker compose up --build
```

The dashboard is at `http://localhost:5173`; API docs are at `http://localhost:8000/docs`.

## Example

Enter an instruction such as:

```text
Summarize the main sections on https://fastapi.tiangolo.com/
```

The dashboard shows progress and displays the extracted page summary with a link back to its source. Use up to three public URLs to inspect multiple pages in one task.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service health |
| `GET` | `/api/tasks` | List the latest 50 tasks |
| `POST` | `/api/tasks` | Create a research task from an instruction containing URLs |
| `GET` | `/api/tasks/{id}` | Get task state, logs, and results |
| `POST` | `/api/tasks/{id}/cancel` | Cancel a queued or running task |

## Tests and checks

```powershell
cd frontend
npm run build
npm run lint
cd ..
py -m pytest backend\tests
```

## Safety and scope

BrowserPilot does not sign in, click page controls, submit forms, make purchases, bypass CAPTCHAs, or evade website restrictions. It permits only GET/HEAD browser requests, rejects credentialed URLs and non-standard ports, and validates browser requests including redirects and subresources against local/private network destinations. Browser scripts can still make anonymous GET requests, so use only public pages you are permitted to access and respect each site's terms and rate limits.

This MVP is designed for local portfolio demonstration, not production multi-user deployment. It has no authentication, external LLM, distributed worker queue, or production-grade network isolation. Do not expose the API publicly without adding those controls.

## Architecture

```text
React dashboard ── REST / polling ── FastAPI ── Playwright Chromium
                                      │
                                      └── SQLite task and result store
```

## Roadmap

- LLM-backed planning with transparent, user-approved actions
- Durable worker queue and resumable task checkpoints
- Workspace authentication, authorization, and audit history
- Screenshots, export formats, and richer extraction schemas
- Automated UI tests and a deployed public demo
