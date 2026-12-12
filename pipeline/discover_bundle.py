from __future__ import annotations
"""Multi-Product Discovery & Input Engine for 16:9 Long-Form Compilations.

Supports:
1. Theme + Price Ceiling discovery (e.g. --theme "Useful Amazon Gadgets" --max-price 499 --count 7)
2. Explicit list of 7 Amazon URLs or 10-character ASINs
3. Scraping title, deal_price, original_price, discount %, star rating, features, and 3-4 high-res gallery images per item, with local image caching and resilient fallback pool.
"""

import os
import re
import json
import urllib.parse
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

from pipeline.fetch_deal import fetch_amazon_deal, extract_asin, HEADERS, ASSOCIATE_TAG, amazon_session
from pipeline.discover_deals import TECH_DEAL_HUBS, EXCLUDED_KEYWORDS, TECH_KEYWORDS, FALLBACK_TECH_DEALS, _keyword_hit
from pipeline.deal_scraper import download_product_image

load_dotenv()

LONGFORM_HISTORY_FILE = Path("data/longform_history.json")

# 35-Day Monthly Topic Rotation Schedule (Zero Topic Repeat Within Any 31-Day Month!)
MONTHLY_TOPIC_ROTATION: List[Dict[str, Any]] = [
    {"id": "topic_01", "theme": "Useful Everyday Tech Gadgets", "max_price": 499, "query": "useful tech gadgets under 499"},
    {"id": "topic_02", "theme": "Wireless Earbuds & Bass Audio Finds", "max_price": 999, "query": "wireless earbuds neckband under 999"},
    {"id": "topic_03", "theme": "Work From Home Desk Setup Upgrades", "max_price": 799, "query": "desk accessories laptop stand mouse pad"},
    {"id": "topic_04", "theme": "Fast Chargers & Unbreakable Braided Cables", "max_price": 499, "query": "fast charging braided type c cable adapter"},
    {"id": "topic_05", "theme": "Smartwatches & Fitness Trackers on Sale", "max_price": 1499, "query": "bluetooth calling smartwatch under 1500"},
    {"id": "topic_06", "theme": "Smartphone Photography & Creator Accessories", "max_price": 699, "query": "mobile tripod ring light microphone"},
    {"id": "topic_07", "theme": "Gaming Mice, Pads & Low-Latency Gear", "max_price": 999, "query": "gaming mouse rgb mousepad gaming earbuds"},
    {"id": "topic_08", "theme": "High-Speed Pendrives, SD Cards & USB Hubs", "max_price": 699, "query": "usb 3.0 pendrive 64gb type c otg hub"},
    {"id": "topic_09", "theme": "Smart Home LED Lighting & Plugs", "max_price": 599, "query": "smart wifi plug led strip light motion sensor"},
    {"id": "topic_10", "theme": "Pocket Tech Gadgets Under Rs. 299", "max_price": 299, "query": "tech accessories gadgets under 299"},
    {"id": "topic_11", "theme": "Power Banks & Travel Charging Essentials", "max_price": 1499, "query": "20000mah fast charging power bank travel"},
    {"id": "topic_12", "theme": "Laptop Cooling Pads, Stands & Cleaners", "max_price": 599, "query": "laptop stand cooling pad keyboard cleaner"},
    {"id": "topic_13", "theme": "Bluetooth Speakers & Portable Soundbars", "max_price": 999, "query": "portable bluetooth speaker under 999"},
    {"id": "topic_14", "theme": "Car & Bike Smart Tech Accessories", "max_price": 699, "query": "car fast charger mobile holder tire inflator"},
    {"id": "topic_15", "theme": "Wireless Keyboards & Silent Office Mice", "max_price": 899, "query": "wireless mouse silent keyboard combo"},
    {"id": "topic_16", "theme": "Smart Kitchen & Time-Saving Appliances", "max_price": 999, "query": "electric kettle mini chopper kitchen gadget"},
    {"id": "topic_17", "theme": "Men's Grooming Trimmers & Styling Tech", "max_price": 999, "query": "cordless beard trimmer men grooming"},
    {"id": "topic_18", "theme": "Type-C Audio, DAC Adapters & Wired Earphones", "max_price": 499, "query": "type c earphones wired mic dac"},
    {"id": "topic_19", "theme": "Cable Organizers,Pouches & Tech EDC Gear", "max_price": 399, "query": "cable organizer gadget pouch velcro straps"},
    {"id": "topic_20", "theme": "Wi-Fi Range Extenders & Gigabit LAN Gear", "max_price": 999, "query": "wifi repeater cat6 ethernet cable router"},
    {"id": "topic_21", "theme": "Study Table Lamps & Rechargeable Lights", "max_price": 699, "query": "rechargeable led desk lamp study light"},
    {"id": "topic_22", "theme": "TWS Earbuds With Active Noise Cancellation", "max_price": 1499, "query": "anc tws earbuds quad mic enc"},
    {"id": "topic_23", "theme": "Smart Weighing Scales & Health Gadgets", "max_price": 799, "query": "digital weight machine kitchen scale"},
    {"id": "topic_24", "theme": "Multi-Plug Surge Protectors & Extension Boards", "max_price": 599, "query": "surge protector power strip usb extension"},
    {"id": "topic_25", "theme": "Laptop Sleeves, Backpacks & Tech Carry Cases", "max_price": 799, "query": "water resistant laptop sleeve bag 15.6"},
    {"id": "topic_26", "theme": "Magnetic MagSafe & Wireless Charging Gear", "max_price": 999, "query": "wireless charger magsafe stand"},
    {"id": "topic_27", "theme": "Action Camera Mounts & Vlogging Grips", "max_price": 599, "query": "phone stabilizer grip mount tripod"},
    {"id": "topic_28", "theme": "Smart Security Cameras & Door Sensors", "max_price": 1499, "query": "wifi smart security camera 360"},
    {"id": "topic_29", "theme": "Mini Fans, Humidifiers & Desk Coolers", "max_price": 599, "query": "usb desk fan mini humidifier"},
    {"id": "topic_30", "theme": " Hostel & College Student Must-Have Gadgets", "max_price": 499, "query": "hostel gadgets electric kettle extension"},
    {"id": "topic_31", "theme": "Mega Loot Deals: 70% To 85% Off Tech Steals", "max_price": 999, "query": "electronics clearance deal headphones"},
    {"id": "topic_32", "theme": "Best Budget Gadgets Under Rs. 199", "max_price": 199, "query": "useful gadgets cables stands under 199"},
]


