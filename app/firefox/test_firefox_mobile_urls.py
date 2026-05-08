from playwright.sync_api import sync_playwright

VERSIONS = ["150.0", "149.0", "148.0", "147.0", "146.0"]

URL_PATTERNS = {
    "iOS": "https://www.firefox.com/en-US/firefox/ios/{version}/releasenotes/",
    "Android": "https://www.firefox.com/en-US/firefox/android/{version}/releasenotes/",
}


def page_exists(page, url):
    try:
        response = page.goto(url, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2000)

        if response is None:
            return False, ""

        status = response.status
        text = page.inner_text("body")

        if status >= 400:
            return False, text

        bad_signals = [
            "Page Not Found",
            "404",
            "Oops",
            "not found",
        ]

        if any(signal.lower() in text.lower() for signal in bad_signals):
            return False, text

        return True, text

    except Exception as e:
        return False, str(e)


def main():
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

        for version in VERSIONS:
            for platform, pattern in URL_PATTERNS.items():
                url = pattern.format(version=version)
                ok, text = page_exists(page, url)

                print("\n---")
                print(platform, version)
                print(url)
                print("exists:", ok)
                print(text[:500])

        browser.close()


if __name__ == "__main__":
    main()