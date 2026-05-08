import os
import sys
import re
import json
import time
import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.append(PROJECT_ROOT)

from classifier import classify_release_notes, normalize_release_notes

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

APP_NAME = "Zoom"
DEVELOPER = "Zoom Communications Inc."
APP_CATEGORY = "Productivity / communication"
INITIAL_RELEASE_DATE = "2012-08-15"
SOURCE_URL = "https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0061222"

RAW_FILE = os.path.join(os.path.dirname(__file__), "zoom_raw.txt")
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "zoom_extracted_updates.csv")


def split_zoom_text_by_release_date(raw_text, max_sections=50, include_upcoming=False):
    """
    Split Zoom raw release notes into actual release-date sections.

    It skips the table-of-contents date list near the top of the page.
    By default, it starts from the Released section and excludes Upcoming release.
    """

    text = raw_text

    if include_upcoming:
        marker = "Upcoming release"
        marker_index = text.find(marker)
    else:
        marker = "Released\n\nNote:"
        marker_index = text.find(marker)

        if marker_index == -1:
            marker = "Released"
            marker_index = text.find(marker)

    if marker_index != -1:
        text = text[marker_index:]

    matches = list(
        re.finditer(
            r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}$",
            text,
            flags=re.MULTILINE,
        )
    )

    sections = []

    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section = text[start:end].strip()

        # Skip tiny TOC-like sections
        if "Full versions" not in section:
            continue

        sections.append(section)

    return sections[:max_sections]


def extract_records_from_section(section_text, max_records=50):
    """
    Ask LLM to extract standard iOS and Android records from one Zoom release section.
    """

    prompt = f"""
You are extracting structured mobile app update records from official Zoom release notes.

You must follow these rules exactly.

GOAL
Extract update rows only for the standard iOS and standard Android Zoom Workplace app.

DO NOT OUTPUT
- Windows
- macOS
- Linux
- visionOS
- iOS (Intune)
- Android (Intune)
- placeholder rows with "Not available"
- rows for a platform whose version is "--"
- rows that only repeat the release date without an actual mobile update

SECTION RULE
Each release section corresponds to one release date.
Within each release section, there is a "Full versions" table.
Use only the standard platform columns:
- Android*
- iOS*

VERSION RULE
- If Android* has a real version number, create Android rows for that release date.
- If Android* is "--", create no Android row.
- If iOS* has a real version number, create iOS rows for that release date.
- If iOS* is "--", create no iOS row.
- Ignore Android (Intune)* and iOS (Intune)* completely.

CONTENT RULE
For each platform that has a real version number:
- Look at the update items below in the same release section.
- Keep only items whose Platforms field includes the standard platform.
- Exclude items that apply only to Intune variants.
- Exclude items that apply only to desktop platforms.
- If multiple valid update items exist for the same platform in the same release section, combine them into one concise summary.
- Prefer feature updates over generic bug fixes.
- If the only valid item for that platform is a generic bug fix, use that bug fix.
- If no valid standard iOS/Android update item exists for that platform, output no row for that platform.

OUTPUT FORMAT
Return JSON only:

{{
  "records": [
    {{
      "app_name": "Zoom",
      "platform": "iOS or Android",
      "developer": "Zoom Communications Inc.",
      "app_category": "Productivity / communication",
      "version_number": "platform-specific version from the standard iOS or Android column",
      "release_date": "YYYY-MM-DD",
      "is_current_version": "No",
      "initial_release_date": "2012-08-15",
      "raw_release_notes": "one concise combined summary under 80 words",
      "source_url": "https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0061222",
      "data_quality_notes": "Official Zoom release note; extracted only from standard iOS/Android entries; Intune excluded."
    }}
  ]
}}

DEDUPLICATION RULE
If multiple candidate rows have the same platform, version_number, and release_date, output only one row for that platform-version-date combination.

Release section text:
{section_text[:30000]}
"""

    response = client.responses.create(
        model="gpt-5.4-mini",
        input=prompt,
        text={"format": {"type": "json_object"}},
    )

    result = json.loads(response.output_text)
    return result.get("records", [])


def clean_records(records):
    """
    Safety clean LLM output and add standardized classification columns.
    """

    cleaned = []

    for r in records:
        platform = str(r.get("platform", "")).strip()

        if platform not in ["iOS", "Android"]:
            continue

        raw_notes = normalize_release_notes(r.get("raw_release_notes", ""))

        classification = classify_release_notes(
            app_name="Zoom",
            platform=platform,
            version=str(r.get("version_number", "Not available")).strip(),
            release_notes=raw_notes,
        )

        row = {
            "app_name": "Zoom",
            "platform": platform,
            "developer": DEVELOPER,
            "app_category": APP_CATEGORY,
            "version_number": str(r.get("version_number", "Not available")).strip() or "Not available",
            "release_date": str(r.get("release_date", "")).strip(),
            "is_current_version": "No",
            "initial_release_date": INITIAL_RELEASE_DATE,
            "raw_release_notes": raw_notes,
            "standardized_update_categories": "; ".join(classification["categories"]),
            "standardized_summary": classification["standardized_summary"],
            "source_url": SOURCE_URL,
            "data_quality_notes": (
                str(
                    r.get(
                        "data_quality_notes",
                        "Official Zoom release note; standard iOS/Android only; Intune-specific rows excluded.",
                    )
                ).strip()
                + " "
                + classification["data_quality_note"]
            ).strip(),
        }

        cleaned.append(row)

    return cleaned


def main():
    if not os.path.exists(RAW_FILE):
        raise FileNotFoundError(f"Could not find {RAW_FILE}. Put zoom_raw.txt in the same folder first.")

    with open(RAW_FILE, "r", encoding="utf-8") as f:
        raw_text = f.read()

    sections = split_zoom_text_by_release_date(
    raw_text,
    max_sections=50,
    include_upcoming=False
)
    print(f"Found release sections: {len(sections)}")

    all_records = []

    for idx, section in enumerate(sections, start=1):
        first_line = section.splitlines()[0] if section.splitlines() else "Unknown date"
        print(f"\nProcessing section {idx}/{len(sections)}: {first_line}")

        try:
            records = extract_records_from_section(section, max_records=50)
            records = clean_records(records)
            print(f"Extracted records from section: {len(records)}")
            all_records.extend(records)

        except Exception as e:
            print(f"LLM extraction failed for section {idx}: {e}")

        time.sleep(2)

    df = pd.DataFrame(all_records)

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

    df = df.drop_duplicates(
    subset=["app_name", "platform", "version_number", "release_date"],
    keep="first"
    )

    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print(f"\nSaved {len(df)} rows to {OUTPUT_FILE}")
    print(df[["platform", "version_number", "release_date", "raw_release_notes"]].head(30))


if __name__ == "__main__":
    main()