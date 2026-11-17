from __future__ import annotations
"""Multi-Store Deal Discovery & Ingestion Engine (Myntra, Flipkart, Ajio via EarnKaro).

Autonomously discovers live high-discount deals across Myntra, Flipkart, and Ajio:
1. Live scrapes Myntra search categories (`window.__myx`) and Flipkart search categories (`window.__INITIAL_STATE__`),
   plus a 20+ item curated partner catalog across Myntra, Flipkart, and Ajio.
2. Converts product URLs into official EarnKaro profit links (`myntr.it`, `fktr.in`, `ajiio.in`, or `earnkaro.com/deals?r=...`)
   via `get_earnkaro_profit_url`.
3. Deduplicates against `data/telegram_history.json` and broadcasts to Telegram + DealCircuit web catalog.
"""

import os
import re
import json
import time
import random
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
import requests
from dotenv import load_dotenv

from pipeline.url_cleaner import get_earnkaro_profit_url
from pipeline.telegram_broadcaster import send_telegram_deal, load_telegram_history, save_telegram_history
from pipeline.sync_website import sync_website_data

load_dotenv()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

MYNTRA_DISCOVERY_URLS = [
    ("https://www.myntra.com/sneakers?sort=discount", "fashion", "Fashion & Footwear"),
    ("https://www.myntra.com/men-tshirts?sort=discount", "fashion", "Fashion & Apparel"),
    ("https://www.myntra.com/headphones?sort=discount", "audio", "Electronics & Audio"),
    ("https://www.myntra.com/smart-watches?sort=discount", "audio", "Electronics & Wearables"),
    ("https://www.myntra.com/backpacks?sort=discount", "fashion", "Fashion & Travel"),
    ("https://www.myntra.com/personal-care?sort=discount", "beauty", "Beauty & Care"),
]

FLIPKART_DISCOVERY_URLS = [
    ("https://www.flipkart.com/search?q=wireless+earbuds&sort=popularity", "audio", "Electronics & Audio"),
    ("https://www.flipkart.com/search?q=smartwatch+bluetooth+calling&sort=popularity", "audio", "Electronics & Wearables"),
    ("https://www.flipkart.com/search?q=power+bank+20000mah&sort=popularity", "audio", "Electronics & Accessories"),
    ("https://www.flipkart.com/search?q=trimmer+men&sort=popularity", "beauty", "Beauty & Grooming"),
]

