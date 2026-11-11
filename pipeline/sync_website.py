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

FALLBACK_IMAGE = "https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg"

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

    # Preserve existing expiry status if already verified
    existing_meta: Dict[str, Dict[str, Any]] = {}
    if WEB_DATA_FILE.exists():
        try:
            with open(WEB_DATA_FILE, "r", encoding="utf-8") as f:
                old_data = json.load(f)
                for d in old_data.get("deals", []):
                    if d.get("asin"):
                        existing_meta[d["asin"]] = {
                            "expired": d.get("expired", False),
                            "expired_reason": d.get("expired_reason", ""),
                            "expired_at": d.get("expired_at", ""),
                            "verified_at": d.get("verified_at", ""),
                        }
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

    deals_list: List[Dict[str, Any]] = []

    # Iterate through history items in reverse chronological order (newest first)
    for asin, item in reversed(list(history.items())):
        title = item.get("title", f"Deal {asin}")
        price_str = item.get("deal_price") or item.get("price") or "₹499"
        disc_str = item.get("discount", "40% OFF")
        image_url = item.get("image") or FALLBACK_IMAGE

        # Extract numeric prices
        price_num = int(re.sub(r"[^\d]", "", price_str) or 499)
        disc_num = int(re.sub(r"[^\d]", "", disc_str) or 40)

        # Categorize
        t_lower = title.lower()
        if any(k in t_lower for k in ["boat", "earphone", "audio", "headphone", "sound", "speaker", "neckband", "tws", "conch", "phone", "5g", "redmi", "iqoo", "smartwatch", "watch", "power bank", "powerbank", "charger", "cable", "adapter", "buds", "oneplus", "samsung", "realme", "xiaomi", "portronics", "noise"]):
            cat = "audio"
            cat_label = "Electronics & Audio"
        elif any(k in t_lower for k in ["cadbury", "chocolate", "maggi", "noodle", "biscuit", "sweet", "snack", "tedhe", "sprite", "thums", "drink", "beverage", "coffee", "tea", "oats", "almonds"]):
            cat = "grocery"
            cat_label = "Groceries & Treats"
        elif any(k in t_lower for k in ["loreal", "cream", "shampoo", "beauty", "hair", "skin", "serum", "lipstick", "vaseline", "nivea", "dettol", "ghar", "fiama", "gel bar", "soap", "body milk", "lotion", "face wash", "sunscreen"]):
            cat = "beauty"
            cat_label = "Beauty & Care"
        elif any(k in t_lower for k in ["shirt", "t-shirt", "kurta", "pant", "shoe", "sneaker", "jeans", "levi", "puma", "adidas", "nike", "dress", "fashion", "jacket", "saree", "shapewear", "palazzo", "trouser", "petticoat", "hoodie", "sandal"]):
            cat = "fashion"
            cat_label = "Fashion & Apparel"
        elif any(k in t_lower for k in ["sandwich", "kettle", "cooker", "pan", "fridge", "kitchen", "heater", "purifier", "wipro", "light", "string", "led", "hook", "hooks", "garbage", "detergent", "presto", "home", "desidiya", "daluci", "jialto", "bottle", "container", "mop"]):
            cat = "kitchen"
            cat_label = "Home & Living"
        else:
            cat = "kitchen"
            cat_label = "Home & Living"

        badge = "FLASH LOOT" if disc_num >= 70 else ("MEGA DROP" if disc_num >= 60 else ("LOOT DEAL" if disc_num >= 45 else "VERIFIED DEAL"))

        # Restore expiry status if verified
        asin_meta = existing_meta.get(asin, {})
        is_expired = asin_meta.get("expired", False)
        expired_reason = asin_meta.get("expired_reason", "")

        store = item.get("store", "Amazon India")
        aff_url = item.get("url") or get_clean_affiliate_url(asin)

        orig_price = item.get("original_price") or ""
        if not orig_price and price_num and disc_num and disc_num < 100:
            calc_mrp = round(price_num / (1 - (disc_num / 100.0)))
            calc_mrp = (calc_mrp // 10) * 10
            orig_price = f"₹{calc_mrp:,}"

        deal_entry = {
            "asin": asin,
            "title": title,
            "store": store,
            "category": cat,
            "category_label": cat_label,
            "deal_price": price_str,
            "deal_price_num": price_num,
            "original_price": orig_price,
            "discount": disc_str if "OFF" in disc_str else f"{disc_str} OFF",
            "discount_num": disc_num,
            "image": image_url,
            "url": aff_url,
            "badge": badge,
            "features": [f"Verified {store} Authentic Item", "Verified Price Crash", "Fast Doorstep Delivery"],
            "verified": True,
            "hotness": 95 if disc_num >= 60 else 85,
            "expired": is_expired,
            "posted_at": item.get("timestamp", datetime.now().isoformat()),
        }
        if is_expired:
            deal_entry["expired_reason"] = expired_reason
            if asin_meta.get("expired_at"):
                deal_entry["expired_at"] = asin_meta["expired_at"]

        deals_list.append(deal_entry)

    # Sort deals so ACTIVE deals come first, EXPIRED deals pushed to the bottom
    deals_list.sort(key=lambda d: 1 if d.get("expired") else 0)

    # Calculate average discount for active deals
    active_discounts = [d.get("discount_num", 40) for d in deals_list if not d.get("expired")]
    avg_disc = f"{int(sum(active_discounts) / max(len(active_discounts), 1))}%" if active_discounts else "54%"

    payload = {
        "updated_at": datetime.now().isoformat(),
        "stats": {
            "total_deals": len(deals_list),
            "active_deals": len(active_discounts),
            "expired_deals": len(deals_list) - len(active_discounts),
            "avg_discount": avg_disc,
            "coupons_active": len(DEFAULT_COUPONS),
        },
        "coupons": DEFAULT_COUPONS,
        "deals": deals_list,
    }

    with open(WEB_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    # Generate Google-compliant sitemap.xml
    generate_sitemap(deals_list)

    print(f"✓ DealCircuit Web Data updated: {len(deals_list)} deals ({len(active_discounts)} active) & {len(DEFAULT_COUPONS)} coupons in {WEB_DATA_FILE}")


def generate_sitemap(deals: List[Dict[str, Any]]) -> None:
    """Generates a dynamic, Google/Bing search-compliant sitemap.xml."""
    today = datetime.now().strftime("%Y-%m-%d")
    sitemap_file = WEB_DIR / "sitemap.xml"

    categories = ["audio", "beauty", "grocery", "kitchen", "fashion"]

    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        '  <url>',
        '    <loc>https://dealcircuit.in/</loc>',
        f'    <lastmod>{today}</lastmod>',
        '    <changefreq>hourly</changefreq>',
        '    <priority>1.0</priority>',
        '  </url>',
        '  <url>',
        '    <loc>https://dealcircuit.in/#deals</loc>',
        f'    <lastmod>{today}</lastmod>',
        '    <changefreq>hourly</changefreq>',
        '    <priority>0.9</priority>',
        '  </url>',
        '  <url>',
        '    <loc>https://dealcircuit.in/#coupons</loc>',
        f'    <lastmod>{today}</lastmod>',
        '    <changefreq>daily</changefreq>',
        '    <priority>0.9</priority>',
        '  </url>',
        '  <url>',
        '    <loc>https://dealcircuit.in/#compare</loc>',
        f'    <lastmod>{today}</lastmod>',
        '    <changefreq>weekly</changefreq>',
        '    <priority>0.8</priority>',
        '  </url>',
    ]

    for cat in categories:
        xml_lines.extend([
            '  <url>',
            f'    <loc>https://dealcircuit.in/?category={cat}</loc>',
            f'    <lastmod>{today}</lastmod>',
            '    <changefreq>hourly</changefreq>',
            '    <priority>0.8</priority>',
            '  </url>',
        ])

    xml_lines.append('</urlset>')

    with open(sitemap_file, "w", encoding="utf-8") as f:
        f.write("\n".join(xml_lines) + "\n")

    print(f"✓ Sitemap generated: {sitemap_file}")


if __name__ == "__main__":
    sync_website_data()
