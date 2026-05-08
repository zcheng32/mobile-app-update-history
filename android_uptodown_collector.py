import re
import time
import requests
from bs4 import BeautifulSoup

from classifier import classify_release_notes, normalize_release_notes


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
        "data_quality_notes": note,
    }


def get_headers():
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }


def parse_uptodown_versions_page(html, max_versions=10):
    """
    Parse Uptodown Android versions page.

    Expected visible text pattern:
    apk
    9.1.46.1934
    Android + 7.0
    May 7, 2026
    """

    soup = BeautifulSoup(html, "lxml")
    text = soup.get_text("\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    rows = []

    file_type_pattern = re.compile(r"^(apk|xapk|apks)$", re.IGNORECASE)
    version_pattern = re.compile(r"^\d+(?:\.\d+){1,5}$")
    android_req_pattern = re.compile(r"^Android\s*\+", re.IGNORECASE)
    date_pattern = re.compile(
        r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+\d{4}$"
    )

    i = 0
    while i < len(lines):
        if not file_type_pattern.match(lines[i]):
            i += 1
            continue

        file_type = lines[i]
        i += 1

        if i >= len(lines) or not version_pattern.match(lines[i]):
            continue

        version_number = lines[i]
        i += 1

        android_requirement = ""
        if i < len(lines) and android_req_pattern.match(lines[i]):
            android_requirement = lines[i]
            i += 1

        release_date = ""
        if i < len(lines) and date_pattern.match(lines[i]):
            release_date = lines[i]
            i += 1

        rows.append({
            "version_number": version_number,
            "release_date": release_date,
            "raw_release_notes": "Not available",
            "android_requirement": android_requirement,
            "file_type": file_type.lower(),
        })

        if len(rows) >= max_versions:
            break

    return rows


def collect_android_history_uptodown(
    app_name,
    category,
    developer,
    initial_release_date,
    uptodown_versions_url,
    max_versions=10,
):
    """
    Collect Android historical version records from Uptodown versions page.
    Uptodown usually provides version numbers and dates, but not detailed release notes.
    """

    if not uptodown_versions_url or str(uptodown_versions_url).strip() == "":
        return [
            failed_row(
                app_name,
                "Android",
                category,
                "Uptodown history collection skipped: missing uptodown_versions_url",
            )
        ]

    try:
        response = requests.get(
            uptodown_versions_url,
            headers=get_headers(),
            timeout=30,
        )
        response.raise_for_status()

        parsed_rows = parse_uptodown_versions_page(
            response.text,
            max_versions=max_versions,
        )

        if not parsed_rows:
            raise ValueError("No Uptodown Android version rows parsed")

        rows = []

        for item in parsed_rows:
            release_notes = normalize_release_notes(item.get("raw_release_notes", ""))

            classification = classify_release_notes(
                app_name=app_name,
                platform="Android",
                version=item.get("version_number", ""),
                release_notes=release_notes,
            )

            notes = (
                "Android historical version and date collected from Uptodown. "
                "Detailed release notes were not available on the versions list page. "
            )

            if item.get("android_requirement"):
                notes += f"Android requirement listed as {item.get('android_requirement')}. "

            if item.get("file_type"):
                notes += f"Package type listed as {item.get('file_type')}. "

            notes += classification["data_quality_note"]

            rows.append({
                "app_name": app_name,
                "platform": "Android",
                "developer": developer,
                "app_category": category,
                "version_number": item.get("version_number", ""),
                "release_date": item.get("release_date", ""),
                "is_current_version": "No",
                "initial_release_date": initial_release_date,
                "raw_release_notes": release_notes,
                "standardized_update_categories": "; ".join(classification["categories"]),
                "standardized_summary": classification["standardized_summary"],
                "source_url": uptodown_versions_url,
                "data_quality_notes": notes,
            })

            time.sleep(0.5)

        return rows

    except Exception as e:
        print(f"Uptodown history collection failed for {app_name}:", e)
        return [
            failed_row(
                app_name,
                "Android",
                category,
                f"Uptodown history collection failed: {str(e)}",
            )
        ]