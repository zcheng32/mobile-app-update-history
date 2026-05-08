import os
import sys
import re
import json
import time
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from playwright.sync_api import sync_playwright

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.append(PROJECT_ROOT)

from classifier import classify_release_notes, normalize_release_notes

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

APP_NAME = "Slack"
DEVELOPER = "Slack Technologies Inc."
APP_CATEGORY = "Business / communication"
INITIAL_RELEASE_DATE = "2013-03-20"

OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "slack_extracted_updates.csv")

SOURCE_URLS = {
    "iOS": "https://slack.com/release-notes/ios",
    "Android": "https://slack.com/release-notes/android",
}


def fetch_page_text(page, url):
    page.goto(url, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(4000)

    # Scroll down to load more release notes if the page lazy-loads content
    for _ in range(35):
        page.mouse.wheel(0, 1800)
        page.wait_for_timeout(500)

    return page.inner_text("body")


def extract_records_with_llm(platform, source_url, page_text, max_records=75):
    prompt = f"""
You are extracting structured mobile app release note records from Slack official release notes.

App name: Slack
Platform: {platform}
Developer: {DEVELOPER}
App category: {APP_CATEGORY}
Initial release date: {INITIAL_RELEASE_DATE}
Source URL: {source_url}

The page is Slack's official release notes page for {platform}.

Return JSON only:
{{
  "records": [
    {{
      "version_number": "version number or Not available",
      "release_date": "YYYY-MM-DD if possible, otherwise original date text",
      "raw_release_notes": "specific release note summary under 80 words",
      "data_quality_notes": "short note about source quality"
    }}
  ]
}}

Rules:
- Extract up to {max_records} records.
- Only extract records for Slack {platform}.
- Do not invent versions, dates, or release notes.
- Prefer records from different dates or versions.
- Keep raw_release_notes specific and under 80 words.
- Ignore navigation text, menus, cookie banners, and footer text.
- If a record only says generic bug fixes, include it only if there is a clear date or version.
- If version number is not visible, use "Not available".
- Do not include desktop Slack release notes.

Page text:
{page_text[:35000]}
"""

    response = client.responses.create(
        model="gpt-5.4-mini",
        input=prompt,
        text={"format": {"type": "json_object"}},
    )

    result = json.loads(response.output_text)
    return result.get("records", [])


def standardize_date(value):
    if value is None:
        return ""

    text = str(value).strip()

    if text == "" or text.lower() in ["nan", "none", "null", "not available"]:
        return text if text.lower() == "not available" else ""

    try:
        parsed = pd.to_datetime(text, errors="coerce")

        if pd.isna(parsed):
            return text

        return parsed.strftime("%Y-%m-%d")

    except Exception:
        return text


def build_row(platform, version, release_date, raw_release_notes, source_url, data_quality_notes):
    raw_release_notes = normalize_release_notes(raw_release_notes)

    classification = classify_release_notes(
        app_name=APP_NAME,
        platform=platform,
        version=version,
        release_notes=raw_release_notes,
    )

    return {
        "app_name": APP_NAME,
        "platform": platform,
        "developer": DEVELOPER,
        "app_category": APP_CATEGORY,
        "version_number": version if version else "Not available",
        "release_date": standardize_date(release_date),
        "is_current_version": "No",
        "initial_release_date": INITIAL_RELEASE_DATE,
        "raw_release_notes": raw_release_notes,
        "standardized_update_categories": "; ".join(classification["categories"]),
        "standardized_summary": classification["standardized_summary"],
        "source_url": source_url,
        "data_quality_notes": (
            str(data_quality_notes).strip()
            + " Official Slack platform-specific release notes page. "
            + classification["data_quality_note"]
        ).strip(),
    }


def main():
    rows = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)

        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1400, "height": 900},
            locale="en-US",
        )

        for platform, source_url in SOURCE_URLS.items():
            print(f"Fetching Slack {platform} release notes")
            print(source_url)

            try:
                page_text = fetch_page_text(page, source_url)

                if len(page_text.strip()) < 500:
                    print(f"Skipped {platform}: page text too short")
                    continue

                result_records = extract_records_with_llm(
                    platform=platform,
                    source_url=source_url,
                    page_text=page_text,
                    max_records=75,
                )

                print(f"LLM extracted {len(result_records)} records for {platform}")

                for record in result_records:
                    row = build_row(
                        platform=platform,
                        version=str(record.get("version_number", "Not available")).strip(),
                        release_date=record.get("release_date", ""),
                        raw_release_notes=record.get("raw_release_notes", "Not available"),
                        source_url=source_url,
                        data_quality_notes=record.get(
                            "data_quality_notes",
                            "Official Slack release note extracted with LLM assistance.",
                        ),
                    )

                    rows.append(row)

            except Exception as e:
                print(f"Failed Slack {platform}: {e}")

            time.sleep(2)

        browser.close()

    df = pd.DataFrame(rows)

    expected_columns = [
        "app_name",
        "platform",
        "developer",
        "app_category",
        "version_number",
        "release_date",
        "is_current_version",
        "initial_release_date",
        "raw_release_notes",
        "standardized_update_categories",
        "standardized_summary",
        "source_url",
        "data_quality_notes",
    ]

    for col in expected_columns:
        if col not in df.columns:
            df[col] = ""

    df = df[expected_columns]

    df = df[df["platform"].isin(["iOS", "Android"])]

    df = df.drop_duplicates(
        subset=["app_name", "platform", "version_number", "release_date", "raw_release_notes"],
        keep="first",
    )

    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print(f"\nSaved {len(df)} rows to {OUTPUT_FILE}")
    print(df[["platform", "version_number", "release_date", "raw_release_notes"]].head(30))


if __name__ == "__main__":
    main()