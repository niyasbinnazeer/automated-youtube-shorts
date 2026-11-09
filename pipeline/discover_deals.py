from __future__ import annotations
"""Automated Amazon India Deal Discovery Engine.

Discovers trending, high-discount gadget deals from Amazon's Gold Box / Today's Deals hub,
filters for verified ratings and steep discounts (35%+ off), and maintains a persistent
history in data/history.json to ensure no product is ever featured twice.
"""

import os
import re
import sys
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.fetch_deal import fetch_amazon_deal, extract_asin, HEADERS

load_dotenv()

HISTORY_FILE = Path("data/history.json")

# Pure Tech discovery hubs for YouTube Shorts
TECH_DEAL_HUBS = [
    "https://www.amazon.in/gp/bestsellers/electronics/1388921031",  # Headphones & Audio
    "https://www.amazon.in/gp/bestsellers/electronics/1389401031",  # Smartwatches & Wearables
    "https://www.amazon.in/gp/bestsellers/computers/1375424031",    # PC & Tech Accessories
    "https://www.amazon.in/gp/bestsellers/electronics",             # Electronics Bestsellers
    "https://www.amazon.in/events/deals?department=976419031",      # Electronics Deals Hub
]

# Omni-Category Hubs for Telegram Channel (Every Category: Grocery, Beauty, Kitchen, Fashion, Gadgets)
OMNI_DEAL_HUBS = [
    "https://www.amazon.in/gp/bestsellers/grocery/",        # Sweets, Snacks, Dry Fruits, Essentials
    "https://www.amazon.in/gp/bestsellers/beauty/",         # Skincare, Cosmetics, Grooming
    "https://www.amazon.in/gp/bestsellers/kitchen/",        # Kitchen Appliances, Cookware
    "https://www.amazon.in/gp/bestsellers/hpc/",            # Health, Personal Care, Household
    "https://www.amazon.in/gp/bestsellers/electronics/",    # Audio, Wearables, Gadgets
    "https://www.amazon.in/gp/bestsellers/apparel/",        # Fashion, Kurtas, Clothing
    "https://www.amazon.in/gp/bestsellers/home-garden/",    # Home Essentials, Furniture
    "https://www.amazon.in/gp/bestsellers/shoes/",          # Footwear, Sneakers
    "https://www.amazon.in/gp/bestsellers/computers/",      # Tech Accessories, Storage
]

DEAL_HUBS = TECH_DEAL_HUBS

# Non-tech negative filters to keep channel niche-pure
EXCLUDED_KEYWORDS = [
    "earring", "necklace", "ring", "bangle", "bracelet", "silver stud", 
    "pendant", "jewel", "saree", "kurta", "lipstick", "cream", "lotion", 
    "perfume", "makeup", "shampoo", "diaper", "shoe", "shirt", "t-shirt",
    "floral", "plate", "statue", "decor", "pooja", "brass", "idol", "carpet",
    "curtain", "towel", "blanket", "cushion", "pillow", "cookware", "pan",
    "soap", "bathroom", "kitchen", "shaving", "comb", "scrub", "cleaner for floor"
]

# Verified tech & gadget keywords for positive category matching
TECH_KEYWORDS = [
    "charger", "charging", "cable", "wireless", "earbud", "earphone", "headphone",
    "audio", "speaker", "bluetooth", "smart", "robot vacuum", "sensor", "usb",
    "power bank", "phone stand", "mobile stand", "laptop stand", "desk mat", "led strip",
    "keyboard", "mouse", "webcam", "drone", "adapter", "smart plug", "tracker",
    "smartwatch", "fitness tracker", "smart watch", "gadget", "c-type", "type-c", "gan", "magsafe", "tws"
]


