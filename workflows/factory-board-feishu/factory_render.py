"""Private renderer for the factory dashboard. No arbitrary URL or Feishu access."""

import asyncio
import base64
import hashlib
import logging
import os
import re
from datetime import date
from urllib.parse import urlencode, urlsplit

from fastapi import FastAPI, HTTPException, Request
from playwright.async_api import async_playwright

app = FastAPI(openapi_url=None)
BOARD_PATH = "/reports/factory-operations-dashboard"
READY = """() => {
    const el = document.querySelector('[data-report-state]');
    if (!el) return false;
    const { reportState, reportDate, reportRunId } = el.dataset;
    if (reportState === 'error') return {error: true};
    // The board puts all business fields in meta. Empty data[] is normal.
    if (reportState !== 'ready' || !reportRunId || !el.querySelector('table')
        || !el.innerText.includes('未闭环问题') || !el.querySelector('[_echarts_instance_]'))
        return false;
    return {date: reportDate, generated: reportRunId};
}"""


def board_url(base: str, token: str, day: date) -> str:
    origin = urlsplit(base)
    if origin.scheme != "https" or not origin.hostname or origin.path or origin.query or origin.fragment:
        raise ValueError("Invalid dashboard origin")
    if not re.fullmatch(r"[\w-]{20,128}", token, re.ASCII):
        raise HTTPException(401, "Missing display credential")
    return base + BOARD_PATH + "?" + urlencode(
        {"display_token": token, "report_date": day.isoformat()}
    )


async def capture(url: str, day: date) -> dict:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_EXECUTABLE_PATH", "/usr/bin/chromium-browser")
        )
        try:
            page = await browser.new_page(
                viewport={"width": 1920, "height": 1080}, timezone_id="Asia/Shanghai"
            )
            response = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if not response or not response.ok:
                raise HTTPException(502, "Page unavailable")
            state = await (await page.wait_for_function(READY, timeout=90000)).json_value()
            if state.get("date") != day.isoformat():
                raise HTTPException(422, "Dashboard failed or date mismatch")
            await page.evaluate("() => document.fonts.ready.then(() => true)")
            await page.wait_for_timeout(1500)
            image = await page.screenshot(full_page=True, animations="disabled")
            if await page.evaluate(READY) != state or page.url != url:
                raise HTTPException(422, "Dashboard changed")
            return {
                "report_date": state["date"],
                "url": url,
                "image_base64": base64.b64encode(image).decode("ascii"),
                "sha256": hashlib.sha256(image).hexdigest(),
            }
        finally:
            await browser.close()


@app.post("/factory-board")
async def render(request: Request, report_date: date):
    if not request.client or request.client.host != os.environ["FACTORY_N8N_CLIENT"]:
        raise HTTPException(403, "Wrong client")
    url = board_url(os.environ["FACTORY_ORIGIN"], request.headers.get("X-Factory-Display", ""), report_date)
    try:
        return await asyncio.wait_for(capture(url, report_date), timeout=135)
    except HTTPException:
        raise
    except Exception as exc:
        logging.error("Factory capture failed: %s", type(exc).__name__)
        raise HTTPException(502, "Factory capture failed") from None
