# BrowserPilot AI

BrowserPilot AI is an autonomous browser automation SaaS platform. Users describe web tasks in natural language, then the platform plans, executes, monitors, and summarizes the work.

## MVP

- React and TypeScript dashboard
- FastAPI task API
- Task planning and status tracking
- Playwright browser worker integration
- Execution logs and structured task results
- Docker Compose local environment

## Local development

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Backend

```bash
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r backend\requirements.txt
py -m uvicorn backend.app.main:app --reload --port 8000
```

Then open `http://localhost:5173`.
