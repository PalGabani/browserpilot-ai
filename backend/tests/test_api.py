from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.browser import BrowserPageError


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setattr(main, "DATABASE_PATH", tmp_path / "tasks.sqlite3")
    with TestClient(main.app) as test_client:
        yield test_client


def test_task_requires_at_least_one_source_url(client: TestClient) -> None:
    response = client.post(
        "/api/tasks", json={"instruction": "Compare these products for me"}
    )

    assert response.status_code == 422
    assert "Include at least one public" in response.json()["detail"]


def test_task_limits_number_of_sources(client: TestClient) -> None:
    urls = " ".join(f"https://example.com/{index}" for index in range(4))
    response = client.post(
        "/api/tasks", json={"instruction": f"Compare these pages: {urls}"}
    )

    assert response.status_code == 422
    assert "at most 3 URLs" in response.json()["detail"]


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://localhost/",
        "https://user:password@example.com/",
        "https://example.com:9000/",
    ],
)
def test_task_rejects_unsafe_source_urls(client: TestClient, url: str) -> None:
    response = client.post(
        "/api/tasks", json={"instruction": f"Inspect this page: {url}"}
    )

    assert response.status_code == 422


def test_task_inspects_and_persists_page_results(
    client: TestClient, monkeypatch
) -> None:
    async def allow_public_url(url: str) -> str:
        return url

    async def fake_read_public_page(url: str) -> dict[str, object]:
        return {
            "url": url,
            "title": "Example research page",
            "description": "A test description",
            "headings": ["Overview"],
            "excerpt": "This content came from the test browser.",
        }

    monkeypatch.setattr(main, "validate_public_url", allow_public_url)
    monkeypatch.setattr(main, "read_public_page", fake_read_public_page)
    response = client.post(
        "/api/tasks",
        json={"instruction": "Summarize https://example.com/research."},
    )

    assert response.status_code == 201
    task_id = response.json()["id"]
    stored = client.get(f"/api/tasks/{task_id}").json()
    assert stored["status"] == "completed"
    assert stored["progress"] == 100
    assert stored["result"]["data"][0]["title"] == "Example research page"
    assert stored["result"]["sources"] == ["https://example.com/research"]


def test_browser_errors_are_visible_in_task_history(
    client: TestClient, monkeypatch
) -> None:
    async def allow_public_url(url: str) -> str:
        return url

    async def fail_to_read_page(url: str) -> dict[str, object]:
        raise BrowserPageError("The website returned HTTP 503.")

    monkeypatch.setattr(main, "validate_public_url", allow_public_url)
    monkeypatch.setattr(main, "read_public_page", fail_to_read_page)
    response = client.post(
        "/api/tasks", json={"instruction": "Inspect https://example.com/"}
    )

    task = client.get(f"/api/tasks/{response.json()['id']}").json()
    assert task["status"] == "failed"
    assert any("HTTP 503" in log for log in task["logs"])
