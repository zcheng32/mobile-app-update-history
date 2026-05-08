import re
import time
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.apkmirror.com"

APP_NAME = "Amazon Shopping"
APP_CATEGORY = "Shopping"
DEVELOPER = "Amazon Mobile LLC"
INITIAL_RELEASE_DATE = "2008-12-03"
APKMIRROR_URL = "https://www.apkmirror.com/apk/amazon-mobile-llc/amazon-shopping/"


def get_headers():
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }


def extract_release_links(app_page_url, max_versions=5):
    response = requests.get(app_page_url, headers=get_headers(), timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")

    links = []

    for a in soup.find_all("a", href=True):
        href = a["href"]

        if "/apk/" not in href:
            continue

        if "-release/" not in href:
            continue

        full_url = href if href.startswith("http") else BASE_URL + href

        if full_url not in links:
            links.append(full_url)

    return links[:max_versions]


def extract_between(lines, start_markers, stop_markers):
    capture = False
    collected = []

    for line in lines:
        clean = line.strip()
        upper = clean.upper()

        if not capture and any(marker in upper for marker in start_markers):
            capture = True
            continue

        if capture and any(marker in upper for marker in stop_markers):
            break

        if capture and clean:
            collected.append(clean)

    return " ".join(collected).strip()


def parse_detail_page(detail_url):
    response = requests.get(detail_url, headers=get_headers(), timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")
    text = soup.get_text("\n", strip=True)
    lines = [line.strip() for line in text.split("\n") if line.strip()]

    title = soup.title.string if soup.title else ""

    version_number = ""
    version_match = re.search(r"(\d+(?:\.\d+){1,5})", title)
    if version_match:
        version_number = version_match.group(1)

    release_date = ""
    date_match = re.search(
        r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s+\d{4}",
        text
    )
    if date_match:
        release_date = date_match.group(0)

    raw_release_notes = extract_between(
        lines,
        start_markers=["WHAT'S NEW", "WHATS NEW"],
        stop_markers=[
            "DESCRIPTION",
            "DOWNLOAD",
            "ALL RELEASES",
            "VARIANTS",
            "COMMENTS",
            "APK NOTES",
            "APP INFORMATION"
        ]
    )

    if not raw_release_notes:
        raw_release_notes = "Not available"

    return {
        "version_number": version_number,
        "release_date": release_date,
        "raw_release_notes": raw_release_notes,
        "source_url": detail_url,
    }


def main():
    print("Testing APKMirror scraping for:", APP_NAME)

    links = extract_release_links(APKMIRROR_URL, max_versions=5)

    print("Release links found:", len(links))
    for link in links:
        print(link)

    print("\nParsing detail pages...\n")

    rows = []

    for link in links:
        item = parse_detail_page(link)

        row = {
            "app_name": APP_NAME,
            "platform": "Android",
            "developer": DEVELOPER,
            "app_category": APP_CATEGORY,
            "version_number": item["version_number"],
            "release_date": item["release_date"],
            "is_current_version": "No",
            "initial_release_date": INITIAL_RELEASE_DATE,
            "raw_release_notes": item["raw_release_notes"],
            "source_url": item["source_url"],
        }

        rows.append(row)
        time.sleep(2)

    print("Rows parsed:", len(rows))

    for row in rows:
        print("\n---")
        print("version_number:", row["version_number"])
        print("release_date:", row["release_date"])
        print("raw_release_notes:", row["raw_release_notes"][:300])
        print("source_url:", row["source_url"])


if __name__ == "__main__":
    main()