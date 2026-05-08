from playwright.sync_api import sync_playwright
import re
import pandas as pd

START_URL = "https://www.apkmirror.com/uploads/?appcategory=amazon-shopping"
OUTPUT = "amazon_apkmirror_versions.csv"

APP_NAME = "Amazon Shopping"
PLATFORM = "Android"
DEVELOPER = "Amazon Mobile LLC"
APP_CATEGORY = "Shopping"
INITIAL_RELEASE_DATE = "2008-12-03"


def standardize_date(text):
    text = str(text).strip()
    text = re.sub(r"\s+GMT[+-]\d{4}", "", text)

    try:
        return pd.to_datetime(text).strftime("%Y-%m-%d")
    except Exception:
        return text


def parse_rows_from_page(text, page_url):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    rows = []

    version_pattern = re.compile(
        r"Amazon Shopping\s+([0-9]+(?:\.[0-9]+)+)\s+by\s+Amazon Mobile LLC"
    )
    date_pattern = re.compile(
        r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}"
    )

    for i, line in enumerate(lines):
        match = version_pattern.search(line)
        if not match:
            continue

        version_number = match.group(1)
        release_date = ""

        for j in range(i + 1, min(i + 8, len(lines))):
            if date_pattern.search(lines[j]):
                release_date = standardize_date(lines[j])
                break

        rows.append({
            "app_name": APP_NAME,
            "platform": PLATFORM,
            "developer": DEVELOPER,
            "app_category": APP_CATEGORY,
            "version_number": version_number,
            "release_date": release_date,
            "is_current_version": "No",
            "initial_release_date": INITIAL_RELEASE_DATE,
            "raw_release_notes": "Not available",
            "standardized_update_categories": "Other",
            "standardized_summary": "No detailed release notes available.",
            "source_url": page_url,
            "data_quality_notes": (
                "Android historical version and date collected from APKMirror uploads page; "
                "detailed release notes unavailable from this list page."
            )
        })

    return rows


def click_next_page(page):
    candidates = [
        page.get_by_text("Next", exact=True),
        page.locator("a[rel='next']"),
        page.locator("a:has-text('Next')"),
        page.locator(".pagination a:has-text('Next')"),
    ]

    for locator in candidates:
        try:
            count = locator.count()
            for i in range(count):
                item = locator.nth(i)
                if item.is_visible():
                    item.scroll_into_view_if_needed(timeout=3000)
                    page.wait_for_timeout(500)
                    item.click(timeout=5000)
                    page.wait_for_timeout(3000)
                    return True
        except Exception:
            pass

    return False


def main():
    all_rows = []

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

        page.goto(START_URL, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(5000)

        max_pages = 5

        for page_num in range(1, max_pages + 1):
            current_url = page.url
            print(f"Parsing page {page_num}: {current_url}")

            text = page.inner_text("body")
            rows = parse_rows_from_page(text, current_url)
            print(f"Rows on page {page_num}: {len(rows)}")
            all_rows.extend(rows)

            if page_num == max_pages:
                break

            moved = click_next_page(page)
            if not moved:
                print("No next page found.")
                break

        browser.close()

    df = pd.DataFrame(all_rows)

    df = df.drop_duplicates(
        subset=["app_name", "platform", "version_number", "release_date"],
        keep="first"
    )

    df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")

    print(f"Saved {len(df)} rows to {OUTPUT}")
    print(df[["version_number", "release_date", "source_url"]].head(30))


if __name__ == "__main__":
    main()