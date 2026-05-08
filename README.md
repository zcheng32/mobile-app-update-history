# Mobile App Update History Collection

This repository contains a semi automated workflow for collecting, cleaning, and standardizing mobile app update history data for popular iOS and Android apps.

## Project goal

The goal of this project is to collect version and update history information for 10 popular mobile apps and their corresponding iOS and Android versions. Each row in the final dataset represents one app platform version observation.

The final spreadsheet includes fields such as app name, platform, developer, category, version number, release date, current version status, release notes, standardized update category, standardized summary, source URL, and data quality notes.

## Apps and platforms

The dataset covers apps across several categories, including:

- Social media
- Shopping
- Transportation
- Food delivery
- Finance
- Productivity
- Communication
- Browsers
- Entertainment

Examples include Instagram, Amazon Shopping, Uber, DoorDash, PayPal, Notion, Zoom, Firefox, Google Chrome, Spotify, and Slack.

## Data collection approach

I used a mixed automated and manual data collection workflow.

For iOS apps, I used Playwright browser automation to open App Store pages, interact with the Version History modal, and collect visible version records including version number, release date, and release notes.

For Android apps, I collected current metadata from Google Play and supplemented historical Android version numbers and dates using public archive sources such as Uptodown and APKMirror where available.

For apps with higher quality official release note archives, such as Zoom, Firefox, and Slack, I used official platform specific or platform labeled release note pages to extract structured iOS and Android update records.

Release notes were standardized into categories such as bug fixes, UI changes, AI related features, payments, personalization, security, and new product features using an OpenAI API assisted classifier with keyword based fallback rules.

## Main files

- `collect_updates.py`  
  Main workflow for collecting app update records and exporting the final dataset.

- `classifier.py`  
  Standardizes raw release notes into update categories and short summaries using the OpenAI API, with keyword fallback rules.

- `ios_collector.py`  
  Uses Playwright to collect iOS App Store Version History records.

- `android_collector.py`  
  Collects current Android app metadata from Google Play.

- `android_uptodown_collector.py`  
  Collects Android historical version numbers and dates from Uptodown where available.

- `excel_writer.py`  
  Writes the final cleaned dataset and summary sheet to Excel.

- `app/zoom/`  
  Scripts and extracted records for Zoom official release notes.

- `app/firefox/`  
  Scripts and extracted records for Firefox iOS and Android release notes.

- `app/slack/`  
  Scripts and extracted records for Slack release notes if used.

- `app_list.csv`  
  Input list of selected apps and metadata.

- `manual_historical_updates.csv`  
  Manually verified historical records from sources such as APKMirror or official changelogs.

## Output

The main output is an Excel spreadsheet with:

- `Update_History` sheet: one row per app platform version observation
- `Summary` sheet: approach, time series patterns, and data quality limitations

## Notes on data quality

Historical coverage varies by app and platform. The App Store Version History modal usually exposes only recent iOS version records. Google Play generally provides current Android metadata but not complete historical changelogs. Uptodown and APKMirror can help recover Android historical version numbers and dates, but detailed release notes are often unavailable.

Some official release note pages contain richer feature descriptions and longer histories, while app store metadata is often generic. Data quality notes are included in the dataset to indicate source limitations, missing release notes, generic descriptions, and third party archive records.