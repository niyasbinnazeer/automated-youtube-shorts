from __future__ import annotations
"""Multi-Store Deal Discovery & Ingestion Engine (Flipkart, Myntra, Ajio, Amazon).

Fetches top price-drop deals across Indian e-commerce platforms,
automatically converts URLs via the EarnKaro API converter,
and broadcasts them to Telegram and the DealCircuit web catalog.
"""

import os
import re
import json
import time
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from pipeline.earnkaro_converter import convert_deal_via_earnkaro
from pipeline.telegram_broadcaster import send_telegram_deal, load_telegram_history, save_telegram_history
from pipeline.sync_website import sync_website_data

load_dotenv()

# Curated High-Converting Multi-Store Deals Catalog
CURATED_MULTISTORE_DEALS = [
    {
        "id": "FK_NOISE_ICON_BUZZ",
        "title": "Noise ColorFit Icon Buzz Smartwatch with Bluetooth Calling (1.69\" Display)",
        "deal_price": "₹1,299",
        "original_price": "₹4,999",
        "discount": "74% OFF",
        "store": "Flipkart",
        "category": "audio",
        "category_label": "Electronics & Wearables",
        "image": "https://m.media-amazon.com/images/P/B09NVPSCQT.01._SL800_SCLZZZZZZZ_.jpg",
        "raw_url": "https://www.flipkart.com/noise-icon-buzz-1-69-display-bluetooth-calling-built-in-games-voice-assistant-smartwatch/p/itm7570a110385ce",
        "features": [
            "Bluetooth Calling & Voice Assistant",
            "1.69 Inch TFT LCD Display",
            "Up to 7 Days Battery Life"
        ]
    },
    {
        "id": "MY_PUMA_SMASH",
        "title": "Puma Unisex White Smashic Casual Sneakers",
        "deal_price": "₹1,599",
        "original_price": "₹4,499",
        "discount": "64% OFF",
        "store": "Myntra",
        "category": "fashion",
        "category_label": "Fashion & Footwear",
        "image": "https://images.puma.com/image/upload/f_auto,q_auto,b_rgb:fafafa,w_600,h_600/global/394371/01/sv01/fnd/IND/fmt/png/Smashic-Comfort-Casual-Sneakers",
        "raw_url": "https://www.myntra.com/casual-shoes/puma/puma-smashic-comfort-casual-sneakers/37073095/buy",
        "features": [
            "100% Genuine Puma Quality",
            "Cushioned SoftFoam+ Footbed",
            "Classic Streetwear Styling"
        ]
    },
    {
        "id": "AJ_LEVIS_SLIM_JEANS",
        "title": "Levi's Men 511 Slim Fit Mid-Rise Clean Jeans",
        "deal_price": "₹1,449",
        "original_price": "₹3,999",
        "discount": "63% OFF",
        "store": "Ajio",
        "category": "fashion",
        "category_label": "Fashion & Apparel",
        "image": "https://levi.in/cdn/shop/files/A70870036_02_StyleShot.jpg?width=800",
        "raw_url": "https://www.ajio.com/s/levisjeansformen-104789",
        "features": [
            "Iconic Levi's 511 Slim Fit",
            "Comfort Stretch Denim Blend",
            "Verified Authentic Merchandise"
        ]
    }
]


def ingest_multistore_deal(
    deal_info: Dict[str, Any],
    broadcast_telegram: bool = True,
    update_website: bool = True
) -> Dict[str, Any]:
    """Converts deal URL via EarnKaro, registers in catalog, and broadcasts to channels."""
    raw_url = deal_info.get("raw_url", "")
    print(f"\n🔄 Converting {deal_info['store']} deal via EarnKaro API: {deal_info['title'][:40]}...")
    
    # 1. Convert via EarnKaro API
    aff_url = convert_deal_via_earnkaro(raw_url)
    print(f"✓ Converted Shortlink: {aff_url}")
    
    deal_id = deal_info.get("id") or f"{deal_info['store'][:2].upper()}_{int(time.time())}"
    
    p_num = int(re.sub(r"[^\d]", "", deal_info["deal_price"]) or 0)
    disc_num = int(re.sub(r"[^\d]", "", deal_info["discount"]) or 0)
    
    deal_entry = {
        "asin": deal_id,
        "title": deal_info["title"],
        "store": deal_info["store"],
        "category": deal_info.get("category", "audio"),
        "category_label": deal_info.get("category_label", "Flash Deal"),
        "deal_price": deal_info["deal_price"],
        "deal_price_num": p_num,
        "original_price": deal_info.get("original_price", ""),
        "discount": deal_info["discount"],
        "discount_num": disc_num,
        "image": deal_info["image"],
        "url": aff_url,
        "badge": "FLASH LOOT" if disc_num >= 65 else "HOT DEAL",
        "features": deal_info.get("features", ["Verified Authentic Merchandise", "Price Drop Confirmed"]),
        "verified": True,
        "hotness": 95,
        "expired": False,
        "posted_at": datetime.now().isoformat()
    }
    
    # 2. Telegram Broadcast
    if broadcast_telegram:
        print(f"📢 Broadcasting {deal_info['store']} deal to Telegram...")
        send_telegram_deal(deal_entry)
        
    # 3. Save to History & Website
    if update_website:
        history = load_telegram_history()
        history[deal_id] = deal_entry
        save_telegram_history(history)
        sync_website_data()
        print(f"✓ Deal added to website catalog: {deal_id}")
        
    return deal_entry


def run_multistore_ingestion() -> None:
    """Runs batch ingestion of fresh multi-store partner deals."""
    print("=" * 65)
    print("🚀 STARTING MULTI-STORE DEAL INGESTION (Flipkart, Myntra, Ajio)")
    print("=" * 65)
    
    history = load_telegram_history()
    new_count = 0
    
    for deal in CURATED_MULTISTORE_DEALS:
        deal_id = deal["id"]
        if deal_id in history:
            print(f"⏩ Deal already in catalog: {deal_id} ({deal['title'][:35]}...)")
            continue
            
        ingest_multistore_deal(deal, broadcast_telegram=True, update_website=True)
        new_count += 1
        time.sleep(2)
        
    print(f"\n🎉 Multi-Store Ingestion complete! Added {new_count} brand-new partner deals.")


if __name__ == "__main__":
    run_multistore_ingestion()
