from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

TaskStatus = Literal["queued", "planning", "running", "paused", "completed", "failed"]


class CreateTaskRequest(BaseModel):
    instruction: str = Field(min_length=5, max_length=5000)


class TaskStep(BaseModel):
    title: str
    status: Literal["pending", "running", "completed", "failed"]


class TaskResult(BaseModel):
    summary: str
    data: list[dict]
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


app = FastAPI(title="BrowserPilot AI", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

tasks: dict[str, Task] = {}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def infer_plan(instruction: str) -> list[TaskStep]:
    text = instruction.lower()
    websites = "target websites"
    if "job" in text:
        websites = "job boards"
    elif "laptop" in text or "product" in text:
        websites = "product pages"
    elif "pricing" in text or "saas" in text:
        websites = "pricing pages"

    return [
        TaskStep(title=f"Identify relevant {websites}", status="pending"),
        TaskStep(title="Open and inspect browser pages", status="pending"),
        TaskStep(title="Extract and validate information", status="pending"),
        TaskStep(title="Remove duplicates and structure results", status="pending"),
        TaskStep(title="Prepare final report", status="pending"),
    ]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "browserpilot"}


@app.get("/api/tasks")
def list_tasks() -> list[Task]:
    return sorted(tasks.values(), key=lambda item: item.created_at, reverse=True)


@app.post("/api/tasks", status_code=201)
async def create_task(payload: CreateTaskRequest, background_tasks: BackgroundTasks) -> Task:
    task_id = str(uuid.uuid4())
    task = Task(
        id=task_id,
        instruction=payload.instruction.strip(),
        status="queued",
        progress=0,
        created_at=now(),
        updated_at=now(),
        steps=infer_plan(payload.instruction),
        logs=["Task received and queued"],
    )
    tasks[task_id] = task
    background_tasks.add_task(run_task, task_id)
    return task


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str) -> Task:
    task = tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.post("/api/tasks/{task_id}/cancel")
def cancel_task(task_id: str) -> Task:
    task = tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    task.status = "failed"
    task.logs.append("Task cancelled by user")
    task.updated_at = now()
    return task


async def run_task(task_id: str) -> None:
    task = tasks[task_id]
    task.status = "planning"
    task.logs.append("AI planner is creating an execution plan")
    task.updated_at = now()
    await asyncio.sleep(0.8)

    task.status = "running"
    for index, step in enumerate(task.steps):
        step.status = "running"
        task.progress = int(index / len(task.steps) * 100)
        task.logs.append(f"Running: {step.title}")
        task.updated_at = now()
        await asyncio.sleep(1)
        step.status = "completed"
        task.progress = int((index + 1) / len(task.steps) * 100)
        task.logs.append(f"Completed: {step.title}")
        task.updated_at = now()

    task.status = "completed"
    task.progress = 100
    task.result = TaskResult(
        summary="BrowserPilot completed the requested research workflow.",
        data=[
            {"item": "Example result", "status": "Needs live browser validation"},
        ],
        sources=[],
    )
    task.logs.append("Task completed successfully")
    task.updated_at = now()
