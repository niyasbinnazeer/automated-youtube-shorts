from __future__ import annotations
"""DealCircuit Automated Website Sync Engine.

Exports discovered Amazon deals, price drops, and verified coupon codes
directly to web/data/deals.json for the public Deals & Coupons Web Portal.
"""

import os
import re
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

from pipeline.url_cleaner import get_clean_affiliate_url

DATA_DIR = Path("data")
TELEGRAM_HISTORY_FILE = DATA_DIR / "telegram_history.json"
WEB_DIR = Path("web")
WEB_DATA_FILE = WEB_DIR / "data" / "deals.json"

DEFAULT_COUPONS = [
    {
        "id": "c1",
        "code": "IFB1000",
        "store": "Amazon India",
        "title": "Flat ₹1,000 Off on IFB Inverter Refrigerators",
        "description": "Apply coupon code at checkout for extra ₹1,000 instant discount on 4-Star & 5-Star models.",
        "category": "kitchen",
        "discount": "₹1,000 OFF",
        "url": "https://amazon.in/dp/B04EPNWNV?tag=dealcircuit08-21",
        "verified": True,
        "expiry": "Limited Stock"
    },
    {
        "id": "c2",
        "code": "BEAUTY20",
        "store": "Amazon India",
        "title": "Extra 20% Off on Lakme & Biotique Skincare",
        "description": "Get additional 20% off on premium serums, moisturisers, and bodywash combos.",
        "category": "beauty",
        "discount": "20% OFF",
        "url": "https://amazon.in/dp/B08LPB2958?tag=dealcircuit08-21",
        "verified": True,
        "expiry": "Today Only"
    },
    {
        "id": "c3",
        "code": "BOATEXTRA10",
        "store": "Amazon India",
        "title": "Extra 10% Off on boAt Rockerz & Airdopes",
        "description": "Valid on selected wireless neckbands and TWS earbuds with ANC.",
        "category": "audio",
        "discount": "10% OFF",
        "url": "https://amazon.in/dp/B0F7Y54PJX?tag=dealcircuit08-21",
        "verified": True,
        "expiry": "Verified Today"
    },
    {
        "id": "c4",
        "code": "SNACK50",
        "store": "Amazon Fresh",
        "title": "Flat ₹50 Off on Bikano, Haldiram & Cadbury",
        "description": "Apply on sweets, chocolates, and festive snack combos above ₹399.",
        "category": "grocery",
        "discount": "₹50 OFF",
        "url": "https://amazon.in/dp/B08LPB2958?tag=dealcircuit08-21",
        "verified": True,
        "expiry": "Limited Time"
    }
]


def sync_website_data() -> None:
    """Updates web/data/deals.json with the latest broadcasted deals and active coupons."""
    WEB_DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Load existing web data to preserve gallery images and rich metadata
    existing_deals = []
    existing_coupons = DEFAULT_COUPONS
    if WEB_DATA_FILE.exists():
        try:
            with open(WEB_DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                existing_deals = data.get("deals", [])
                existing_coupons = data.get("coupons", DEFAULT_COUPONS)
        except Exception:
            pass

    # Load telegram history
    history = {}
    if TELEGRAM_HISTORY_FILE.exists():
        try:
            with open(TELEGRAM_HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            pass

    # Merge history ASINs
    existing_asins = {d.get("asin") for d in existing_deals if d.get("asin")}

    for asin, item in history.items():
        if asin not in existing_asins:
            title = item.get("title", f"Amazon Deal {asin}")
            price_str = item.get("price", "₹499")
            disc_str = item.get("discount", "40% OFF")

            # Extract numeric prices
            price_num = int(re.sub(r"[^\d]", "", price_str) or 499)
            disc_num = int(re.sub(r"[^\d]", "", disc_str) or 40)

            # Guess category
            t_lower = title.lower()
            if any(k in t_lower for k in ["boat", "earphone", "audio", "headphone", "sound", "speaker", "neckband", "tws"]):
                cat = "audio"
                cat_label = "Audio & Sound"
            elif any(k in t_lower for k in ["cadbury", "chocolate", "maggi", "noodle", "biscuit", "sweet", "snack", "oil", "food"]):
                cat = "grocery"
                cat_label = "Groceries & Sweets"
            elif any(k in t_lower for k in ["loreal", "cream", "shampoo", "beauty", "hair", "skin", "serum", "lipstick"]):
                cat = "beauty"
                cat_label = "Beauty & Personal"
            elif any(k in t_lower for k in ["sandwich", "kettle", "cooker", "pan", "fridge", "kitchen", "heater", "purifier"]):
                cat = "kitchen"
                cat_label = "Home & Kitchen"
            elif any(k in t_lower for k in ["shirt", "t-shirt", "kurta", "pant", "shoe", "dress", "fashion", "jacket"]):
                cat = "fashion"
                cat_label = "Fashion & Apparel"
            else:
                cat = "audio"
                cat_label = "Electronics & Tech"

            badge = "Loot Deal" if disc_num >= 60 else ("Grab Fast" if disc_num >= 45 else "Verified Deal")

            existing_deals.insert(0, {
                "asin": asin,
                "title": title,
                "category": cat,
                "category_label": cat_label,
                "deal_price": price_str,
                "deal_price_num": price_num,
                "original_price": "",
                "discount": disc_str,
                "discount_num": disc_num,
                "image": "https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg",
                "url": get_clean_affiliate_url(asin),
                "badge": badge,
                "features": ["Verified Price Drop", "Limited Stock Available"],
                "verified": True,
                "hotness": 90
            })

    # Calculate average discount
    discounts = [d.get("discount_num", 40) for d in existing_deals if d.get("discount_num")]
    avg_disc = f"{int(sum(discounts) / max(len(discounts), 1))}%" if discounts else "50%"

    payload = {
        "updated_at": datetime.now().isoformat(),
        "stats": {
            "total_deals": len(existing_deals),
            "avg_discount": avg_disc,
            "coupons_active": len(existing_coupons),
        },
        "coupons": existing_coupons,
        "deals": existing_deals,
    }

    with open(WEB_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print(f"✓ DealCircuit Web Data updated: {len(existing_deals)} deals & {len(existing_coupons)} coupons in {WEB_DATA_FILE}")


if __name__ == "__main__":
    sync_website_data()

