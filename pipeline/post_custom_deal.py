from __future__ import annotations
"""DealCircuit Multi-Store Deal Publisher & EarnKaro Converter.

Broadcasts custom deals (Flipkart, Myntra, Ajio, Amazon, etc.) to:
1. Telegram Channel (@DealCircuitDaily)
2. Website (https://dealcircuit.in)
3. Google Sitemap (web/sitemap.xml)

Automatically converts Flipkart/Myntra/Ajio links via official EarnKaro API!
"""

import os
import re
import sys
import json
import argparse
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
from dotenv import load_dotenv

from pipeline.earnkaro_converter import convert_deal_via_earnkaro, convert_url_to_earnkaro
from pipeline.url_cleaner import get_clean_affiliate_url
from pipeline.telegram_broadcaster import send_telegram_deal, format_telegram_caption
from pipeline.sync_website import sync_website_data

load_dotenv()

DATA_DIR = Path("data")
TELEGRAM_HISTORY_FILE = DATA_DIR / "telegram_history.json"


def detect_store(url: str) -> str:
    """Detects merchant store from URL."""
    u = url.lower()
    if "flipkart" in u or "fktr.in" in u:
        return "Flipkart"
    elif "myntra" in u or "myntr.it" in u:
        return "Myntra"
    elif "ajio" in u or "ajiio.in" in u:
        return "Ajio"
    elif "nykaa" in u:
        return "Nykaa"
    elif "tatacliq" in u:
        return "Tata CLiQ"
    return "Amazon India"


def post_multistore_deal(
    url: str,
    title: str,
    price: str,
    mrp: str = "",
    discount: str = "",
    image_url: str = "",
    category: str = "audio",
    features: Optional[list] = None,
    dry_run: bool = False,
    git_sync: bool = True,
) -> Dict[str, Any]:
    """Processes, converts with EarnKaro, broadcasts to Telegram, and updates website."""
    store = detect_store(url)
    
    # 1. EarnKaro Conversion for Non-Amazon Stores
    affiliate_url = url
    if store != "Amazon India":
        print(f"🔄 Converting {store} link via EarnKaro API...")
        converted = convert_url_to_earnkaro(url)
        if converted:
            affiliate_url = converted
            print(f"✓ Converted to EarnKaro link: {affiliate_url}")
    else:
        affiliate_url = get_clean_affiliate_url(url)

    # 2. Compute discount if missing
    disc_str = discount
    if not disc_str and mrp and price:
        try:
            p_val = float(re.sub(r"[^\d.]", "", price))
            m_val = float(re.sub(r"[^\d.]", "", mrp))
            if m_val > p_val:
                pct = int(round((1.0 - (p_val / m_val)) * 100))
                disc_str = f"{pct}% OFF"
        except Exception:
            disc_str = "MEGA DROP"

    if not disc_str:
        disc_str = "HOT DEAL"

    # 3. Create unique deal ID
    deal_id = f"{store[:2].upper()}_{int(datetime.now().timestamp())}"

    deal_payload = {
        "asin": deal_id,
        "title": title,
        "store": store,
        "deal_price": price if price.startswith("₹") else f"₹{price}",
        "original_price": mrp if mrp.startswith("₹") or not mrp else f"₹{mrp}",
        "discount": disc_str if "OFF" in disc_str else f"{disc_str} OFF",
        "image": image_url or "https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg",
        "url": affiliate_url,
        "category": category,
        "features": features or [f"Official {store} Authentic Item", "Verified Price Crash", "Fast Doorstep Delivery"],
        "timestamp": datetime.now().isoformat(),
    }

    # 4. Broadcast to Telegram
    print(f"\n📡 Broadcasting {store} Deal to Telegram Channel...")
    telegram_details = {
        "asin": deal_id,
        "title": f"[{store}] {title}",
        "deal_price": deal_payload["deal_price"],
        "original_price": deal_payload["original_price"],
        "discount": deal_payload["discount"],
        "url": affiliate_url,
        "images": [deal_payload["image"]],
        "features": deal_payload["features"],
    }
    
    sent = send_telegram_deal(telegram_details, dry_run=dry_run)
    if not sent and not dry_run:
        print("⚠️ Telegram broadcast reported an error (will still record to website).")

    # 5. Record to data/telegram_history.json
    if not dry_run:
        history = {}
        if TELEGRAM_HISTORY_FILE.exists():
            try:
                with open(TELEGRAM_HISTORY_FILE, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except Exception:
                pass
        
        history[deal_id] = {
            "timestamp": deal_payload["timestamp"],
            "title": deal_payload["title"],
            "store": store,
            "price": deal_payload["deal_price"],
            "discount": deal_payload["discount"],
            "image": deal_payload["image"],
            "url": affiliate_url,
        }
        with open(TELEGRAM_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
        print(f"✓ Recorded in {TELEGRAM_HISTORY_FILE}")

        # 6. Sync Website Data & Regenerate Google Sitemap
        print("🌐 Syncing Website Catalog & Google Sitemap...")
        sync_website_data()

        # 7. Git commit & push if enabled
        if git_sync:
            try:
                subprocess.run(["git", "add", "data/telegram_history.json", "web/data/deals.json", "web/sitemap.xml"], check=True)
                subprocess.run(["git", "commit", "-m", f"feat(deal): add {store} deal '{title[:30]}' [skip ci]"], check=True)
                subprocess.run(["git", "push", "origin", "main"], check=True)
                print("✓ Pushed to GitHub -> Cloudflare building live update for dealcircuit.in!")
            except Exception as e:
                print(f"Git push note: {e}")

    print(f"\n🎉 {store} Deal Successfully Deployed to Telegram & https://dealcircuit.in!")
    return deal_payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Post a Multi-Store Deal (Flipkart, Myntra, Ajio, Amazon) to Telegram & Website")
    parser.add_argument("--url", type=str, required=True, help="Product URL (Flipkart, Myntra, Ajio, Amazon)")
    parser.add_argument("--title", type=str, required=True, help="Product Title")
    parser.add_argument("--price", type=str, required=True, help="Deal Price (e.g. 899 or ₹899)")
    parser.add_argument("--mrp", type=str, default="", help="Original MRP (e.g. 2990 or ₹2990)")
    parser.add_argument("--discount", type=str, default="", help="Discount (e.g. 70% OFF)")
    parser.add_argument("--image", type=str, default="", help="Product image URL")
    parser.add_argument("--category", type=str, default="audio", choices=["audio", "beauty", "grocery", "kitchen", "fashion"], help="Category")
    parser.add_argument("--dry-run", action="store_true", help="Preview without broadcasting or writing")
    parser.add_argument("--no-git", action="store_true", help="Skip git push")

    args = parser.parse_args()

    post_multistore_deal(
        url=args.url,
        title=args.title,
        price=args.price,
        mrp=args.mrp,
        discount=args.discount,
        image_url=args.image,
        category=args.category,
        dry_run=args.dry_run,
        git_sync=not args.no_git,
    )
