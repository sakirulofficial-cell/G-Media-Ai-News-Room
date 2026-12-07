"""End-to-end browser test of the dashboard on a phone-sized screen.

Skipped by default. Run with:   RUN_E2E=1 pytest tests/test_dashboard_e2e.py
Needs: pip install playwright && playwright install chromium
(or set PLAYWRIGHT_CHROMIUM_EXECUTABLE to an existing Chromium binary).
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytestmark = [pytest.mark.e2e,
              pytest.mark.skipif(os.environ.get("RUN_E2E") != "1", reason="set RUN_E2E=1 to run browser tests")]
ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    data = tmp_path_factory.mktemp("e2e_data")
    port = _free_port()
    env = {**os.environ, "DATA_DIR": str(data), "APP_MODE": "test", "NEWS_SOURCE_MODE": "sample"}
    subprocess.run([sys.executable, "-m", "newsroom.worker", "--once"], cwd=ROOT, env=env, check=True,
                   capture_output=True)
    proc = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app/main.py", "--server.port", str(port),
                             "--server.headless", "true"], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(url + "/_stcore/health", timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    yield url
    proc.terminate()
    proc.wait(timeout=10)


def test_mobile_review_flow(server):
    from playwright.sync_api import sync_playwright

    exe = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(server, wait_until="networkidle")
        page.wait_for_selector("text=শীর্ষ খবর", timeout=30_000)
        assert page.locator("text=টেস্ট মোড").first.is_visible()

        page.get_by_role("button", name="রিভিউ করুন →").first.click()
        page.wait_for_selector("text=১. যাচাই", timeout=30_000)
        page.get_by_role("tab", name="২. কনটেন্ট").click()
        # The 5-minute bulletin has already written a draft for important stories -> regenerate it
        page.get_by_role("button", name="তৈরি করুন").first.click()
        page.wait_for_selector("text=সম্পাদনা সংরক্ষণ করুন", timeout=30_000)

        page.get_by_role("tab", name="৫. পোস্টার (ঐচ্ছিক)").click()
        page.get_by_role("button", name="খসড়া পোস্টার তৈরি করুন").click()
        page.wait_for_selector("[data-testid='stImage']", timeout=30_000)

        page.get_by_role("tab", name="৩. ডিজাইন কিট").click()
        page.wait_for_selector("text=পুরো কিট ডাউনলোড", timeout=30_000)
        assert page.locator("text=থিম").first.is_visible()

        page.get_by_role("tab", name="৪. অনুমোদন ও ডাউনলোড").click()
        page.wait_for_timeout(800)
        for box in page.locator("[data-testid='stCheckbox']:visible").all():
            box.click()
            page.wait_for_timeout(250)
        page.get_by_label("অনুমোদনকারী সম্পাদকের নাম").fill("টেস্ট সম্পাদক")
        page.keyboard.press("Enter")
        page.wait_for_timeout(800)
        page.get_by_role("button", name="✅ অনুমোদন করুন").click()
        page.wait_for_timeout(2500)
        page.get_by_role("tab", name="৪. অনুমোদন ও ডাউনলোড").click()
        page.wait_for_selector("text=অনুমোদন করেছেন টেস্ট সম্পাদক", timeout=30_000)
        assert errors == []
        # 5-minute bulletin page. (Opening a sub-page URL directly makes Streamlit probe
        # /live/_stcore/... first and log two harmless 404s, so console errors are checked above.)
        page.goto(server + "/live", wait_until="networkidle")
        page.wait_for_selector("text=কপি করার জন্য পুরো লেখা", timeout=30_000)
        assert page.locator("text=📍").count() >= 1
        # West Bengal section comes first in the bulletin, with highlighted quotes
        assert page.locator(".gm-section").first.inner_text().strip().endswith("পশ্চিমবঙ্গ")
        assert page.locator(".gm-quote").count() >= 1
        browser.close()


def test_mobile_quote_card_flow(server):
    from playwright.sync_api import sync_playwright

    exe = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(server + "/quotes", wait_until="networkidle")
        page.wait_for_selector(".gm-quote", timeout=30_000)
        assert page.locator(".gm-section").first.inner_text().strip().endswith("পশ্চিমবঙ্গ")
        page.get_by_role("button", name="🖼️ উদ্ধৃতি কার্ড বানান").first.click()
        page.wait_for_selector("text=১. যাচাই", timeout=30_000)
        page.get_by_role("tab", name="২. কনটেন্ট").click()
        page.get_by_role("button", name="তৈরি করুন").first.click()
        page.wait_for_selector("text=সম্পাদনা সংরক্ষণ করুন", timeout=30_000)
        page.get_by_role("tab", name="৫. পোস্টার (ঐচ্ছিক)").click()
        page.wait_for_selector("text=উদ্ধৃতি বেছে নিন", timeout=30_000)
        button = page.get_by_role("button", name="খসড়া পোস্টার তৈরি করুন")
        assert button.is_disabled()  # editor must confirm speaker and wording first
        page.get_by_text("মূল সূত্রে বক্তার নাম ও উদ্ধৃতির প্রতিটি শব্দ মিলিয়ে দেখেছি").click()
        page.wait_for_timeout(800)
        button.click()
        page.wait_for_selector("[data-testid='stImage']", timeout=30_000)
        browser.close()