def load_longform_history(history_path: Path = LONGFORM_HISTORY_FILE) -> Dict[str, Any]:
    """Loads the 30-day rolling history of published long-form topics and featured ASINs."""
    if history_path.exists():
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {"episodes": []}


def select_next_non_repeating_topic(
    history_path: Path = LONGFORM_HISTORY_FILE,
    cooldown_days: int = 31,
) -> Dict[str, Any]:
    """Selects the next daily compilation theme that has NOT been used in the last `cooldown_days` (31 days)."""
    from datetime import datetime, timedelta
    hist = load_longform_history(history_path)
    episodes = hist.get("episodes", [])
    cutoff = datetime.now() - timedelta(days=cooldown_days)

    recent_topic_ids = set()
    recent_themes = set()
    for ep in episodes:
        try:
            ts = datetime.fromisoformat(ep.get("published_at", ""))
            if ts >= cutoff:
                if ep.get("topic_id"):
                    recent_topic_ids.add(ep["topic_id"])
                if ep.get("theme"):
                    recent_themes.add(ep["theme"].strip().lower())
        except Exception:
            continue

    for topic in MONTHLY_TOPIC_ROTATION:
        if topic["id"] not in recent_topic_ids and topic["theme"].strip().lower() not in recent_themes:
            return topic

    # If all 32 topics were exhausted, pick the oldest used one
    return MONTHLY_TOPIC_ROTATION[len(episodes) % len(MONTHLY_TOPIC_ROTATION)]


