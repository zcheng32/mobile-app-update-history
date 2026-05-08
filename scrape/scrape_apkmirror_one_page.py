from playwright.sync_api import sync_playwright
import re
import pandas as pd
import argparse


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


def standardize_date(text):
    """
    Convert APKMirror date strings to YYYY-MM-DD.

    Examples:
    April 28, 2026 GMT-0700 -> 2026-04-28
    April 28, 2026 PDT -> 2026-04-28
    March 2, 2026 PST -> 2026-03-02
    """
    if text is None:
        return ""

    text = str(text).strip()

    if text == "" or text.lower() in ["nan", "none", "null", "not available"]:
        return ""

    # Remove timezone suffixes
    text = re.sub(r"\s+GMT[+-]\d{4}", "", text)
    text = re.sub(r"\s+(PDT|PST|EDT|EST|CDT|CST|MDT|MST|UTC)$", "", text)

    try:
        parsed = pd.to_datetime(text, errors="coerce")
        if pd.isna(parsed):
            return text
        return parsed.strftime("%Y-%m-%d")
    except Exception:
        return text

def build_apkmirror_detail_url(app_slug, developer_slug, version_number):
    version_slug = str(version_number).replace(".", "-")
    return f"https://www.apkmirror.com/apk/{developer_slug}/{app_slug}/{app_slug}-{version_slug}-release/"

def parse_apkmirror_uploads_page(
    text,
    page_url,
    app_name,
    developer,
    app_category,
    initial_release_date,
):
    """
    Parse one APKMirror uploads page.

    Expected pattern:
    Amazon Shopping 32.9.0.100 by Amazon Mobile LLC
    April 28, 2026 GMT-0700
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    rows = []

    version_pattern = re.compile(
        rf"{re.escape(app_name)}\s+([0-9]+(?:\.[0-9]+)+)\s+by\s+{re.escape(developer)}"
    )

    date_pattern = re.compile(
        r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}"
    )

    for i, line in enumerate(lines):
        version_match = version_pattern.search(line)

        if not version_match:
            continue

        version_number = version_match.group(1)
        release_date = ""

        # Date usually appears near the version line
        for j in range(i + 1, min(i + 10, len(lines))):
            if date_pattern.search(lines[j]):
                release_date = standardize_date(lines[j])
                break

        detail_url = build_apkmirror_detail_url(
            developer_slug="amazon-mobile-llc",
            app_slug="amazon-shopping",
            version_number=version_number,
        )

        rows.append({
            "app_name": app_name,
            "platform": "Android",
            "developer": developer,
            "app_category": app_category,
            "version_number": version_number,
            "release_date": release_date,
            "is_current_version": "No",
            "initial_release_date": standardize_date(initial_release_date),
            "raw_release_notes": "Not available",
            "standardized_update_categories": "Other",
            "standardized_summary": "No detailed release notes available.",
            "source_url": detail_url,
            "data_quality_notes": (
                "Android historical version and date collected from APKMirror uploads page; "
                "source URL points to the corresponding APKMirror version detail page. "
                "Detailed release notes were not collected from the list page."
            ),
        })

    return rows


def scrape_one_page(
    url,
    app_name,
    developer,
    app_category,
    initial_release_date,
    output_file,
):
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

        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(5000)

        input("If APKMirror asks for verification, finish it in the browser, then press Enter here to continue...")

        text = page.inner_text("body")

        # Only scrape the current page.
        # No next page, no popup handling, no ad closing.
        text = page.inner_text("body")
        current_url = page.url

        browser.close()

    rows = parse_apkmirror_uploads_page(
        text=text,
        page_url=current_url,
        app_name=app_name,
        developer=developer,
        app_category=app_category,
        initial_release_date=initial_release_date,
    )

    df = pd.DataFrame(rows)

    if df.empty:
        print("No rows parsed. Check app_name/developer spelling or page format.")
        return

    for col in COLUMNS:
        if col not in df.columns:
            df[col] = ""

    df = df[COLUMNS]

    df = df.drop_duplicates(
        subset=["app_name", "platform", "version_number", "release_date"],
        keep="first",
    )

    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    print(f"Saved {len(df)} rows to {output_file}")
    print(df[["version_number", "release_date"]].head(30))


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--url", required=True)
    parser.add_argument("--app_name", default="Amazon Shopping")
    parser.add_argument("--developer", default="Amazon Mobile LLC")
    parser.add_argument("--category", default="Shopping")
    parser.add_argument("--initial_release_date", default="2008-12-03")
    parser.add_argument("--output", default="apkmirror_one_page_versions.csv")

    args = parser.parse_args()

    scrape_one_page(
        url=args.url,
        app_name=args.app_name,
        developer=args.developer,
        app_category=args.category,
        initial_release_date=args.initial_release_date,
        output_file=args.output,
    )


if __name__ == "__main__":
    main()