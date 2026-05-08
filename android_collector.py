from datetime import datetime

from google_play_scraper import app as google_play_app
from google_play_scraper import search as google_play_search

from classifier import classify_release_notes, normalize_release_notes


def normalize_android_date(value):
    """
    Convert Google Play updated timestamp into YYYY-MM-DD when possible.
    google-play-scraper may return timestamp values.
    """

    if value is None:
        return ""

    try:
        if isinstance(value, int):
            if value > 10**12:
                return datetime.fromtimestamp(value / 1000).strftime("%Y-%m-%d")
            if value > 10**9:
                return datetime.fromtimestamp(value).strftime("%Y-%m-%d")
            return str(value)

        return str(value)

    except Exception:
        return str(value)


def find_android_package(app_name, country="ca"):
    """
    Search Google Play package name by app name.
    This is only a fallback. Prefer using android_package from app_list.csv.
    """

    results = google_play_search(
        app_name,
        lang="en",
        country=country,
        n_hits=5
    )

    if not results:
        return None

    return results[0]["appId"]


def failed_row(app_name, platform, category, note):
    return {
        "app_name": app_name,
        "platform": platform,
        "developer": "",
        "app_category": category,
        "version_number": "",
        "release_date": "",
        "is_current_version": "",
        "initial_release_date": "",
        "raw_release_notes": "",
        "standardized_update_categories": "",
        "standardized_summary": "",
        "source_url": "",
        "data_quality_notes": note
    }


def collect_android_current(
    app_name,
    category,
    country="ca",
    package_name_from_csv="",
    fallback_developer="",
    fallback_initial_release_date=""
):
    """
    Collect current Android app metadata from Google Play.
    This gives current metadata, not full historical Android version records.
    """

    try:
        package_name = str(package_name_from_csv).strip()

        if not package_name or package_name.lower() in ["nan", "none", "null"]:
            package_name = find_android_package(app_name, country=country)

        if not package_name:
            raise ValueError("No Android package found")

        details = google_play_app(
            package_name,
            lang="en",
            country=country
        )

        version = details.get("version", "")
        release_date = normalize_android_date(details.get("updated"))
        developer = details.get("developer", "") or fallback_developer
        release_notes = normalize_release_notes(details.get("recentChanges"))
        source_url = details.get("url", "")
        initial_release_date = details.get("released", "") or fallback_initial_release_date

        classification = classify_release_notes(
            app_name=app_name,
            platform="Android",
            version=version,
            release_notes=release_notes
        )

        data_quality_note = (
            "Current Android metadata collected from Google Play. "
            "Full historical Android version records require manual or third party supplementation. "
        )

        if version == "Varies with device":
            data_quality_note += (
                "Google Play reports version as Varies with device. "
                "Exact Android version number may require APKMirror or another version archive. "
            )

        if release_notes == "Not available":
            data_quality_note += (
                "Google Play did not provide detailed release notes for this version. "
            )

        data_quality_note += classification["data_quality_note"]

        return {
            "app_name": app_name,
            "platform": "Android",
            "developer": developer,
            "app_category": category,
            "version_number": version,
            "release_date": release_date,
            "is_current_version": "Yes",
            "initial_release_date": initial_release_date,
            "raw_release_notes": release_notes,
            "standardized_update_categories": "; ".join(classification["categories"]),
            "standardized_summary": classification["standardized_summary"],
            "source_url": source_url,
            "data_quality_notes": data_quality_note
        }

    except Exception as e:
        return failed_row(
            app_name,
            "Android",
            category,
            f"Android collection failed: {str(e)}"
        )