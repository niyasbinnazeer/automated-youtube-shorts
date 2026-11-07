from __future__ import annotations
"""Autonomous Deals Queue & Publishing Scheduler.

Monitors a deals queue (deals_queue.json), extracts product information,
renders 9:16 vertical Shorts with the 7-layer motion graphics engine,
uploads as UNLISTED via YouTube Data API v3, and sends a mobile Telegram
alert for the 30-second native YouTube Shopping product tag handoff.
"""

import os
import sys
import time
import json
import argparse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

from main import process_single_deal
from pipeline.discover_deals import discover_top_deal, record_posted_deal, is_already_posted
from run_pipeline import execute_deal_pipeline


QUEUE_FILE = Path("deals_queue.json")
HISTORY_FILE = Path("data/history.json")


def load_queue(queue_path: Path = QUEUE_FILE) -> List[Dict[str, Any]]:
    """Loads pending deals from JSON queue."""
    if not queue_path.exists():
        # Initialize default queue template
        template = [
            {
                "id": "deal_001",
                "title": "ANC Wireless Gaming Headphones",
                "deal_price": "₹1,499",
                "original_price": "₹3,999",
                "discount": "62% OFF",
                "features": "40mm deep bass drivers, low latency gaming mode, 50-hour battery life",
                "image_path": "assets/sample_products/test_product.jpg",
                "affiliate_url": "https://amzn.to/sample-headphones",
                "status": "pending",
            },
            {
                "id": "deal_002",
                "title": "Smart Fitness Tracker Watch",
                "deal_price": "₹1,199",
                "original_price": "₹2,999",
                "discount": "60% OFF",
                "features": "1.83-inch HD display, 120+ sports modes, Bluetooth calling, IP68 waterproof",
                "image_path": "assets/sample_products/test_product.jpg",
                "affiliate_url": "https://amzn.to/sample-watch",
                "status": "pending",
            },
        ]
        with open(queue_path, "w", encoding="utf-8") as f:
            json.dump(template, f, indent=2)
        return template

    try:
        with open(queue_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading queue from {queue_path}: {e}")
        return []


def save_queue(queue: List[Dict[str, Any]], queue_path: Path = QUEUE_FILE) -> None:
    """Saves updated queue to disk."""
    with open(queue_path, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2)


def append_history(deal: Dict[str, Any], output_video: str, history_path: Path = HISTORY_FILE) -> None:
    """Logs successfully rendered and published deals."""
    history = []
    if history_path.exists():
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []

    record = {
        "id": deal.get("id", f"deal_{int(time.time())}"),
        "title": deal.get("title"),
        "deal_price": deal.get("deal_price"),
        "published_at": datetime.now().isoformat(),
        "video_path": str(output_video),
    }
    history.append(record)
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)


