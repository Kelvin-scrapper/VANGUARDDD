"""
VANGUARDDD scraper — Vanguard Duration Data
Extracts Average Duration from three Vanguard ETF portfolio composition pages:
  VCIT : Vanguard Intermediate-Term Corporate Bond ETF
  VCSH : Vanguard Short-Term Corporate Bond ETF
  VCLT : Vanguard Long-Term Corporate Bond ETF

Sources:
  https://investor.vanguard.com/etf/profile/overview/vcit
  https://investor.vanguard.com/etf/profile/VCSH
  https://investor.vanguard.com/etf/profile/VCLT

Usage:
  from scraper import fetch_data
  data = fetch_data("downloads")
  # returns {"date": "YYYY-MM-DD", "vcit": float, "vcsh": float, "vclt": float}
"""

import os
import re
import time
from datetime import date, datetime, timedelta

ETF_URLS = {
    "vcit": "https://investor.vanguard.com/etf/profile/overview/vcit",
    "vcsh": "https://investor.vanguard.com/etf/profile/VCSH",
    "vclt": "https://investor.vanguard.com/etf/profile/VCLT",
}

_STEALTH = """
    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
    Object.defineProperty(navigator, 'plugins',   {get: () => [1, 2, 3, 4, 5]});
    Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
    window.chrome = {runtime: {}};
"""


def _scrape_etf(page, ticker: str, url: str, downloads_dir: str) -> tuple[str, float]:
    """
    Navigate to a Vanguard ETF page and extract (as_of_date, average_duration).
    Grabs the ETF's own Average Duration from the portfolio composition section,
    not the benchmark value.
    Returns (date_str YYYY-MM-DD, duration_float).
    """
    from bs4 import BeautifulSoup

    print(f"[scraper] Loading {ticker.upper()} page...")
    try:
        page.goto(url, wait_until="commit", timeout=60_000)
    except Exception:
        page.goto(url, wait_until="load", timeout=90_000)
    time.sleep(4)

    # Dismiss cookie / consent overlays if present
    for btn_text in ["Accept All", "Accept", "Agree", "I Accept", "OK", "Continue"]:
        try:
            page.get_by_role("button", name=re.compile(btn_text, re.I)).click(timeout=3_000)
            time.sleep(1)
            break
        except Exception:
            pass

    # Scroll down to trigger lazy-loaded portfolio composition section
    page.evaluate("window.scrollBy(0, 1500)")
    time.sleep(2)

    # Wait for Average duration to appear
    try:
        page.wait_for_selector("text=Average duration", timeout=40_000)
    except Exception:
        page.screenshot(
            path=os.path.join(downloads_dir, f"debug_{ticker}_failed.png"),
            full_page=True,
        )
        raise RuntimeError(
            f"[scraper] 'Average duration' not visible on {ticker.upper()} page — "
            f"see debug_{ticker}_failed.png"
        )

    page.screenshot(
        path=os.path.join(downloads_dir, f"debug_{ticker}_loaded.png"),
        full_page=True,
    )

    html = page.content()
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    # ── Extract Average Duration ───────────────────────────────────────────────
    # Vanguard shows: "Average duration  6.1 years  6.3 years"
    # We want the first value (ETF), not the second (Benchmark).
    dur_match = re.search(
        r"[Aa]verage\s+duration[^\d\-]*(-?\d+\.?\d*)\s*(?:years?)?",
        text
    )
    if not dur_match:
        raise RuntimeError(
            f"[scraper] Cannot parse Average duration value for {ticker.upper()}"
        )
    duration = float(dur_match.group(1))
    print(f"[scraper] {ticker.upper()} Average Duration = {duration}")

    # ── Extract as-of date ─────────────────────────────────────────────────────
    # Vanguard shows "As of MM/DD/YYYY" near portfolio/bond characteristics
    as_of_date = None

    # Look near portfolio composition context first
    for pattern in [
        r"[Pp]ortfolio\s+composition.*?[Aa]s\s+of\s+(\d{1,2}/\d{1,2}/\d{4})",
        r"[Bb]ond\s+characteristics.*?[Aa]s\s+of\s+(\d{1,2}/\d{1,2}/\d{4})",
        r"[Aa]verage\s+duration.*?[Aa]s\s+of\s+(\d{1,2}/\d{1,2}/\d{4})",
        r"[Aa]s\s+of\s+(\d{1,2}/\d{1,2}/\d{4})",
    ]:
        m = re.search(pattern, text, re.DOTALL)
        if m:
            as_of_date = datetime.strptime(m.group(1), "%m/%d/%Y").strftime("%Y-%m-%d")
            break

    if as_of_date is None:
        as_of_date = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        print(f"[scraper] Warning: could not parse as-of date for {ticker.upper()}, using {as_of_date}")

    print(f"[scraper] {ticker.upper()} as of: {as_of_date}")
    return as_of_date, duration


def fetch_data(downloads_dir: str = "downloads") -> dict:
    """
    Scrape Average Duration for VCIT, VCSH, and VCLT from Vanguard ETF pages.

    Returns:
        {
            "date": "YYYY-MM-DD",   # as-of date (most recent of the three pages)
            "vcit": float,
            "vcsh": float,
            "vclt": float,
        }
    """
    from playwright.sync_api import sync_playwright

    os.makedirs(downloads_dir, exist_ok=True)

    results = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1920, "height": 1080},
        )
        ctx.add_init_script(_STEALTH)
        page = ctx.new_page()

        for ticker, url in ETF_URLS.items():
            as_of, duration = _scrape_etf(page, ticker, url, downloads_dir)
            results[ticker] = {"date": as_of, "value": duration}

        browser.close()

    # Use the most recent as-of date across all three ETFs
    as_of_date = max(v["date"] for v in results.values())
    dates = {t: v["date"] for t, v in results.items()}
    if len(set(dates.values())) > 1:
        print(f"[scraper] Warning: as-of dates differ across ETFs: {dates} — using {as_of_date}")

    return {
        "date": as_of_date,
        "vcit": results["vcit"]["value"],
        "vcsh": results["vcsh"]["value"],
        "vclt": results["vclt"]["value"],
    }


if __name__ == "__main__":
    data = fetch_data()
    print(data)