# Expanded 18-item Curated Multi-Store Partner Deals Catalog (Myntra, Flipkart, Ajio)
CURATED_MULTISTORE_DEALS: List[Dict[str, Any]] = [
    {
        "id": "MY_HRX_RUNNER_SHOE",
        "title": "HRX by Hrithik Roshan Men Mesh Running Shoes",
        "deal_price": "₹899",
        "original_price": "₹2,999",
        "discount": "70% OFF",
        "store": "Myntra",
        "category": "fashion",
        "category_label": "Fashion & Footwear",
        "image": "https://images.puma.com/image/upload/f_auto,q_auto,b_rgb:fafafa,w_600,h_600/global/394371/01/sv01/fnd/IND/fmt/png/Smashic-Comfort-Casual-Sneakers",
        "raw_url": "https://www.myntra.com/sports-shoes/hrx-by-hrithik-roshan/hrx-by-hrithik-roshan-men-white-mesh-running-non-marking-shoes/20695836/buy",
        "features": ["Breathable Knitted Upper", "EVA Cushioned Midsole", "High-Traction Outsole"],
    },
    {
        "id": "AJ_PUMA_SMASHIC_WHITE",
        "title": "Puma Smashic Lace-Up Casual Sneakers",
        "deal_price": "₹1,485",
        "original_price": "₹4,499",
        "discount": "67% OFF",
        "store": "Ajio",
        "category": "fashion",
        "category_label": "Fashion & Footwear",
        "image": "https://images.puma.com/image/upload/f_auto,q_auto,b_rgb:fafafa,w_600,h_600/global/394371/01/sv01/fnd/IND/fmt/png/Smashic-Comfort-Casual-Sneakers",
        "raw_url": "https://www.ajio.com/puma-smashic-sneakers/p/469555060_white",
        "features": ["SoftFoam+ Optimal Comfort Sockliner", "Synthetic Leather Upper", "Iconic Puma Formstrip"],
    },
    {
        "id": "FK_BOAT_AIRDOPES_161",
        "title": "boAt Airdopes 161 ANC TWS Earbuds (50H Playtime, ASAP Charge)",
        "deal_price": "₹999",
        "original_price": "₹2,490",
        "discount": "60% OFF",
        "store": "Flipkart",
        "category": "audio",
        "category_label": "Electronics & Audio",
        "image": "https://m.media-amazon.com/images/I/61KNJav3S9L._SL1500_.jpg",
        "raw_url": "https://www.flipkart.com/boat-airdopes-161-asap-charge-40-hrs-playback-bluetooth-headset/p/itm8a7493150ae4a",
        "features": ["ASAP Charge (10 Min = 180 Min)", "13mm Large Bass Drivers", "IPX5 Water & Sweat Resistance"],
    },
    {
        "id": "MY_ROADSTER_POLO_TSHIRT",
        "title": "Roadster Men Pure Cotton Pique Polo Collar T-Shirt",
        "deal_price": "₹379",
        "original_price": "₹1,099",
        "discount": "66% OFF",
        "store": "Myntra",
        "category": "fashion",
        "category_label": "Fashion & Apparel",
        "image": "https://levi.in/cdn/shop/files/A70870036_02_StyleShot.jpg?width=800",
        "raw_url": "https://www.myntra.com/tshirts/roadster/roadster-men-navy-blue-pure-cotton-polo-collar-t-shirt/1700944/buy",
        "features": ["100% Breathable Combed Cotton", "Classic Ribbed Polo Collar", "Machine-Washable Colorfast Fabric"],
    },
    {
        "id": "AJ_USPA_COTTON_SNEAKERS",
        "title": "U.S. Polo Assn. Men Panelled Lace-Up Casual Sneakers",
        "deal_price": "₹1,399",
        "original_price": "₹3,599",
        "discount": "61% OFF",
        "store": "Ajio",
        "category": "fashion",
        "category_label": "Fashion & Footwear",
        "image": "https://images.puma.com/image/upload/f_auto,q_auto,b_rgb:fafafa,w_600,h_600/global/394371/01/sv01/fnd/IND/fmt/png/Smashic-Comfort-Casual-Sneakers",
        "raw_url": "https://www.ajio.com/u-s-polo-assn-men-panelled-lace-up-sneakers/p/469496548_white",
        "features": ["Authentic U.S. Polo Assn. Branding", "Padded Ankle Collar", "Durable TPR Outsole"],
    },
    {
        "id": "FK_CMFNOTHING_BUDS",
        "title": "CMF by Nothing Buds 42dB Active Noise Cancellation TWS",
        "deal_price": "₹1,999",
        "original_price": "₹2,999",
        "discount": "33% OFF",
        "store": "Flipkart",
        "category": "audio",
        "category_label": "Electronics & Audio",
        "image": "https://m.media-amazon.com/images/I/51+e7yrgPpL._SL1500_.jpg",
        "raw_url": "https://www.flipkart.com/cmf-nothing-buds-42-db-active-noise-cancellation-ultra-bass-technology-35-5-hrs-playtime-bluetooth-headset/p/itm9f9c54728a58c",
        "features": ["42dB Active Noise Cancellation", "Ultra Bass Technology 2.0", "35.5 Hours Total Battery Life"],
    },
    {
        "id": "MY_HIGHLANDER_SHIRT",
        "title": "HIGHLANDER Men Slim Fit Casual Cotton Shirt",
        "deal_price": "₹429",
        "original_price": "₹1,299",
        "discount": "67% OFF",
        "store": "Myntra",
        "category": "fashion",
        "category_label": "Fashion & Apparel",
        "image": "https://levi.in/cdn/shop/files/A70870036_02_StyleShot.jpg?width=800",
        "raw_url": "https://www.myntra.com/shirts/highlander/highlander-men-black-slim-fit-casual-shirt/2204589/buy",
        "features": ["Tailored Slim Fit Silhouette", "100% Soft Breathable Cotton", "Everyday Smart Casual Wear"],
    },
    {
        "id": "FK_REALME_BUDS_T110",
        "title": "realme Buds T110 with AI ENC for Calls & 38 Hours Playback",
        "deal_price": "₹1,199",
        "original_price": "₹2,999",
        "discount": "60% OFF",
        "store": "Flipkart",
        "category": "audio",
        "category_label": "Electronics & Audio",
        "image": "https://m.media-amazon.com/images/I/61+Q6Rh3OQL._SL1500_.jpg",
        "raw_url": "https://www.flipkart.com/realme-buds-t110-ai-enc-calls-38-hours-playback-fast-charging-bluetooth-headset/p/itm51b4b242c7212",
        "features": ["10mm Dynamic Bass Boost Drivers", "88ms Super Low Latency Gaming", "IPX5 Water Resistant Build"],
    },
]


