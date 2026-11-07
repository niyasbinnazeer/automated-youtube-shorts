from __future__ import annotations
"""Amazon Trending Deal Discovery Engine.

Automatically discovers high-converting gadget deals from Amazon India
Bestsellers & Deals feeds, filters for high discounts, and populates deals_queue.json.
"""

import os
import re
import sys
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any, Optional

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from pipeline.fetch_deal import fetch_amazon_deal, HEADERS

load_dotenv()

CATEGORY_URLS = {
    "electronics": "https://www.amazon.in/gp/bestsellers/electronics",
    "headphones": "https://www.amazon.in/gp/bestsellers/electronics/1388921031",
    "smartwatches": "https://www.amazon.in/gp/bestsellers/electronics/1389401031",
    "accessories": "https://www.amazon.in/gp/bestsellers/electronics/1389409031",
}


def discover_trending_asins(category: str = "electronics", limit: int = 10) -> List[str]:
    """Scrapes Amazon Bestsellers page to discover top trending product ASINs."""
    target_url = CATEGORY_URLS.get(category.lower(), CATEGORY_URLS["electronics"])
    print(f"🔎 Discovering trending ASINs in '{category}' ({target_url})...")

    session = requests.Session()
    try:
        response = session.get(target_url, headers=HEADERS, timeout=15)
        if response.status_code != 200:
            print(f"Discovery warning: HTTP {response.status_code}")
            return []
    except Exception as e:
        print(f"Discovery error: {e}")
        return []

    # Extract unique 10-char ASINs
    asins = []
    matches = re.findall(r"/dp/([A-Z0-9]{10})", response.text)
    for a in matches:
        if a not in asins:
            asins.append(a)
        if len(asins) >= limit * 2:
            break

    print(f"✓ Found {len(asins)} trending ASINs.")
    return asins


def find_top_deals(
    category: str = "electronics",
    limit: int = 5,
    min_discount_pct: int = 25,
    add_to_queue: bool = False,
    queue_path: str = "deals_queue.json",
) -> List[Dict[str, Any]]:
    """Discovers deals, extracts full metadata, filters by discount, and optionally queues them."""
    asins = discover_trending_asins(category, limit=limit)
    qualified_deals = []

    for asin in asins:
        if len(qualified_deals) >= limit:
            break
        product_url = f"https://www.amazon.in/dp/{asin}"
        try:
            deal = fetch_amazon_deal(product_url)
            # Check discount threshold
            disc_str = deal.get("discount", "")
            disc_match = re.search(r"(\d+)\s*%", disc_str)
            disc_num = int(disc_match.group(1)) if disc_match else 0

            has_images = bool(deal.get("images"))
            has_price = bool(deal.get("deal_price")) and deal.get("deal_price") != "Special Price"

            if has_images and has_price and (disc_num >= min_discount_pct or not disc_num):
                qualified_deals.append(deal)
                print(f"  ⭐ Qualified Deal: {deal['title']} ({deal['deal_price']}, {deal['discount']})")
        except Exception as e:
            # Silent skip of failed ASINs
            continue

    if add_to_queue and qualified_deals:
        q_file = Path(queue_path)
        existing_queue = []
        if q_file.exists():
            try:
                with open(q_file, "r", encoding="utf-8") as f:
                    existing_queue = json.load(f)
            except Exception:
                existing_queue = []

        existing_asins = {re.search(r"B0[A-Z0-9]{8}", d.get("url", "") or "").group(0) for d in existing_queue if re.search(r"B0[A-Z0-9]{8}", d.get("url", "") or "")}

        added_count = 0
        for d in qualified_deals:
            if d["asin"] not in existing_asins:
                queue_item = {
                    "id": f"deal_{d['asin']}",
                    "title": d["title"],
                    "url": d["affiliate_url"],
                    "status": "pending",
                }
                existing_queue.append(queue_item)
                existing_asins.add(d["asin"])
                added_count += 1

        with open(q_file, "w", encoding="utf-8") as f:
            json.dump(existing_queue, f, indent=2)
        print(f"\n🎉 Added {added_count} new trending deals to {queue_path}!")

    return qualified_deals


def main():
    parser = argparse.ArgumentParser(description="Amazon Trending Deals Discovery Engine")
    parser.add_argument("--category", type=str, default="electronics", choices=list(CATEGORY_URLS.keys()), help="Product category")
    parser.add_argument("--limit", type=int, default=3, help="Max number of deals to find")
    parser.add_argument("--min-discount", type=int, default=25, help="Minimum discount percentage")
    parser.add_argument("--add-to-queue", action="store_true", help="Add discovered deals to deals_queue.json")
    args = parser.parse_args()

    deals = find_top_deals(
        category=args.category,
        limit=args.limit,
        min_discount_pct=args.min_discount,
        add_to_queue=args.add_to_queue,
    )
    print("\n" + "=" * 60)
    print(f"Discovered {len(deals)} Top Deals:")
    print("=" * 60)
    for i, d in enumerate(deals, 1):
        print(f"[{i}] {d['title']} | {d['deal_price']} ({d['discount']})")
        print(f"    URL: {d['affiliate_url']}")


if __name__ == "__main__":
    main()
