import time
import re
from datetime import datetime, timedelta

from playwright.sync_api import sync_playwright

from classifier import classify_release_notes, normalize_release_notes


def normalize_ios_history_date(date_text):
    """
    Convert App Store relative dates like '1d ago', 'Apr 20', 'Today'
    into YYYY-MM-DD when possible.
    """

    if not date_text:
        return ""

    text = str(date_text).strip()
    today = datetime.today().date()

    try:
        if text == "Today":
            return today.strftime("%Y-%m-%d")

        if text == "Yesterday":
            return (today - timedelta(days=1)).strftime("%Y-%m-%d")

        if text.endswith("d ago"):
            days = int(text.replace("d ago", "").strip())
            return (today - timedelta(days=days)).strftime("%Y-%m-%d")

        if text.endswith("h ago"):
            return today.strftime("%Y-%m-%d")

        parsed = datetime.strptime(text, "%b %d").date()
        candidate = parsed.replace(year=today.year)

        if candidate > today:
            candidate = candidate.replace(year=today.year - 1)

        return candidate.strftime("%Y-%m-%d")

    except Exception:
        return text


def parse_ios_version_history_modal(text):
    """
    Parse the visible App Store Version History modal text.
    Expected pattern:
    release notes
    version number
    release date
    """

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    rows = []

    start = None
    end = None

    for i, line in enumerate(lines):
        if line == "Version History":
            start = i + 1
            break

    if start is None:
        return rows

    for i in range(start, len(lines)):
        if lines[i] == "App Privacy":
            end = i
            break

    if end is None:
        end = len(lines)

    history_lines = lines[start:end]

    version_pattern = re.compile(r"^\d+(?:\.\d+){0,4}$")
    date_pattern = re.compile(
        r"^(\d+d ago|\d+h ago|Yesterday|Today|Jan \d{1,2}|Feb \d{1,2}|Mar \d{1,2}|Apr \d{1,2}|May \d{1,2}|Jun \d{1,2}|Jul \d{1,2}|Aug \d{1,2}|Sep \d{1,2}|Oct \d{1,2}|Nov \d{1,2}|Dec \d{1,2})$"
    )

    i = 0

    while i < len(history_lines):
        notes_parts = []

        while i < len(history_lines) and not version_pattern.match(history_lines[i]):
            notes_parts.append(history_lines[i])
            i += 1

        if i >= len(history_lines):
            break

        version = history_lines[i]
        i += 1

        release_date = ""

        if i < len(history_lines) and date_pattern.match(history_lines[i]):
            release_date = normalize_ios_history_date(history_lines[i])
            i += 1

        raw_release_notes = " ".join(notes_parts).strip()

        if not raw_release_notes:
            raw_release_notes = "Not available"

        rows.append({
            "version_number": version,
            "release_date": release_date,
            "raw_release_notes": raw_release_notes
        })

    return rows


def collect_ios_history_playwright(
    app_name,
    category,
    country="ca",
    app_store_id="",
    developer="",
    initial_release_date="",
    max_versions=10,
    headless=True
):
    """
    Collect iOS version history from the App Store Version History modal.
    """

    app_store_id = str(app_store_id).strip()

    if app_store_id.endswith(".0"):
        app_store_id = app_store_id[:-2]

    if not app_store_id:
        return [failed_row(app_name, "iOS", category, "iOS history collection failed: missing ios_app_id")]

    url = f"https://apps.apple.com/{country}/app/id{app_store_id}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)

            page = browser.new_page(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 Chrome/120 Safari/537.36"
                )
            )

            page.goto(url, wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(3000)

            clicked = False

            try:
                page.mouse.wheel(0, 2600)
                page.wait_for_timeout(1000)
                page.get_by_text("What’s New", exact=True).click(timeout=5000)
                clicked = True
            except Exception:
                pass

            if not clicked:
                try:
                    page.mouse.click(430, 535)
                    clicked = True
                except Exception:
                    pass

            page.wait_for_timeout(3000)

            text = page.inner_text("body")
            browser.close()

        parsed_rows = parse_ios_version_history_modal(text)

        if not parsed_rows:
            raise ValueError("No iOS version history rows parsed from App Store modal")

        rows = []

        for index, item in enumerate(parsed_rows[:max_versions]):
            release_notes = normalize_release_notes(item.get("raw_release_notes", ""))

            classification = classify_release_notes(
                app_name=app_name,
                platform="iOS",
                version=item.get("version_number", ""),
                release_notes=release_notes
            )

            rows.append({
                "app_name": app_name,
                "platform": "iOS",
                "developer": developer,
                "app_category": category,
                "version_number": item.get("version_number", ""),
                "release_date": item.get("release_date", ""),
                "is_current_version": "Yes" if index == 0 else "No",
                "initial_release_date": initial_release_date,
                "raw_release_notes": release_notes,
                "standardized_update_categories": "; ".join(classification["categories"]),
                "standardized_summary": classification["standardized_summary"],
                "source_url": url,
                "data_quality_notes": (
                    "iOS version history collected from App Store Version History modal using Playwright. "
                    + classification["data_quality_note"]
                )
            })

        return rows

    except Exception as e:
        print(f"iOS Playwright history collection failed for {app_name}:", e)
        return [failed_row(app_name, "iOS", category, f"iOS Playwright history collection failed: {str(e)}")]


def failed_row(app_name, platform, category, note):
    return {
        "app_name": app_name,
        "platform": platform,
        "developer": "",
        "app_category": category,
        "version_number": "",
        "release_date": "",
        "is_current_version": "",
        "initial_release_date": "",
        "raw_release_notes": "",
        "standardized_update_categories": "",
        "standardized_summary": "",
        "source_url": "",
        "data_quality_notes": note
    }