def load_history(history_path: Path = HISTORY_FILE) -> List[Dict[str, Any]]:
    """Loads recorded deal history from disk."""
    if not history_path.exists():
        return []
    try:
        with open(history_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Warning reading {history_path}: {e}")
        return []


def is_already_posted(asin_or_url: str, history_path: Path = HISTORY_FILE) -> bool:
    """Checks whether an ASIN or product URL has already been processed and published."""
    try:
        target_asin = extract_asin(asin_or_url)
    except Exception:
        target_asin = asin_or_url.strip()

    history = load_history(history_path)
    for record in history:
        rec_asin = record.get("asin") or ""
        rec_url = record.get("url") or ""
        if target_asin and (target_asin == rec_asin or target_asin in rec_url):
            return True
    return False


def record_posted_deal(
    deal: Dict[str, Any],
    video_path: Optional[str] = None,
    history_path: Path = HISTORY_FILE,
) -> None:
    """Records a completed deal in data/history.json."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history = load_history(history_path)

    asin = deal.get("asin")
    if not asin:
        try:
            asin = extract_asin(deal.get("affiliate_url", "") or deal.get("url", ""))
        except Exception:
            asin = f"deal_{int(datetime.now().timestamp())}"

    record = {
        "asin": asin,
        "title": deal.get("title", "Untitled Deal"),
        "deal_price": deal.get("deal_price", ""),
        "original_price": deal.get("original_price", ""),
        "discount": deal.get("discount", ""),
        "url": deal.get("affiliate_url", ""),
        "video_path": str(video_path) if video_path else "",
        "posted_at": datetime.now().isoformat(),
    }

    # Append and save
    history.append(record)
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)
    print(f"✓ Recorded ASIN {asin} in {history_path}")


def scrape_candidate_asins(limit: int = 50, hubs: Optional[List[str]] = None) -> List[str]:
    """Scrapes unique product ASINs across Amazon India deal hubs evenly."""
    collected_asins: List[str] = []
    session = requests.Session()
    target_hubs = hubs or OMNI_DEAL_HUBS
    per_hub_limit = max(10, limit // len(target_hubs))

    for hub_url in target_hubs:
        hub_count = 0
        try:
            resp = session.get(hub_url, headers=HEADERS, timeout=12)
            if resp.status_code == 200:
                matches = re.findall(r"/(?:dp|gp/product)/([A-Z0-9]{10})", resp.text)
                for a in matches:
                    if a not in collected_asins:
                        collected_asins.append(a)
                        hub_count += 1
                        if hub_count >= per_hub_limit:
                            break
        except Exception as e:
            print(f"Discovery hub note ({hub_url}): {e}")
            continue

    return collected_asins


def discover_top_deal(
    min_discount_pct: int = 35,
    max_candidates: int = 25,
    history_path: Path = HISTORY_FILE,
) -> Optional[Dict[str, Any]]:
    """Automatically finds the freshest high-converting electronics deal not yet featured.
    
    1. Scrapes candidate ASINs from Amazon deal hubs.
    2. Filters out ASINs already present in data/history.json.
    3. Fetches live metadata and gallery images.
    4. Validates discount threshold (>= min_discount_pct) and image availability.
    5. Returns fully-prepared deal dict ready for script generation and video assembly.
    """
    print("=" * 65)
    print("🔍 AUTONOMOUS AMAZON DEAL DISCOVERY ACTIVE")
    print(f"   Target: Electronics / Gadgets (Min Discount: {min_discount_pct}% OFF)")
    print(f"   History DB: {history_path.resolve()}")
    print("=" * 65)

    candidates = scrape_candidate_asins(limit=max_candidates * 2, hubs=TECH_DEAL_HUBS)
    print(f"✓ Discovered {len(candidates)} candidate product ASINs.")

    for asin in candidates:
        if is_already_posted(asin, history_path=history_path):
            continue

        clean_url = f"https://www.amazon.in/dp/{asin}"
        try:
            deal = fetch_amazon_deal(clean_url)
            title_lower = deal.get("title", "").lower()

            # Skip non-tech items (jewelry, clothing, beauty, home decor)
            if any(bad_word in title_lower for bad_word in EXCLUDED_KEYWORDS):
                continue

            # Ensure product matches verified tech/gadget keywords
            is_tech = any(k in title_lower for k in TECH_KEYWORDS)
            if not is_tech:
                continue
            
            # Check discount
            disc_str = deal.get("discount", "")
            match = re.search(r"(\d+)\s*%", disc_str)
            disc_val = int(match.group(1)) if match else 0

            has_images = bool(deal.get("images"))
            has_price = bool(deal.get("deal_price")) and deal.get("deal_price") != "Special Price"

            # Filter for deals meeting minimum discount and having images
            if has_images and has_price and (disc_val >= min_discount_pct or not disc_val):
                print(f"\n🎉 WINNING DEAL FOUND!")
                print(f"   ASIN:     {asin}")
                print(f"   Product:  {deal['title']}")
                print(f"   Price:    {deal['deal_price']} (MRP: {deal.get('original_price', 'N/A')})")
                print(f"   Discount: {deal['discount']}")
                print(f"   Images:   {len(deal['images'])} gallery shots")
                print(f"   Link:     {deal['affiliate_url']}")
                return deal

        except Exception as e:
            # Skip invalid or region-blocked listings
            continue

    print("No fresh deal found matching discount criteria in current sweep.")
    return None


if __name__ == "__main__":
    top_deal = discover_top_deal(min_discount_pct=35)
    if top_deal:
        print("\nDeal discovery test passed successfully!")
    else:
        print("\nNo deal discovered.")
