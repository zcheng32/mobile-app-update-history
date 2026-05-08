import requests
from bs4 import BeautifulSoup

URL = "https://spotify.en.uptodown.com/android/versions"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

resp = requests.get(URL, headers=headers, timeout=30)
print("status:", resp.status_code)
print("url:", resp.url)

soup = BeautifulSoup(resp.text, "lxml")
text = soup.get_text("\n", strip=True)

print(text[:4000])