def get_recently_featured_longform_asins(
    history_path: Path = LONGFORM_HISTORY_FILE,
    cooldown_days: int = 30,
) -> set:
    """Returns ASINs featured in recent long-form episodes so products don't repeat either."""
    from datetime import datetime, timedelta
    hist = load_longform_history(history_path)
    cutoff = datetime.now() - timedelta(days=cooldown_days)
    used = set()
    for ep in hist.get("episodes", []):
        try:
            ts = datetime.fromisoformat(ep.get("published_at", ""))
            if ts >= cutoff:
                for a in ep.get("asins", []):
                    used.add(a)
        except Exception:
            continue
    return used


def record_longform_episode(
    topic_id: str,
    theme: str,
    max_price: int,
    items: List[Dict[str, Any]],
    video_id: Optional[str] = None,
    video_path: Optional[str] = None,
    history_path: Path = LONGFORM_HISTORY_FILE,
    skipped: bool = False,
) -> None:
    """Records a completed (or skipped) long-form compilation episode in `data/longform_history.json`.

    A skipped topic is recorded too, so tomorrow's run moves on to the next topic instead of retrying it.
    """
    from datetime import datetime
    history_path.parent.mkdir(parents=True, exist_ok=True)
    hist = load_longform_history(history_path)
    episodes = hist.get("episodes", [])
    episodes.append({
        "topic_id": topic_id,
        "theme": theme,
        "max_price": max_price,
        "asins": [it.get("asin", "") for it in items if it.get("asin")],
        "titles": [it.get("title", "") for it in items],
        "video_id": video_id or "",
        "video_path": str(video_path or ""),
        "published_at": datetime.now().isoformat(),
        **({"skipped": True} if skipped else {}),
    })
    hist["episodes"] = episodes[-90:]  # Keep 90-day history
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(hist, f, indent=2, ensure_ascii=False)
    print(f"✓ Recorded long-form episode '{theme}' in {history_path}")

