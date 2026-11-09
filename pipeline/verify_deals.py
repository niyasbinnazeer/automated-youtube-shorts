from __future__ import annotations
"""DealCircuit Automated Deal Expiry & Stock Verification Engine.

Monitors active deals on web/data/deals.json, verifies current Amazon India price
and stock status, and flags expired or out-of-stock items so the website always
displays accurate, trustworthy deals.
"""

import re
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Tuple
import requests
from bs4 import BeautifulSoup

from pipeline.fetch_deal import HEADERS, extract_asin

WEB_DATA_FILE = Path("web/data/deals.json")
TELEGRAM_HISTORY_FILE = Path("data/telegram_history.json")


def verify_asin_status(asin: str, expected_price_num: int = 0) -> Tuple[bool, str, str]:
    """Checks Amazon live page for ASIN.
    
    Returns (is_active, current_price, reason).
    """
    url = f"https://www.amazon.in/dp/{asin}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=12)
        if resp.status_code == 404:
            return False, "", "Product page removed (404)"
        if resp.status_code != 200:
            return True, "", f"HTTP {resp.status_code} (assumed active)"

        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Check Out of Stock / Availability
        avail_elem = soup.find(id="availability")
        if avail_elem:
            avail_text = avail_elem.get_text(strip=True).lower()
            if any(w in avail_text for w in ["currently unavailable", "out of stock"]):
                return False, "", "Currently Out of Stock"

        # 2. Check Price
        price_elem = soup.find(class_="a-price-whole")
        if not price_elem:
            # If price is completely absent or only available from 3rd party sellers
            if "see all buying options" in resp.text.lower():
                return False, "", "Only 3rd party sellers (Flash deal ended)"
            return True, "", "Price unverified (kept active)"

        raw_price = price_elem.get_text(strip=True).rstrip(".")
        current_price_num = int(re.sub(r"[^\d]", "", raw_price) or 0)

        # 3. Check Discount Presence
        savings_elem = soup.find(class_="savingsPercentage")
        if not savings_elem and expected_price_num > 0:
            # If price increased by more than 35% compared to recorded deal price
            if current_price_num > (expected_price_num * 1.35):
                return False, f"₹{raw_price}", f"Price restored to MRP (Now ₹{raw_price})"

        return True, f"₹{raw_price}", "Active"

    except Exception as e:
        # On network glitch, don't prematurely mark as expired
        return True, "", f"Check skipped: {e}"


def verify_catalog_deals(max_checks: int = 10, expire_after_hours: int = 48) -> Dict[str, Any]:
    """Sweeps deals in web/data/deals.json and updates expiry status."""
    if not WEB_DATA_FILE.exists():
        print(f"File not found: {WEB_DATA_FILE}")
        return {}

    with open(WEB_DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    deals: List[Dict[str, Any]] = data.get("deals", [])
    now = datetime.now()
    checked_count = 0
    expired_count = 0

    for deal in deals:
        asin = deal.get("asin")
        if not asin:
            continue

        # If already flagged as expired, check age for archive
        if deal.get("expired"):
            expired_count += 1
            continue

        # Check TTL (Time-To-Live decay)
        posted_at_str = deal.get("posted_at") or deal.get("updated_at")
        if posted_at_str:
            try:
                posted_time = datetime.fromisoformat(posted_at_str)
                if now - posted_time > timedelta(hours=expire_after_hours):
                    deal["expired"] = True
                    deal["expired_reason"] = "Deal duration exceeded (TTL 48h)"
                    expired_count += 1
                    continue
            except Exception:
                pass

        # Perform live HTTP check for top deals (capped per sweep to avoid rate limiting)
        if checked_count < max_checks:
            checked_count += 1
            is_active, live_price, reason = verify_asin_status(asin, deal.get("deal_price_num", 0))
            if not is_active:
                deal["expired"] = True
                deal["expired_reason"] = reason
                deal["expired_at"] = now.isoformat()
                expired_count += 1
                print(f"⚠️ Flagged EXPIRED: {asin} ({deal.get('title')[:30]}...) -> Reason: {reason}")
            else:
                deal["verified_at"] = now.isoformat()
                if live_price:
                    deal["deal_price"] = live_price

    # Sort deals so ACTIVE deals always come first, EXPIRED deals pushed to the end
    deals.sort(key=lambda d: 1 if d.get("expired") else 0)

    data["deals"] = deals
    data["stats"]["active_deals"] = len([d for d in deals if not d.get("expired")])
    data["stats"]["expired_deals"] = expired_count
    data["updated_at"] = now.isoformat()

    with open(WEB_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    try:
        from pipeline.sync_website import generate_sitemap
        generate_sitemap(deals)
    except Exception:
        pass

    print(f"✓ Deal verification completed: {checked_count} checked, {expired_count} marked expired, {data['stats']['active_deals']} active.")
    return data


if __name__ == "__main__":
    verify_catalog_deals(max_checks=5)

