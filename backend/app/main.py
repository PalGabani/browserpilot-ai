from __future__ import annotations

import os
import re
import sqlite3
import uuid
from contextlib import asynccontextmanager, closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .browser import BrowserPageError, read_public_page, validate_public_url

TaskStatus = Literal["queued", "running", "completed", "failed", "cancelled"]
StepStatus = Literal["pending", "running", "completed", "failed"]
URL_PATTERN = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
MAX_SOURCES = 3
DATABASE_PATH = Path(
    os.getenv(
        "BROWSERPILOT_DATABASE",
        str(Path(__file__).resolve().parents[1] / "data" / "browserpilot.sqlite3"),
    )
)


class CreateTaskRequest(BaseModel):
    instruction: str = Field(min_length=5, max_length=5000)


class TaskStep(BaseModel):
    title: str
    status: StepStatus


class PageResult(BaseModel):
    url: str
    title: str
    description: str
    headings: list[str]
    excerpt: str


class TaskResult(BaseModel):
    summary: str
    data: list[PageResult]
    sources: list[str]


class Task(BaseModel):
    id: str
    instruction: str
    status: TaskStatus
    progress: int
    created_at: str
    updated_at: str
    steps: list[TaskStep]
    logs: list[str]
    result: TaskResult | None = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    with closing(connect()) as connection:
        with connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )"""
            )


def save_task(task: Task) -> None:
    with closing(connect()) as connection:
        with connection:
            connection.execute(
                """INSERT INTO tasks (id, created_at, payload) VALUES (?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET payload = excluded.payload""",
                (task.id, task.created_at, task.model_dump_json()),
            )


def fetch_task(task_id: str) -> Task | None:
    with closing(connect()) as connection:
        row = connection.execute(
            "SELECT payload FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return Task.model_validate_json(row["payload"]) if row else None


def fetch_tasks() -> list[Task]:
    with closing(connect()) as connection:
        rows = connection.execute(
            "SELECT payload FROM tasks ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    return [Task.model_validate_json(row["payload"]) for row in rows]


def extract_urls(instruction: str) -> list[str]:
    unique_urls: list[str] = []
    seen: set[str] = set()
    for candidate in URL_PATTERN.findall(instruction):
        url = candidate.rstrip(".,;:!?")
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)
    return unique_urls


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="BrowserPilot AI", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "browserpilot"}


@app.get("/api/tasks", response_model=list[Task])
def list_tasks() -> list[Task]:
    return fetch_tasks()


@app.post("/api/tasks", status_code=201, response_model=Task)
async def create_task(
    payload: CreateTaskRequest, background_tasks: BackgroundTasks
) -> Task:
    instruction = payload.instruction.strip()
    urls = extract_urls(instruction)
    if not urls:
        raise HTTPException(
            status_code=422,
            detail="Include at least one public http:// or https:// URL to inspect.",
        )
    if len(urls) > MAX_SOURCES:
        raise HTTPException(
            status_code=422,
            detail=f"A task can inspect at most {MAX_SOURCES} URLs.",
        )

    try:
        for url in urls:
            await validate_public_url(url)
    except BrowserPageError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    task = Task(
        id=str(uuid.uuid4()),
        instruction=instruction,
        status="queued",
        progress=0,
        created_at=now(),
        updated_at=now(),
        steps=[
            TaskStep(title="Validate public source URLs", status="completed"),
            TaskStep(title="Inspect pages in an isolated browser", status="pending"),
            TaskStep(title="Extract readable page content", status="pending"),
            TaskStep(title="Save research results", status="pending"),
        ],
        logs=[f"Task queued with {len(urls)} public source(s)."],
    )
    save_task(task)
    background_tasks.add_task(run_task, task.id, urls)
    return task


@app.get("/api/tasks/{task_id}", response_model=Task)
def get_task(task_id: str) -> Task:
    task = fetch_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.post("/api/tasks/{task_id}/cancel", response_model=Task)
def cancel_task(task_id: str) -> Task:
    task = fetch_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status in {"queued", "running"}:
        task.status = "cancelled"
        task.updated_at = now()
        task.logs.append("Task cancelled by user.")
        save_task(task)
    return task


def update_step(task: Task, index: int, status: StepStatus, message: str) -> None:
    task.steps[index].status = status
    task.logs.append(message)
    task.updated_at = now()
    save_task(task)


async def run_task(task_id: str, urls: list[str]) -> None:
    task = fetch_task(task_id)
    if task is None or task.status == "cancelled":
        return

    task.status = "running"
    task.steps[1].status = "running"
    task.logs.append("Launching a clean, read-only browser session.")
    task.updated_at = now()
    save_task(task)
    pages: list[PageResult] = []

    try:
        for index, url in enumerate(urls):
            task = fetch_task(task_id)
            if task is None or task.status == "cancelled":
                return
            task.logs.append(f"Inspecting source {index + 1} of {len(urls)}: {url}")
            task.updated_at = now()
            save_task(task)
            page = await read_public_page(url)
            pages.append(PageResult.model_validate(page))
            task.progress = min(90, int((index + 1) / len(urls) * 90))
            task.updated_at = now()
            save_task(task)

        task = fetch_task(task_id)
        if task is None or task.status == "cancelled":
            return
        update_step(task, 1, "completed", "Browser inspection completed.")
        task = fetch_task(task_id)
        if task is None:
            return
        update_step(task, 2, "completed", "Extracted titles, headings, and page text.")
        task = fetch_task(task_id)
        if task is None:
            return
        task.result = TaskResult(
            summary=f"Inspected {len(pages)} public page(s). Review each source and its extracted content below.",
            data=pages,
            sources=[page.url for page in pages],
        )
        task.steps[3].status = "completed"
        task.status = "completed"
        task.progress = 100
        task.logs.append("Research results saved.")
        task.updated_at = now()
        save_task(task)
    except BrowserPageError as error:
        task = fetch_task(task_id)
        if task is None or task.status == "cancelled":
            return
        task.status = "failed"
        task.steps[1].status = "failed"
        task.logs.append(f"Task failed: {error}")
        task.updated_at = now()
        save_task(task)