# Curated Under-₹499 / Budget Tech Gadgets Pool (with 3-4 verified multi-angle gallery images)
CURATED_BUNDLE_GADGETS: List[Dict[str, Any]] = [
    {
        "asin": "B0DDHM6D3L",
        "title": "Portronics Conch Theta C Type-C Earphones",
        "deal_price": "₹299",
        "deal_price_num": 299,
        "original_price": "₹799",
        "discount": "63% OFF",
        "rating": "4.2 ★",
        "features": [
            "14.2mm Dynamic Bass Drivers",
            "Built-In HD Clear Microphone",
            "Direct USB Type-C Digital Connector",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0DDHM6D3L?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/51+btxzpfDL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/31jwfIOURoL.jpg",
        ],
    },
    {
        "asin": "B0G48KWP3C",
        "title": "boAt BassHeads 210 Wired In-Ear Earphones",
        "deal_price": "₹249",
        "deal_price_num": 249,
        "original_price": "₹599",
        "discount": "58% OFF",
        "rating": "4.3 ★",
        "features": [
            "10mm Super Extra Bass Drivers",
            "In-Line HD Microphone With Call Button",
            "Tangle-Free Flat Durable Cable",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0G48KWP3C?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/31c9i3JAuKL.jpg",
            "https://m.media-amazon.com/images/I/61KNJav3S9L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61m5Uu4OMJL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0CR6JQT6F",
        "title": "Portronics Konnect X 3A Fast Charging Cable",
        "deal_price": "₹129",
        "deal_price_num": 129,
        "original_price": "₹599",
        "discount": "78% OFF",
        "rating": "4.3 ★",
        "features": [
            "3A Rapid Fast Charging Support",
            "Unbreakable Nylon Braided Jacket",
            "480Mbps High-Speed Data Sync",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0CR6JQT6F?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/61d+F8v-hBL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/71a2H6b-P4L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B09YDFK58H",
        "title": "Portronics Toad 23 Wireless Optical Mouse",
        "deal_price": "₹279",
        "deal_price_num": 279,
        "original_price": "₹599",
        "discount": "53% OFF",
        "rating": "4.3 ★",
        "features": [
            "2.4GHz Plug-And-Play Nano Receiver",
            "Adjustable 1600 DPI Optical Sensor",
            "3 Million Click Ergonomic Switches",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B09YDFK58H?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/51I3+C-G8YL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61DjwgS4cbL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/51+e7yrgPpL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0B5LW5DFQ",
        "title": "SanDisk Ultra Flair 64GB USB 3.0 Pendrive",
        "deal_price": "₹469",
        "deal_price_num": 469,
        "original_price": "₹1,100",
        "discount": "57% OFF",
        "rating": "4.4 ★",
        "features": [
            "150MB/s High-Speed USB 3.0 Transfers",
            "Sleek Brushed Metal Casing",
            "SanDisk SecureAccess File Encryption",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0B5LW5DFQ?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/61DjwgS4cbL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61d+F8v-hBL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/51I3+C-G8YL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0B7J7NF7Z",
        "title": "Ambrane Unbreakable 60W Type-C PD Cable",
        "deal_price": "₹149",
        "deal_price_num": 149,
        "original_price": "₹399",
        "discount": "63% OFF",
        "rating": "4.2 ★",
        "features": [
            "60W Power Delivery Laptop & Phone Charge",
            "1.5 Meter Extra-Long Braided Cord",
            "10,000+ Bend Lifespan Durability",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0B7J7NF7Z?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/61d+F8v-hBL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/71a2H6b-P4L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+Q6Rh3OQL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0D78XSMSM",
        "title": "pTron Bassbuds Astra TWS Gaming Earbuds",
        "deal_price": "₹499",
        "deal_price_num": 499,
        "original_price": "₹2,899",
        "discount": "83% OFF",
        "rating": "4.2 ★",
        "features": [
            "34 Hours Total Playtime With Case",
            "45ms Ultra-Low Latency Gaming Mode",
            "Bluetooth 5.3 & Type-C Fast Charge",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0D78XSMSM?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/51+e7yrgPpL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+Q6Rh3OQL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/71k3gOik46L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61m5Uu4OMJL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0DB5RV1YQ",
        "title": "Samsung Original 45W Type-C Super Fast Charger",
        "deal_price": "₹999",
        "deal_price_num": 999,
        "original_price": "₹3,799",
        "discount": "74% OFF",
        "rating": "4.5 ★",
        "features": [
            "45W Super Fast Charging 2.0",
            "Gallium Nitride Compact Travel Form",
            "Over-Current & Short-Circuit Protection",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0DB5RV1YQ?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/51+e7yrgPpL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61epn29QG0L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61KNJav3S9L._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0F7Y54PJX",
        "title": "boAt Rockerz 113 Wireless Neckband",
        "deal_price": "₹699",
        "deal_price_num": 699,
        "original_price": "₹2,490",
        "discount": "72% OFF",
        "rating": "4.4 ★",
        "features": [
            "40 Hours Non-Stop Playback",
            "ENx Tech For Crystal Clear Calls",
            "BEAST Mode Low Latency & Dual Pairing",
        ],
        "affiliate_url": f"https://www.amazon.in/dp/B0F7Y54PJX?tag={ASSOCIATE_TAG}",
        "images": [
            "https://m.media-amazon.com/images/I/41YX5pqCzNL.jpg",
            "https://m.media-amazon.com/images/I/61KNJav3S9L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61m5Uu4OMJL._SL1500_.jpg",
        ],
    },
]


def _parse_price_num(price_str: str) -> int:
    digits = re.sub(r"[^\d.]", "", str(price_str or ""))
    if not digits:
        return 0
    try:
        return int(round(float(digits)))
    except Exception:
        return 0


def _normalize_features_list(raw_features: Union[str, List[str]]) -> List[str]:
    """Up to 3 real feature strings. No made-up filler: the renderer and script skip missing ones."""
    if isinstance(raw_features, list):
        items = [str(x).strip() for x in raw_features if str(x).strip()]
    else:
        sep = ";" if ";" in str(raw_features) else ","
        items = [x.strip() for x in str(raw_features or "").split(sep) if x.strip()]
    return items[:3]


_QUERY_STOPWORDS = {"under", "with", "and", "for", "the", "best", "mini", "type", "useful", "gadgets", "gadget",
                    "tech", "accessories", "deal", "deals", "smart", "electronics", "clearance"}


# Words that help an Amazon search but are too generic to prove a product fits the topic
# ("bluetooth" alone would let earbuds into a smartwatch episode).
_GENERIC_MATCH_WORDS = {"bluetooth", "wireless", "wired", "usb", "fast", "charging", "portable", "rechargeable",
                        "digital", "calling", "electric", "cordless", "led", "rgb", "wifi", "silent", "travel",
                        "water", "resistant", "high", "speed", "men", "office", "home", "power"}


def _query_terms(query: str) -> List[str]:
    """Meaningful product words from a topic's search query (drops prices, sizes and filler words)."""
    terms = []
    for w in re.findall(r"[a-z][a-z0-9.+-]*", (query or "").lower()):
        if len(w) >= 3 and w not in _QUERY_STOPWORDS and not re.fullmatch(r"\d+[a-z]*", w):
            terms.append(w)
    return terms


def _matches_topic(title: str, query: str) -> bool:
    """True when the product title shares at least one product word with the topic's query.

    Broad topics whose query has no specific product word (e.g. "tech accessories gadgets under 299")
    accept any tech item.
    """
    terms = [t for t in _query_terms(query) if t not in _GENERIC_MATCH_WORDS]
    if not terms:
        return _keyword_hit(title, TECH_KEYWORDS)
    low = (title or "").lower()
    # Match at the start of a word, so "pad" matches "pads" but not "iPad"
    return any(re.search(r"(?<![a-z])" + re.escape(t.rstrip("s")), low) for t in terms)


def _excluded_for_topic(title: str, query: str) -> bool:
    """Applies the channel's non-tech exclusions, except words the topic itself asks for (e.g. "kitchen")."""
    q = (query or "").lower()
    active = [kw for kw in EXCLUDED_KEYWORDS if kw not in q]
    return _keyword_hit(title, active)


def _search_amazon_theme_asins(theme: str, max_price: Optional[int] = None, limit: int = 25, query: str = "") -> List[str]:
    """Searches Amazon.in with the topic's own search words (falls back to the theme title) and extracts candidate ASINs.

    The generic bestseller hubs are no longer mixed in: they returned the same earbuds and cables for every topic.
    """
    asins: List[str] = []
    session = amazon_session()
    search_q = (query or theme).strip()
    encoded_q = urllib.parse.quote_plus(search_q)
    base = f"https://www.amazon.in/s?k={encoded_q}"
    price_filter = f"&rh=p_36%3A-{max_price * 100}" if max_price else ""
    search_urls = [
        base + price_filter,
        base + price_filter + "&page=2",
        base + price_filter + "&s=review-rank",
    ]

    for url in search_urls:
        try:
            resp = session.get(url, headers=HEADERS, timeout=12)
            if resp.status_code == 200:
                found = re.findall(r"/(?:dp|gp/product)/([A-Z0-9]{10})", resp.text)
                for a in found:
                    if a not in asins:
                        asins.append(a)
                        if len(asins) >= limit:
                            return asins
        except Exception:
            continue
    return asins


def _cache_item_gallery_images(item: Dict[str, Any], index: int, base_dir: Path) -> List[Path]:
    """Downloads up to 4 gallery images for an item and guarantees 3-4 valid local image paths."""
    asin = item.get("asin", f"item_{index}")
    img_dir = base_dir / "temp" / "longform" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    local_paths: List[Path] = []
    raw_imgs = item.get("images") or []
    for i, img_ref in enumerate(raw_imgs[:4]):
        if isinstance(img_ref, Path) and img_ref.exists():
            local_paths.append(img_ref.resolve())
        elif isinstance(img_ref, str) and Path(img_ref).exists():
            local_paths.append(Path(img_ref).resolve())
        elif isinstance(img_ref, str) and img_ref.startswith("http"):
            target = img_dir / f"{asin}_angle_{i}.jpg"
            if target.exists() and target.stat().st_size > 1000:
                local_paths.append(target.resolve())
            else:
                try:
                    dl = download_product_image(img_ref, target)
                    if dl.exists():
                        local_paths.append(dl.resolve())
                except Exception as e:
                    print(f"   [Image Cache Note] Could not download {img_ref}: {e}")

    # Fallback to existing sample_products if needed
    sample_dir = base_dir / "assets" / "sample_products"
    if not local_paths and sample_dir.exists():
        samples = sorted(sample_dir.glob("*.jpg"))
        if samples:
            local_paths.append(samples[index % len(samples)].resolve())

    # Ensure at least 3 gallery entries so the renderer can cycle 3-4 Ken Burns slides smoothly
    if local_paths:
        while len(local_paths) < 3:
            local_paths.append(local_paths[len(local_paths) % len(local_paths)])

    return local_paths[:4]


def discover_bundle_deals(
    theme: str = "Useful Amazon Gadgets",
    max_price: int = 499,
    count: int = 7,
    urls_or_asins: Optional[List[str]] = None,
    base_dir: Optional[Path] = None,
    query: str = "",
) -> List[Dict[str, Any]]:
    """Discovers or scrapes `count` (default 7) gadget deals for a 16:9 compilation video.

    Accepts either:
    - `urls_or_asins`: explicit list of Amazon URLs or 10-character ASINs
    - `theme` + `max_price` + `count`: automated discovery with fallback to curated verified gadgets
    """
    root_dir = base_dir or Path(__file__).resolve().parent.parent
    collected: List[Dict[str, Any]] = []
    seen_asins = get_recently_featured_longform_asins() if not urls_or_asins else set()

    print("=" * 70)
    print(f"🔍 LONG-FORM BUNDLE DISCOVERY: '{theme}' (Max Price: ₹{max_price}, Count: {count})")
    if seen_asins:
        print(f"   [30-Day Deduplication] Excluding {len(seen_asins)} recently featured long-form ASINs")
    print("=" * 70)

    # 1. If user supplied explicit URLs or ASINs, process those first
    if urls_or_asins:
        for raw in urls_or_asins:
            if len(collected) >= count:
                break
            raw_clean = raw.strip()
            if not raw_clean:
                continue
            try:
                asin = extract_asin(raw_clean)
            except Exception:
                continue
            if asin in seen_asins:
                continue
            try:
                scraped = fetch_amazon_deal(f"https://www.amazon.in/dp/{asin}")
                p_num = _parse_price_num(scraped.get("deal_price", ""))
                if p_num <= 0:
                    continue
                item_dict = {
                    "asin": asin,
                    "title": scraped.get("title", f"Gadget {asin}"),
                    "deal_price": scraped.get("deal_price", ""),
                    "deal_price_num": p_num,
                    "original_price": scraped.get("original_price", ""),
                    "discount": scraped.get("discount", ""),
                    "rating": scraped.get("rating", ""),
                    "features": _normalize_features_list(scraped.get("features", "")),
                    "affiliate_url": scraped.get("affiliate_url") or f"https://www.amazon.in/dp/{asin}?tag={ASSOCIATE_TAG}",
                    "images": scraped.get("images", []),
                }
                item_dict["local_images"] = _cache_item_gallery_images(item_dict, len(collected), root_dir)
                collected.append(item_dict)
                seen_asins.add(asin)
                print(f"  ✓ [{len(collected)}/{count}] Loaded explicit ASIN {asin}: {item_dict['title']} ({item_dict['deal_price']})")
            except Exception as e:
                # Saved catalog prices are stale, so an item whose live price can't be checked is skipped
                print(f"  ⚠️ Could not live-check explicit ASIN {asin} ({e}); skipping it.")

    # 2a. Amazon's official Creators API (when its keys are set): search the topic with live prices
    from pipeline import amazon_api
    if len(collected) < count and amazon_api.api_enabled():
        topic_q = query or theme
        try:
            for page in (1, 2, 3):
                if len(collected) >= count:
                    break
                results = amazon_api.search_items(topic_q, max_price_rupees=max_price or None, item_page=page)
                if not results:
                    break
                for deal in results:
                    if len(collected) >= count:
                        break
                    asin = deal.get("asin", "")
                    if not asin or asin in seen_asins:
                        continue
                    full_title = deal.get("full_title") or deal.get("title", "")
                    if _excluded_for_topic(full_title, topic_q) or not _matches_topic(full_title, topic_q):
                        continue
                    p_num = _parse_price_num(deal.get("deal_price", ""))
                    if p_num <= 0 or (max_price and p_num > max_price) or not deal.get("images"):
                        continue
                    item_dict = {
                        "asin": asin,
                        "title": deal.get("title", f"Gadget {asin}"),
                        "deal_price": deal.get("deal_price", ""),
                        "deal_price_num": p_num,
                        "original_price": deal.get("original_price", ""),
                        "discount": deal.get("discount", ""),
                        "rating": "",
                        "features": _normalize_features_list(deal.get("features", "")),
                        "affiliate_url": deal.get("affiliate_url") or f"https://www.amazon.in/dp/{asin}?tag={ASSOCIATE_TAG}",
                        "images": deal.get("images", []),
                    }
                    item_dict["local_images"] = _cache_item_gallery_images(item_dict, len(collected), root_dir)
                    collected.append(item_dict)
                    seen_asins.add(asin)
                    print(f"  ✓ [{len(collected)}/{count}] Creators API: {item_dict['title']} ({item_dict['deal_price']})")
        except amazon_api.CreatorsApiError as e:
            print(f"  ℹ️ {e}; falling back to Amazon search pages.")

    # 2b. Live topic discovery from Amazon pages if more items are needed.
    #    Curated catalog ASINs are added at the end as extra candidates, but go through the same live check.
    if len(collected) < count:
        candidate_asins = _search_amazon_theme_asins(theme=theme, max_price=max_price, limit=40, query=query)
        candidate_asins += [fb["asin"] for fb in CURATED_BUNDLE_GADGETS if fb["asin"] not in candidate_asins]
        topic_q = query or theme
        for asin in candidate_asins:
            if len(collected) >= count:
                break
            if asin in seen_asins:
                continue
            try:
                scraped = fetch_amazon_deal(f"https://www.amazon.in/dp/{asin}")
                full_title = scraped.get("full_title") or scraped.get("title", "")
                if _excluded_for_topic(full_title, topic_q):
                    continue
                if not _matches_topic(full_title, topic_q):
                    continue
                p_num = _parse_price_num(scraped.get("deal_price", ""))
                if p_num <= 0:
                    continue
                if max_price and p_num > max_price:
                    continue
                if not scraped.get("images"):
                    continue

                item_dict = {
                    "asin": asin,
                    "title": scraped.get("title", f"Gadget {asin}"),
                    "deal_price": scraped.get("deal_price", f"₹{p_num}"),
                    "deal_price_num": p_num,
                    "original_price": scraped.get("original_price", ""),
                    "discount": scraped.get("discount", ""),
                    "rating": scraped.get("rating", ""),
                    "features": _normalize_features_list(scraped.get("features", "")),
                    "affiliate_url": scraped.get("affiliate_url") or f"https://www.amazon.in/dp/{asin}?tag={ASSOCIATE_TAG}",
                    "images": scraped.get("images", []),
                }
                item_dict["local_images"] = _cache_item_gallery_images(item_dict, len(collected), root_dir)
                collected.append(item_dict)
                seen_asins.add(asin)
                print(f"  ✓ [{len(collected)}/{count}] Discovered Live: {item_dict['title']} ({item_dict['deal_price']})")
            except Exception:
                continue

    # 3. No more filling with saved catalog data: its prices, images and ratings are stale or reused.
    if len(collected) < count:
        print(f"  ℹ️ Found {len(collected)} of {count} on-topic items with live-checked prices.")

    return collected[:count]


if __name__ == "__main__":
    items = discover_bundle_deals(theme="Useful Amazon Gadgets", max_price=499, count=7)
    print(f"\nDiscovered {len(items)} bundle items:")
    for idx, it in enumerate(items, 1):
        print(f"  {idx}. [{it['asin']}] {it['title']} - {it['deal_price']} ({it['discount']}) | {len(it.get('local_images', []))} local imgs")
