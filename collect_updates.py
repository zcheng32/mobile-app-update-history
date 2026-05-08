import os
import time
import pandas as pd

from ios_collector import collect_ios_history_playwright
from android_collector import collect_android_current
from classifier import classify_release_notes, normalize_release_notes
from excel_writer import write_excel
from android_uptodown_collector import collect_android_history_uptodown

COLUMNS = [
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


def load_manual_historical_rows(path="manual_historical_updates.csv"):
    if not os.path.exists(path):
        print("No manual historical CSV found. Skipping manual records.")
        return []

    manual_df = pd.read_csv(path)
    rows = []

    for _, row in manual_df.iterrows():
        app_name = row.get("app_name", "")
        platform = row.get("platform", "")
        version = row.get("version_number", "")
        release_notes = normalize_release_notes(row.get("raw_release_notes", ""))

        classification = classify_release_notes(
            app_name=app_name,
            platform=platform,
            version=version,
            release_notes=release_notes
        )

        data_quality_notes = (
            str(row.get("data_quality_notes", "")).strip()
            + " "
            + classification["data_quality_note"]
        ).strip()

        rows.append({
            "app_name": app_name,
            "platform": platform,
            "developer": row.get("developer", ""),
            "app_category": row.get("app_category", ""),
            "version_number": version,
            "release_date": row.get("release_date", ""),
            "is_current_version": row.get("is_current_version", "No"),
            "initial_release_date": row.get("initial_release_date", ""),
            "raw_release_notes": release_notes,
            "standardized_update_categories": "; ".join(classification["categories"]),
            "standardized_summary": classification["standardized_summary"],
            "source_url": row.get("source_url", ""),
            "data_quality_notes": data_quality_notes
        })

    print(f"Loaded {len(rows)} manual historical rows.")
    return rows

def standardize_date(value):
    """
    Convert mixed date formats to YYYY-MM-DD.
    Examples:
    May 7, 2026 -> 2026-05-07
    Jul 9, 2014 -> 2014-07-09
    2026-05-07 -> 2026-05-07
    2026-05-07T15:20:00Z -> 2026-05-07
    """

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

def main():
    apps = pd.read_csv("app_list.csv")
    rows = []

    for _, row in apps.iterrows():
        app_name = row["app_name"]
        category = row["category"]
        ios_country = row.get("ios_country", "ca")
        android_country = row.get("android_country", "ca")
        ios_app_id = row.get("ios_app_id", "")
        android_package = row.get("android_package", "")
        developer = row.get("developer", "")
        initial_release_date = row.get("initial_release_date", "")

        print(f"Collecting iOS version history for {app_name}")

        ios_rows = collect_ios_history_playwright(
            app_name=app_name,
            category=category,
            country=ios_country,
            app_store_id=ios_app_id,
            developer=developer,
            initial_release_date=initial_release_date,
            max_versions=30,
            headless=True
        )

        rows.extend(ios_rows)
        time.sleep(2)

        print(f"Collecting Android current metadata for {app_name}")

        android_row = collect_android_current(
            app_name=app_name,
            category=category,
            country=android_country,
            package_name_from_csv=android_package,
            fallback_developer=developer,
            fallback_initial_release_date=initial_release_date
        )

        rows.append(android_row)
        time.sleep(1)

        uptodown_versions_url = row.get("uptodown_versions_url", "")

        if isinstance(uptodown_versions_url, str) and uptodown_versions_url.strip():
            print(f"Collecting Android Uptodown history for {app_name}")

            android_history_rows = collect_android_history_uptodown(
                app_name=app_name,
                category=category,
                developer=developer,
                initial_release_date=initial_release_date,
                uptodown_versions_url=uptodown_versions_url,
                max_versions=30,
            )

            rows.extend(android_history_rows)
            time.sleep(1)

    manual_rows = load_manual_historical_rows()
    rows.extend(manual_rows)

    df = pd.DataFrame(rows, columns=COLUMNS)
    df["release_date"] = df["release_date"].apply(standardize_date)
    df["initial_release_date"] = df["initial_release_date"].apply(standardize_date)

    df = df.drop_duplicates(
        subset=["app_name", "platform", "version_number", "release_date", "source_url"],
        keep="first"
    )

    os.makedirs("output", exist_ok=True)
    write_excel(df, "output/mobile_app_update_history.xlsx")

    print("Done. Excel saved to output/mobile_app_update_history.xlsx")


if __name__ == "__main__":
    main()