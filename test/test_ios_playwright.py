from playwright.sync_api import sync_playwright
import re

url = "https://apps.apple.com/ca/app/instagram/id389801252"


def parse_version_history(text):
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
            release_date = history_lines[i]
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


with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)

    page = browser.new_page(
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"
    )

    page.goto(url, wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(3000)

    # 先滚到 What's New 附近
    page.mouse.wheel(0, 2600)
    page.wait_for_timeout(1000)

    # 尝试点击可见的 What's New 区域
    clicked = False

    try:
        whats_new = page.get_by_text("What’s New", exact=True)
        whats_new.click(timeout=5000)
        clicked = True
        print("Clicked What's New text")
    except Exception as e:
        print("Could not click What's New text:", e)

    # 如果点标题不行，就用坐标点一下页面中间偏左位置
    if not clicked:
        try:
            page.mouse.click(430, 535)
            clicked = True
            print("Clicked by coordinates")
        except Exception as e:
            print("Coordinate click failed:", e)

    page.wait_for_timeout(3000)

    text = page.inner_text("body")

    browser.close()


rows = parse_version_history(text)

print("Rows found:", len(rows))

for row in rows[:15]:
    print(row)