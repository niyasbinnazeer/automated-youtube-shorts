from __future__ import annotations
"""Real-Time Product Tagging & Deal Tracker (Google Sheets / CSV / Markdown).

Automatically records every uploaded Short with:
- Timestamp
- Product Name
- ASIN / Quick Tag Search Keyword (1-click copy for YouTube Studio mobile app)
- Direct Amazon Affiliate Link (dealcircuit08-21)
- Direct YouTube Video URL & YouTube Studio Mobile Direct Edit Link
- Status
"""

import os
import csv
import json
import urllib.parse
import requests
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv

from pipeline.url_cleaner import get_clean_affiliate_url

load_dotenv()

DATA_DIR = Path("data")
CSV_TRACKER = DATA_DIR / "tagging_tracker.csv"
MD_TRACKER = DATA_DIR / "tagging_tracker.md"


def log_deal_to_trackers(
    title: str,
    asin: str,
    deal_price: str,
    original_price: str,
    discount: str,
    affiliate_url: str,
    video_id: str = "",
    status: str = "Unlisted (Ready to Tag)",
    pinned_comment: str = "",
) -> None:
    """Appends uploaded deal to CSV, Markdown, and live Google Sheets with deduplication."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    yt_url = f"https://youtube.com/shorts/{video_id}" if video_id else "N/A"
    studio_edit_url = f"https://studio.youtube.com/video/{video_id}/edit" if video_id else "N/A"

    clean_aff_url = get_clean_affiliate_url(affiliate_url or asin)

    if not pinned_comment and clean_aff_url:
        pinned_comment = (
            f"🔥 DEAL LINK ({discount}): {clean_aff_url}\n"
            f"⏰ Flash price verified at upload! Tap 'View Products' on screen or use the link above.\n"
            f"🔔 Subscribe for 3 daily Amazon price crashes!"
        )

    wa_text = (
        f"🔥 *DEAL ALERT: {discount}!* 🔥\n\n"
        f"📦 *{title}*\n"
        f"💰 *Deal Price:* {deal_price}" + (f" ~{original_price}~" if original_price else "") + "\n\n"
        f"🛒 *Buy on Amazon:* {clean_aff_url}\n\n"
        f"⚠️ Price drops are limited-time! Grab before stock ends."
    )
    wa_share_url = f"https://api.whatsapp.com/send?text={urllib.parse.quote(wa_text)}"

    headers = [
        "Timestamp",
        "Product Title",
        "ASIN (Tag Search Key)",
        "Deal Price",
        "MRP",
        "Discount",
        "Amazon Affiliate Link",
        "YouTube Video Link",
        "YouTube Studio Edit Link",
        "Tagging Status",
        "Ready Pinned Comment",
        "WhatsApp 1-Click Share",
    ]

    new_row = [
        timestamp,
        title,
        asin,
        deal_price,
        original_price,
        discount,
        clean_aff_url,
        yt_url,
        studio_edit_url,
        status,
        pinned_comment,
        wa_share_url,
    ]

    # 1. Update CSV with deduplication
    existing_rows = []
    asin_found = False
    if CSV_TRACKER.exists():
        with open(CSV_TRACKER, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            existing_rows = list(reader)

    if not existing_rows:
        existing_rows.append(headers)

    # Check if ASIN already exists in tracker, update if so, else append
    updated_rows = [existing_rows[0]]  # Header
    for r in existing_rows[1:]:
        if len(r) > 2 and r[2].strip() == asin.strip():
            # Update existing row with latest video_id, status, and pinned comment
            r[7] = yt_url if yt_url != "N/A" else r[7]
            r[8] = studio_edit_url if studio_edit_url != "N/A" else r[8]
            r[9] = status
            if len(r) > 10:
                r[10] = pinned_comment
            else:
                r.append(pinned_comment)
            asin_found = True
        updated_rows.append(r)

    if not asin_found:
        updated_rows.append(new_row)

    with open(CSV_TRACKER, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(updated_rows)

    # 2. Update Markdown Table for direct viewing in Antigravity
    _update_markdown_tracker()
    print(f"✓ Local Tagging Tracker updated: {CSV_TRACKER} & {MD_TRACKER}")

    # 3. Auto-sync to live Google Sheet (if webhook configured)
    sync_to_google_sheet({
        "timestamp": timestamp,
        "title": title,
        "asin": asin,
        "deal_price": deal_price,
        "original_price": original_price,
        "discount": discount,
        "affiliate_url": clean_aff_url,
        "yt_url": yt_url,
        "studio_edit_url": studio_edit_url,
        "status": status,
        "pinned_comment": pinned_comment,
        "whatsapp_share_url": wa_share_url,
    })


def sync_to_google_sheet(deal_data: Dict[str, Any]) -> bool:
    """Sends deal payload to Google Sheets via Apps Script Webhook."""
    webhook_url = os.getenv("GOOGLE_SHEET_WEBHOOK_URL")
    if not webhook_url:
        return False

    try:
        resp = requests.post(webhook_url, json=deal_data, allow_redirects=True, timeout=15)
        if resp.status_code in [200, 302]:
            print("✓ Live Google Sheet updated successfully via Webhook!")
            return True
        else:
            print(f"Google Sheet sync HTTP status: {resp.status_code}")
    except Exception as e:
        print(f"Google Sheet sync note: {e}")
    return False


def _update_markdown_tracker() -> None:
    """Regenerates human-readable Markdown tracker table from CSV."""
    if not CSV_TRACKER.exists():
        return

    rows = []
    with open(CSV_TRACKER, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    if not rows:
        return

    md_lines = [
        "# 📋 Autonomous YouTube Shorts Tagging Tracker",
        "",
        "> [!TIP]",
        "> To tag products on your phone: Copy the **ASIN / Search Key** below, open the **YouTube Studio App**, tap the video ➔ **Edit** ➔ **Products**, paste the ASIN, tap Tag, and set to Public!",
        "",
        "| Date & Time | Product | Tag Search Key (ASIN) | Deal Price | YouTube Short | Studio Edit Link | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for r in rows[1:]:
        if len(r) >= 10:
            ts, title, asin, price, mrp, disc, aff_url, yt_url, studio_url, status = r[:10]
            short_link = f"[Watch Short]({yt_url})" if yt_url != "N/A" else "Pending"
            edit_link = f"[Studio Edit]({studio_url})" if studio_url != "N/A" else "N/A"
            prod_link = f"[{title[:30]}]({aff_url})"
            md_lines.append(f"| {ts} | {prod_link} | `{asin}` | {price} | {short_link} | {edit_link} | **{status}** |")

    with open(MD_TRACKER, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