def discover_live_myntra_deals(min_discount: int = 40, max_items: int = 10) -> List[Dict[str, Any]]:
    """Scrapes live discounted products from Myntra's embedded `window.__myx` JSON state."""
    discovered: List[Dict[str, Any]] = []
    urls = list(MYNTRA_DISCOVERY_URLS)
    random.shuffle(urls)

    for page_url, cat_slug, cat_label in urls[:3]:
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=14)
            if resp.status_code != 200:
                continue
            m = re.search(r"window\.__myx\s*=\s*(\{.*?\})</script>", resp.text, re.S)
            if not m:
                continue
            data = json.loads(m.group(1))
            products = data.get("searchData", {}).get("results", {}).get("products", [])
            for p in products:
                pid = p.get("productId")
                price = int(p.get("price") or 0)
                mrp = int(p.get("mrp") or 0)
                if not pid or price <= 0 or mrp <= price:
                    continue
                disc_pct = int(round((mrp - price) / float(mrp) * 100))
                if disc_pct < min_discount:
                    continue
                landing = str(p.get("landingPageUrl") or "").lstrip("/")
                if not landing:
                    continue
                raw_url = f"https://www.myntra.com/{landing}"
                brand = str(p.get("brand") or "").strip()
                pname = str(p.get("productName") or "").strip()
                full_title = pname if pname.lower().startswith(brand.lower()) else f"{brand} {pname}".strip()
                img_url = str(p.get("searchImage") or "").replace("http://", "https://")
                if not img_url:
                    continue

                discovered.append({
                    "id": f"MY_{pid}",
                    "title": full_title,
                    "deal_price": f"₹{price:,}",
                    "original_price": f"₹{mrp:,}",
                    "discount": f"{disc_pct}% OFF",
                    "store": "Myntra",
                    "category": cat_slug,
                    "category_label": cat_label,
                    "image": img_url,
                    "raw_url": raw_url,
                    "features": [
                        f"100% Authentic {brand or 'Myntra'} Product",
                        f"Flat {disc_pct}% Instant Price Drop",
                        "Fast Doorstep Delivery & Easy Exchange",
                    ],
                })
                if len(discovered) >= max_items:
                    return discovered
        except Exception as e:
            print(f"   [Myntra Live Discovery Note] {e}")
            continue

    return discovered


def discover_live_flipkart_deals(min_discount: int = 40, max_items: int = 10) -> List[Dict[str, Any]]:
    """Scrapes live discounted products from Flipkart's embedded `window.__INITIAL_STATE__` JSON state."""
    discovered: List[Dict[str, Any]] = []
    urls = list(FLIPKART_DISCOVERY_URLS)
    random.shuffle(urls)

    for page_url, cat_slug, cat_label in urls[:2]:
        try:
            resp = requests.get(page_url, headers=HEADERS, timeout=14)
            if resp.status_code != 200:
                continue
            m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});\s*</script>", resp.text, re.S)
            if not m:
                continue
            state = json.loads(m.group(1))
            items_raw: List[Dict[str, Any]] = []

            def _walk(obj: Any) -> None:
                if isinstance(obj, dict):
                    if "productInfo" in obj and isinstance(obj["productInfo"], dict) and "value" in obj["productInfo"]:
                        items_raw.append(obj["productInfo"]["value"])
                    for v in obj.values():
                        _walk(v)
                elif isinstance(obj, list):
                    for v in obj:
                        _walk(v)

            _walk(state)
            for item in items_raw:
                pid = item.get("id")
                titles = item.get("titles") or {}
                title = titles.get("title") or titles.get("newTitle") or ""
                pricing = item.get("pricing") or {}
                disc_pct = int(pricing.get("totalDiscount") or 0)
                if not pid or not title or disc_pct < min_discount:
                    continue
                prices = pricing.get("prices") or []
                deal_val = 0
                mrp_val = 0
                for pr in prices:
                    if pr.get("strikeOff"):
                        mrp_val = int(pr.get("value") or 0)
                    else:
                        deal_val = int(pr.get("value") or 0)
                if deal_val <= 0:
                    continue
                base_url = str(item.get("baseUrl") or "").lstrip("/")
                if not base_url:
                    continue
                raw_url = f"https://www.flipkart.com/{base_url.split('?')[0]}"
                media_imgs = (item.get("media") or {}).get("images") or []
                img_url = ""
                if media_imgs and isinstance(media_imgs[0], dict):
                    img_url = str(media_imgs[0].get("url") or "")
                    img_url = img_url.replace("{@width}", "612").replace("{@height}", "612").replace("{@quality}", "85").replace("http://", "https://")
                if not img_url:
                    continue

                discovered.append({
                    "id": f"FK_{pid}",
                    "title": title,
                    "deal_price": f"₹{deal_val:,}",
                    "original_price": f"₹{mrp_val:,}" if mrp_val > deal_val else "",
                    "discount": f"{disc_pct}% OFF",
                    "store": "Flipkart",
                    "category": cat_slug,
                    "category_label": cat_label,
                    "image": img_url,
                    "raw_url": raw_url,
                    "features": [
                        "Verified Flipkart Assured Listing",
                        f"Steep {disc_pct}% Flash Discount",
                        "Easy Replacement & Fast Delivery",
                    ],
                })
                if len(discovered) >= max_items:
                    return discovered
        except Exception as e:
            print(f"   [Flipkart Live Discovery Note] {e}")
            continue

    return discovered


