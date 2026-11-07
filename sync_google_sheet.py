from __future__ import annotations
"""Sync existing data/tagging_tracker.csv to Google Sheets via Webhook or direct upload."""

import os
import csv
import sys
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()

CSV_PATH = Path("data/tagging_tracker.csv")


def sync_all():
    webhook_url = os.getenv("GOOGLE_SHEET_WEBHOOK_URL")
    if not webhook_url:
        print("❌ Error: GOOGLE_SHEET_WEBHOOK_URL is not set in .env")
        print("\nSetup instructions:")
        print("1. Open Google Sheets -> Extensions -> Apps Script")
        print("2. Paste code from: pipeline/google_sheets_apps_script.js")
        print("3. Deploy as Web App (Access: Anyone) and paste the URL into .env:")
        print("   GOOGLE_SHEET_WEBHOOK_URL=\"https://script.google.com/macros/s/.../exec\"")
        sys.exit(1)

    if not CSV_PATH.exists():
        print(f"❌ No CSV tracker found at {CSV_PATH}")
        sys.exit(1)

    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    if len(rows) <= 1:
        print("Tracker is empty.")
        return

    print(f"Syncing {len(rows) - 1} records to Google Sheet...")
    success = 0
    for r in rows[1:]:
        if len(r) >= 10:
            payload = {
                "timestamp": r[0],
                "title": r[1],
                "asin": r[2],
                "deal_price": r[3],
                "original_price": r[4],
                "discount": r[5],
                "affiliate_url": r[6],
                "yt_url": r[7],
                "studio_edit_url": r[8],
                "status": r[9],
            }
            try:
                resp = requests.post(webhook_url, json=payload, allow_redirects=True, timeout=15)
                if resp.status_code in [200, 302] and "Access denied" not in resp.text:
                    print(f"  ✓ Synced {payload['asin']} ({payload['title'][:25]})")
                    success += 1
                else:
                    if "Access denied" in resp.text:
                        print(f"  ✗ Failed {payload['asin']}: 403 Access Denied (Need to set 'Who has access' to 'Anyone')")
                    else:
                        print(f"  ✗ Failed {payload['asin']}: HTTP {resp.status_code}")
            except Exception as e:
                print(f"  ✗ Failed {payload['asin']}: {e}")

    print(f"\n🎉 Finished: {success}/{len(rows) - 1} records synced to Google Sheets!")


if __name__ == "__main__":
    sync_all()

