import pandas as pd


def make_summary_sheet():
    summary_text = """
Approach:
I selected 10 popular mobile apps across social media, shopping, transportation, food delivery, finance, productivity, communication, browsers, and entertainment. I used a mixed data collection workflow. For iOS, I used Playwright to open the App Store Version History modal and collect visible version history records. For Android, I used Google Play metadata for current version information. I supplemented longer historical records manually from public sources such as official changelog pages, APKMirror, AppFollow, AppSliced, and developer release notes where available. I then used an OpenAI API assisted classification step with a keyword based fallback to standardize update categories and summaries.

Time series patterns:
High frequency apps such as Instagram had many iOS version observations within a short calendar window, and most release notes used generic maintenance language. Apps with official changelog archives, such as Zoom, Firefox, Chrome, and Notion, were more likely to provide multi year historical records and more feature specific release notes. Shopping, finance, and productivity apps were more likely to mention payments, account safety, UI changes, AI features, or product functionality.

Challenges:
Historical coverage varied by app and platform. The App Store Version History modal usually exposed only a limited number of recent iOS versions. Google Play generally provided current Android metadata but not a complete historical changelog. Android historical records often required third party archives such as APKMirror, where release notes were sometimes generic or unavailable. For this reason, I marked missing or incomplete information in the data quality notes field.
"""

    return pd.DataFrame({
        "section": ["Summary"],
        "content": [summary_text.strip()]
    })


def write_excel(df, output_path):
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Update_History", index=False)
        make_summary_sheet().to_excel(writer, sheet_name="Summary", index=False)