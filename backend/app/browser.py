"""Optional Playwright browser worker primitives."""

from __future__ import annotations

from contextlib import asynccontextmanager

try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None


@asynccontextmanager
async def async_browser():
    if async_playwright is None:
        raise RuntimeError("Playwright is not installed")

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            yield browser
        finally:
            await browser.close()
