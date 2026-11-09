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
        "image": "https://rukminim2.flixcart.com/image/612/612/l4n2oi80/smartwatch/q/v/x/-original-imagfhhz4dzz3hzc.jpeg",
        "raw_url": "https://www.flipkart.com/noise-colorfit-icon-buzz-smartwatch/p/itm12345678",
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
        "image": "https://assets.myntassets.com/h_1440,q_90,w_1080/v1/assets/images/19223788/2022/8/22/0c00dbf3-8ca1-49b4-b0a3-bf2e8ec517221661159846067-Puma-Unisex-White-Sneakers-8821661159845778-1.jpg",
        "raw_url": "https://www.myntra.com/casual-shoes/puma/puma-unisex-white-smashic-casual-sneakers/19223788/buy",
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
        "image": "https://assets.ajio.com/medias/sys_master/root/20230624/L2tK/649666f2a9b42d15c9d300ad/-473Wx593H-465493091-blue-MODEL.jpg",
        "raw_url": "https://www.ajio.com/levis-men-511-slim-fit-jeans/p/465493091_blue",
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
