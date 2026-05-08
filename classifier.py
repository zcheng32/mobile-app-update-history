import os
import json
from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def normalize_release_notes(release_notes):
    if release_notes is None:
        return "Not available"

    text = str(release_notes).strip()

    if text == "" or text.lower() in ["nan", "none", "null"]:
        return "Not available"

    return text


def classify_release_notes(app_name, platform, version, release_notes):
    """
    Classify release notes with OpenAI API.
    If API fails, use keyword fallback.
    """

    release_notes = normalize_release_notes(release_notes)

    prompt = f"""
Classify this mobile app update record.

App name: {app_name}
Platform: {platform}
Version: {version}
Release notes:
{release_notes}

Allowed categories:
Bug fixes / performance improvements
UI / design changes
Privacy / data policy changes
AI-related features
Payments / monetization
Personalization / recommendations
Security / account safety
SDK / API / developer integration
New product feature
Other

Return JSON only with:
categories: list of strings
standardized_summary: one short standardized sentence under 15 words, written for later variable coding
data_quality_note: one short sentence

Do not mention the app name unless necessary. Use standardized phrases such as:
Routine bug fix and performance update.
Feature update adding or improving product functionality.
Payment related update.
Security and account safety update.
No detailed release notes available.
"""

    try:
        response = client.responses.create(
            model="gpt-5.4-mini",
            input=prompt,
            text={
                "format": {
                    "type": "json_object"
                }
            }
        )

        result = json.loads(response.output_text)

        if "categories" not in result:
            raise ValueError("API response missing categories")

        if "standardized_summary" not in result:
            raise ValueError("API response missing standardized_summary")

        if "data_quality_note" not in result:
            raise ValueError("API response missing data_quality_note")

        return result

    except Exception as e:
        print("OpenAI API classification failed:", e)
        return keyword_classify_release_notes(release_notes)


def keyword_classify_release_notes(release_notes):
    release_notes = normalize_release_notes(release_notes)
    notes = release_notes.lower()

    categories = []

    if any(x in notes for x in ["bug", "fix", "performance", "stability", "crash", "smooth", "improve"]):
        categories.append("Bug fixes / performance improvements")

    if any(x in notes for x in ["design", "interface", "ui", "layout", "redesign", "shortcut"]):
        categories.append("UI / design changes")

    if any(x in notes for x in ["privacy", "permission", "data policy", "tracking"]):
        categories.append("Privacy / data policy changes")

    if any(x in notes for x in ["ai", "assistant", "generate", "chatbot", "intelligent"]):
        categories.append("AI-related features")

    if any(x in notes for x in ["payment", "checkout", "subscription", "price", "purchase"]):
        categories.append("Payments / monetization")

    if any(x in notes for x in ["security", "safe", "account", "login", "password", "protect"]):
        categories.append("Security / account safety")

    if any(x in notes for x in ["recommend", "personalized", "personalization", "discover"]):
        categories.append("Personalization / recommendations")

    if any(x in notes for x in ["new", "feature", "introducing", "now you can", "added"]):
        categories.append("New product feature")

    if not categories:
        categories.append("Other")

    if release_notes == "Not available":
        summary = "No detailed release notes available."
    elif categories == ["Bug fixes / performance improvements"]:
        summary = "Routine bug fix and performance update."
    elif "New product feature" in categories and "Bug fixes / performance improvements" in categories:
        summary = "Feature update plus routine bug fixes."
    elif "New product feature" in categories:
        summary = "Feature update adding or improving product functionality."
    elif "Payments / monetization" in categories:
        summary = "Payment related update."
    elif "Security / account safety" in categories:
        summary = "Security and account safety update."
    elif "AI-related features" in categories:
        summary = "AI related feature update."
    elif "UI / design changes" in categories:
        summary = "UI or design related update."
    else:
        summary = "General app update based on available notes."

    return {
        "categories": categories,
        "standardized_summary": summary,
        "data_quality_note": "Classification used keyword based fallback rules."
    }