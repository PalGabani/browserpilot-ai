"""Read-only Playwright page inspection with basic SSRF protections."""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright


class BrowserPageError(Exception):
    """A public page could not be safely inspected."""


async def validate_public_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise BrowserPageError("Only public HTTP and HTTPS URLs are supported.")
    if parsed.username or parsed.password:
        raise BrowserPageError("URLs containing credentials are not allowed.")
    try:
        port = parsed.port
    except ValueError as error:
        raise BrowserPageError("The URL contains an invalid port.") from error
    if port is not None and port not in {80, 443}:
        raise BrowserPageError("Only standard HTTP and HTTPS ports are allowed.")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
        raise BrowserPageError("Private and local network addresses are not allowed.")

    try:
        addresses = {ipaddress.ip_address(hostname)}
    except ValueError:
        try:
            resolved = await asyncio.wait_for(
                asyncio.get_running_loop().getaddrinfo(
                    hostname, None, type=socket.SOCK_STREAM
                ),
                timeout=3,
            )
        except (OSError, asyncio.TimeoutError) as error:
            raise BrowserPageError(f"Could not resolve {hostname}.") from error
        try:
            addresses = {ipaddress.ip_address(item[4][0]) for item in resolved}
        except ValueError as error:
            raise BrowserPageError(f"Could not validate the address for {hostname}.") from error

    if not addresses or any(not address.is_global for address in addresses):
        raise BrowserPageError("Private and local network addresses are not allowed.")
    return url


async def read_public_page(url: str) -> dict[str, object]:
    await validate_public_url(url)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(
                java_script_enabled=True,
                service_workers="block",
                user_agent="BrowserPilotPortfolio/1.0 (+read-only research demo)",
            )

            async def guard_route(route) -> None:
                if route.request.method not in {"GET", "HEAD"}:
                    await route.abort("blockedbyclient")
                    return
                try:
                    await validate_public_url(route.request.url)
                except BrowserPageError:
                    await route.abort("blockedbyclient")
                    return
                await route.continue_()

            await context.route("**/*", guard_route)
            page = await context.new_page()
            page.set_default_timeout(5_000)
            response = await page.goto(
                url, wait_until="domcontentloaded", timeout=15_000
            )
            if response is None:
                raise BrowserPageError("The page did not return a response.")
            if response.status >= 400:
                raise BrowserPageError(f"The website returned HTTP {response.status}.")

            title = (await page.title()).strip()
            description_locator = page.locator('meta[name="description"]').first
            description = (
                await description_locator.get_attribute("content")
                if await page.locator('meta[name="description"]').count()
                else None
            )
            headings = await page.locator("h1, h2, h3").evaluate_all(
                "(elements) => elements.slice(0, 20).map((element) => element.textContent ?? '')"
            )
            excerpt = await page.locator("body").evaluate(
                "(element) => element.innerText.slice(0, 12000)"
            )

            return {
                "url": page.url,
                "title": title[:300],
                "description": (description or "").strip()[:1000],
                "headings": [heading.strip()[:200] for heading in headings[:20] if heading.strip()],
                "excerpt": " ".join(excerpt.split())[:6000],
            }
        except (PlaywrightError, asyncio.TimeoutError) as error:
            raise BrowserPageError(f"Could not inspect the page: {error}") from error
        finally:
            await browser.close()