def process_next_deal(upload: bool = False, queue_path: Path = QUEUE_FILE) -> Optional[Path]:
    """Finds next pending deal from queue, renders, and records completion."""
    deals = load_queue(queue_path)
    pending_deal = None
    pending_idx = -1

    for idx, deal in enumerate(deals):
        if deal.get("status", "pending") == "pending":
            pending_deal = deal
            pending_idx = idx
            break

    if not pending_deal:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Queue is empty: Auto-discovering fresh Amazon deal...")
        discovered = discover_top_deal(min_discount_pct=35, history_path=HISTORY_FILE)
        if discovered:
            return execute_deal_pipeline(
                deal=discovered,
                upload=upload,
                privacy="unlisted",
            )
        print("No fresh Amazon deals found at this time.")
        return None

    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Processing deal #{pending_idx + 1}: {pending_deal.get('title')}")

    try:
        product_url = pending_deal.get("url") or pending_deal.get("product_url")
        if product_url:
            print(f"Scraping live product info for queue item: {product_url}")
            from pipeline.fetch_deal import fetch_amazon_deal
            scraped = fetch_amazon_deal(product_url)
            gallery = scraped.get("images") or []
            rendered_video = process_single_deal(
                title=scraped["title"],
                deal_price=scraped.get("deal_price") or scraped.get("price") or pending_deal.get("deal_price", "Special Price"),
                original_price=scraped.get("original_price", "") or pending_deal.get("original_price", ""),
                discount=scraped.get("discount", "") or pending_deal.get("discount", ""),
                features=scraped.get("features", "") or pending_deal.get("features", ""),
                image_url=gallery[0] if gallery else pending_deal.get("image_url", ""),
                gallery_urls=gallery or pending_deal.get("gallery_urls"),
                affiliate_url=scraped.get("affiliate_url", "") or pending_deal.get("affiliate_url", ""),
                upload=upload,
            )
        else:
            rendered_video = process_single_deal(
                title=pending_deal.get("title", "Flash Deal"),
                deal_price=pending_deal.get("deal_price", "Special Price"),
                original_price=pending_deal.get("original_price", ""),
                discount=pending_deal.get("discount", ""),
                features=pending_deal.get("features", ""),
                image_path=pending_deal.get("image_path", ""),
                image_url=pending_deal.get("image_url", ""),
                gallery_urls=pending_deal.get("gallery_urls"),
                affiliate_url=pending_deal.get("affiliate_url", ""),
                upload=upload,
            )

        deals[pending_idx]["status"] = "completed"
        deals[pending_idx]["completed_at"] = datetime.now().isoformat()
        deals[pending_idx]["video_output"] = str(rendered_video)
        save_queue(deals, queue_path)
        append_history(pending_deal, str(rendered_video))

        # Auto-sync to Google Sheet and local trackers
        try:
            from pipeline.tracker import log_deal_to_trackers
            from pipeline.fetch_deal import extract_asin
            aff_url = pending_deal.get("affiliate_url", "")
            try:
                asin = pending_deal.get("asin") or extract_asin(aff_url)
            except Exception:
                asin = pending_deal.get("id", "")
            log_deal_to_trackers(
                title=pending_deal.get("title", "Flash Deal"),
                asin=asin,
                deal_price=pending_deal.get("deal_price", ""),
                original_price=pending_deal.get("original_price", ""),
                discount=pending_deal.get("discount", ""),
                affiliate_url=aff_url,
                video_id="",
                status="Uploaded (Ready to Tag)" if upload else "Rendered Local",
            )
        except Exception as te:
            print(f"Tracker sync note: {te}")

        print(f"✓ Deal '{pending_deal.get('title')}' completed & synced to Google Sheet: {rendered_video.name}")
        return rendered_video

    except Exception as e:
        print(f"❌ Error processing deal: {e}")
        deals[pending_idx]["status"] = "failed"
        deals[pending_idx]["error"] = str(e)
        save_queue(deals, queue_path)
        return None


def run_scheduler(interval_minutes: int = 180, upload: bool = False, run_once: bool = False):
    """Runs periodic publishing cycle."""
    print("=" * 65)
    print("⏰ AUTONOMOUS AFFILIATE SHORTS SCHEDULER ACTIVE")
    print(f"   Interval: Every {interval_minutes} minutes")
    print(f"   Upload to YouTube: {'YES (UNLISTED)' if upload else 'NO (Local Only)'}")
    print(f"   Queue File: {QUEUE_FILE.resolve()}")
    print("=" * 65)

    while True:
        process_next_deal(upload=upload)
        if run_once:
            print("\nSingle run complete (--once). Exiting scheduler.")
            break

        print(f"\nSleeping for {interval_minutes} minutes until next scheduled cycle...")
        try:
            time.sleep(interval_minutes * 60)
        except KeyboardInterrupt:
            print("\nScheduler stopped by user.")
            break


def main():
    parser = argparse.ArgumentParser(description="Autonomous Deals Queue & Publishing Scheduler")
    parser.add_argument("--interval-minutes", type=int, default=180, help="Minutes between video runs (default: 180 = 3 hrs)")
    parser.add_argument("--upload", action="store_true", help="Enable automated YouTube upload (UNLISTED)")
    parser.add_argument("--once", action="store_true", help="Process only the next pending deal and exit")
    parser.add_argument("--queue", type=str, default="deals_queue.json", help="Path to deals queue JSON")
    args = parser.parse_args()

    run_scheduler(
        interval_minutes=args.interval_minutes,
        upload=args.upload,
        run_once=args.once,
    )


if __name__ == "__main__":
    main()