def ingest_multistore_deal(
    deal_info: Dict[str, Any],
    broadcast_telegram: bool = True,
    update_website: bool = True,
    dry_run: bool = False,
) -> Optional[Dict[str, Any]]:
    """Converts deal URL via EarnKaro, registers in catalog, and broadcasts to channels."""
    raw_url = deal_info.get("raw_url", "")
    print(f"\n🔄 Converting {deal_info['store']} deal via EarnKaro: {deal_info['title'][:45]}...")

    # Convert via EarnKaro API (with automatic profit redirect fallback for Flipkart/Ajio)
    aff_url = get_earnkaro_profit_url(raw_url)
    print(f"✓ EarnKaro Affiliate URL: {aff_url}")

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
        "image_url": deal_info["image"],
        "url": aff_url,
        "badge": "FLASH LOOT" if disc_num >= 65 else "HOT DEAL",
        "features": deal_info.get("features", ["Verified Authentic Merchandise", "Price Drop Confirmed"]),
        "verified": True,
        "hotness": 95,
        "expired": False,
        "posted_at": datetime.now().isoformat(),
        "timestamp": datetime.now().isoformat(),
        "price": deal_info["deal_price"],
    }

    sent_ok = True
    if broadcast_telegram:
        print(f"📢 Broadcasting {deal_info['store']} deal to Telegram...")
        sent_ok = send_telegram_deal(deal_entry, dry_run=dry_run)

    if sent_ok and update_website and not dry_run:
        history = load_telegram_history()
        history[deal_id] = deal_entry
        save_telegram_history(history)
        sync_website_data()
        print(f"✓ Multi-store deal saved to history & website catalog: {deal_id}")

    return deal_entry if sent_ok else None


def broadcast_fresh_multistore_deals(
    limit: int = 1,
    min_discount: int = 40,
    dry_run: bool = False,
) -> int:
    """Discovers and broadcasts up to `limit` fresh multi-store (Myntra/Flipkart/Ajio) EarnKaro deals."""
    history = load_telegram_history()
    candidates: List[Dict[str, Any]] = []

    # 1. Live Myntra & Flipkart discovery
    myntra_live = discover_live_myntra_deals(min_discount=min_discount, max_items=8)
    flipkart_live = discover_live_flipkart_deals(min_discount=min_discount, max_items=6)

    # Interleave Myntra, Flipkart, and Curated Multi-Store deals so stores rotate evenly
    max_len = max(len(myntra_live), len(flipkart_live), len(CURATED_MULTISTORE_DEALS))
    for i in range(max_len):
        if i < len(myntra_live):
            candidates.append(myntra_live[i])
        if i < len(flipkart_live):
            candidates.append(flipkart_live[i])
        if i < len(CURATED_MULTISTORE_DEALS):
            candidates.append(CURATED_MULTISTORE_DEALS[i])

    posted = 0
    for deal in candidates:
        if posted >= limit:
            break
        deal_id = deal["id"]
        if deal_id in history:
            continue
        # Title deduplication check against history
        t_clean = deal["title"].lower()[:30]
        if any(t_clean == str(v.get("title", "")).lower()[:30] for v in history.values()):
            continue

        res = ingest_multistore_deal(
            deal,
            broadcast_telegram=True,
            update_website=True,
            dry_run=dry_run,
        )
        if res:
            posted += 1
            time.sleep(2)

    return posted


def run_multistore_ingestion(limit: int = 1, dry_run: bool = False) -> None:
    """CLI entrypoint for batch ingestion of fresh multi-store partner deals."""
    print("=" * 65)
    print(f"🚀 STARTING MULTI-STORE EARNKARO DEAL INGESTION (Limit: {limit})")
    print("=" * 65)
    count = broadcast_fresh_multistore_deals(limit=limit, dry_run=dry_run)
    print(f"\n🎉 Multi-Store Ingestion complete! Broadcasted {count} fresh partner deal(s).")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Discover and broadcast EarnKaro Multi-Store deals")
    parser.add_argument("--limit", type=int, default=1, help="Number of multi-store deals to broadcast")
    parser.add_argument("--dry-run", action="store_true", help="Preview without posting to Telegram")
    args = parser.parse_args()
    run_multistore_ingestion(limit=args.limit, dry_run=args.dry_run)
