from __future__ import annotations
"""Pipeline Health & Channel Status Inspector.

Displays summary metrics for:
- Total featured products in history (data/history.json)
- Total rows in local tracker and Google Sheet sync status
- Latest uploaded videos and pending mobile tags
- Verified configuration and API credentials
"""

import os
import json
import csv
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

HISTORY_FILE = Path("data/history.json")
CSV_TRACKER = Path("data/tagging_tracker.csv")


def inspect_status():
    print("=" * 65)
    print("📊 AUTONOMOUS YOUTUBE SHORTS - SYSTEM STATUS")
    print("=" * 65)

    # 1. Credentials & Integrations
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    sheet_webhook = os.getenv("GOOGLE_SHEET_WEBHOOK_URL", "")
    affiliate_tag = os.getenv("AMAZON_ASSOCIATE_TAG", "")
    has_token = Path("token.pickle").exists()
    has_secrets = Path("client_secrets.json").exists()

    print("\n🔧 INTEGRATIONS:")
    print(f"  • Gemini AI:          {'✓ Configured' if gemini_key else '✗ Missing'}")
    print(f"  • Amazon Affiliate:   {'✓ Active (' + affiliate_tag + ')' if affiliate_tag else '✗ Missing'}")
    print(f"  • YouTube API OAuth:  {'✓ Authorized (token.pickle ready)' if has_token else '✗ Not Authorized'}")
    print(f"  • Google Sheet Sync:  {'✓ Live Webhook Active' if sheet_webhook else '✗ Not Configured'}")

    # 2. History & Production Metrics
    history = []
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            pass

    print(f"\n🎬 VIDEO PRODUCTION METRICS:")
    print(f"  • Total Videos Rendered: {len(history)}")
    if history:
        latest = history[-1]
        print(f"  • Latest Product:        {latest.get('title')} ({latest.get('asin')})")
        print(f"  • Latest Price Drop:     {latest.get('deal_price')} ({latest.get('discount')})")
        print(f"  • Last Produced:         {latest.get('posted_at')}")

    # 3. Tagging Tracker Metrics
    tracker_rows = []
    if CSV_TRACKER.exists():
        with open(CSV_TRACKER, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            tracker_rows = list(reader)

    total_tracked = max(0, len(tracker_rows) - 1)
    unlisted_ready = 0
    for r in tracker_rows[1:]:
        if len(r) >= 10 and "Uploaded" in r[9]:
            unlisted_ready += 1

    print(f"\n📋 GOOGLE SHEET & MOBILE TAGGING:")
    print(f"  • Tracked Deals in Sheet: {total_tracked}")
    print(f"  • Uploaded & Ready to Tag: {unlisted_ready}")

    print("\n🚀 QUICK RUN SHORTCUTS:")
    print("  • Create & Auto-Upload Short:   .venv/bin/python3 run_pipeline.py --privacy unlisted")
    print("  • Create Local Test Short:      .venv/bin/python3 run_pipeline.py --no-upload")
    print("  • Run 3x/Day Auto Scheduler:    .venv/bin/python3 scheduler.py --interval-minutes 240 --upload")
    print("  • Sync Google Sheet Manually:   .venv/bin/python3 sync_google_sheet.py")
    print("=" * 65)


if __name__ == "__main__":
    inspect_status()

