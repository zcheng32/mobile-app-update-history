from playwright.sync_api import sync_playwright

URL = "https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0061222"
OUTPUT_FILE = "zoom_raw.txt"


def scroll_down(page, rounds=80, distance=1800, pause_ms=700):
    for i in range(rounds):
        page.mouse.wheel(0, distance)
        page.wait_for_timeout(pause_ms)

        if (i + 1) % 10 == 0:
            text_len = len(page.inner_text("body"))
            print(f"Scrolled {i + 1}/{rounds}, current text length: {text_len}")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)

        page = browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1400, "height": 900},
            locale="en-US",
        )

        page.goto(URL, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(8000)

        scroll_down(page, rounds=35, distance=1800, pause_ms=700)

        text = page.inner_text("body")

        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(text)

        print(f"Saved {len(text)} characters to {OUTPUT_FILE}")
        print(text[:2000])

        browser.close()


if __name__ == "__main__":
    main()