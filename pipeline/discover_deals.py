from __future__ import annotations
"""Automated Amazon India Deal Discovery Engine.

Discovers trending, high-discount gadget deals from Amazon's Gold Box / Today's Deals hub,
filters for verified ratings and steep discounts (35%+ off), and maintains a persistent
history in data/history.json to ensure no product is ever featured twice.
"""

import os
import random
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

from pipeline.fetch_deal import fetch_amazon_deal, extract_asin, HEADERS, amazon_session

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

# Omni-Category Hubs for Telegram Channel (High-Discount Categories First: Electronics, Beauty, Kitchen, Home, Fashion, Grocery)
OMNI_DEAL_HUBS = [
    "https://www.amazon.in/gp/bestsellers/electronics/",    # Audio, Wearables, Gadgets
    "https://www.amazon.in/gp/bestsellers/beauty/",         # Skincare, Cosmetics, Grooming
    "https://www.amazon.in/gp/bestsellers/kitchen/",        # Kitchen Appliances, Cookware
    "https://www.amazon.in/gp/bestsellers/computers/",      # Tech Accessories, Storage
    "https://www.amazon.in/gp/bestsellers/home-garden/",    # Home Essentials, Decor
    "https://www.amazon.in/gp/bestsellers/apparel/",        # Fashion, Kurtas, Clothing
    "https://www.amazon.in/gp/bestsellers/shoes/",          # Footwear, Sneakers
    "https://www.amazon.in/gp/bestsellers/hpc/",            # Health, Personal Care, Household
    "https://www.amazon.in/gp/bestsellers/grocery/",        # Sweets, Snacks, Dry Fruits, Essentials
]

DEAL_HUBS = TECH_DEAL_HUBS

# Searches used with Amazon's Creators API (one is tried per request, 1 request a second)
API_SEARCH_TERMS = [
    "wireless earbuds", "bluetooth speaker", "smartwatch", "power bank", "fast charger",
    "type c cable", "wireless mouse", "keyboard", "neckband", "gaming headphones",
    "webcam", "ring light", "tripod", "smart plug", "usb hub", "pen drive", "trimmer",
]
# Closely related (non-electronics) searches. These run across all departments, and the title filter
# below still decides what gets in.
RELATED_API_SEARCH_TERMS = [
    "smart bulb", "rechargeable led torch", "portable mini fan", "car phone holder", "dash cam",
    "security camera", "laptop backpack", "tempered glass screen protector", "digital weighing scale",
    "air purifier", "electric lighter", "desk lamp",
]
API_MAX_SEARCHES = 6
API_MAX_RELATED_SEARCHES = 2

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
    "smartwatch", "fitness tracker", "smart watch", "gadget", "c-type", "type-c", "gan", "magsafe", "tws",
    "pendrive", "pen drive", "ssd", "sd card", "router", "extender", "hub", "dock",
    "cooling pad", "gaming", "microphone", "ring light", "tripod", "trimmer", "projector", "neckband", "soundbar"
]


# Closely related gadgets the channel also covers: home gadgets, smart home, phone and laptop
# accessories and car gadgets. Kitchen, personal care, fashion and decor stay out (EXCLUDED_KEYWORDS).
RELATED_KEYWORDS = [
    "led bulb", "smart bulb", "bulb", "desk lamp", "table lamp", "study lamp", "night lamp", "night light",
    "torch", "flashlight", "emergency light", "rechargeable", "portable fan", "mini fan", "table fan",
    "humidifier", "air purifier", "vacuum cleaner", "weighing scale", "digital scale", "thermometer",
    "electric lighter", "calculator", "extension board", "surge protector", "power strip",
    "security camera", "cctv", "wifi camera", "video doorbell", "smart lock", "motion sensor light",
    "car charger", "car mount", "car phone holder", "phone holder", "dash cam", "dashcam", "tyre inflator",
    "tire inflator", "phone case", "back cover", "screen protector", "screen guard", "tempered glass",
    "laptop bag", "laptop backpack", "laptop sleeve", "cable organizer", "selfie stick", "gimbal",
    "binocular", "walkie talkie", "remote control", "battery", "batteries", "battery charger",
]


def _keyword_hit(text: str, keywords: List[str]) -> bool:
    """Whole-word match, so "ring" no longer blocks "ring light" or "earring" blocks "hearing"."""
    low = (text or "").lower()
    for kw in keywords:
        if re.search(r"(?<![a-z0-9])" + re.escape(kw.lower()) + r"(?![a-z0-9])", low):
            return True
    return False


def is_tech_title(title: str) -> bool:
    """True when a product title fits the tech channel: a tech keyword and no excluded keyword.

    Tech keywords win over exclusions for multi-word gadget names (e.g. "ring light", "kitchen scale"
    is still excluded unless it also names a gadget keyword like "smart").
    """
    if not _keyword_hit(title, TECH_KEYWORDS):
        return False
    if _keyword_hit(title, ["ring light"]):
        return True
    return not _keyword_hit(title, EXCLUDED_KEYWORDS)


def niche_skip_reason(title: str) -> Optional[str]:
    """Why a title doesn't fit the channel (tech plus closely related gadgets), or None when it fits."""
    if not (title or "").strip():
        return "no product title on the page"
    if _keyword_hit(title, ["ring light"]):
        return None
    tech = _keyword_hit(title, TECH_KEYWORDS)
    related = _keyword_hit(title, RELATED_KEYWORDS)
    if not tech and not related:
        return "not tech or a related gadget"
    if _keyword_hit(title, EXCLUDED_KEYWORDS):
        return "title has an excluded word (fashion, kitchen, personal care or decor)"
    return None


def is_niche_title(title: str) -> bool:
    """True when a product title fits the channel: tech or a closely related gadget, and no excluded word."""
    return niche_skip_reason(title) is None


def allow_unverified_deals() -> bool:
    """Old behaviour: post backup deals with saved (possibly stale) prices when Amazon can't be reached.

    Off by default, because a stale price in a video is a false claim. Set ALLOW_UNVERIFIED_DEALS=1 to opt in;
    even then, saved MRP and discount figures are dropped and only the saved price is shown.
    """
    return os.getenv("ALLOW_UNVERIFIED_DEALS", "").strip().lower() in {"1", "true", "yes"}


# Curated High-Converting Tech Deals Fallback Pool (Used when GitHub Actions US Cloud IPs are rate-limited by Amazon.in)
FALLBACK_TECH_DEALS: List[Dict[str, Any]] = [
    {
        "asin": "B0D78XSMSM",
        "title": "pTron Bassbuds Astra in-Ear TWS Earbuds",
        "full_title": "pTron Bassbuds Astra in-Ear TWS Earbuds with 34Hrs Playtime, 45ms Low Latency Gaming Mode, Stereo Calls, Bluetooth 5.3, Type-C Fast Charging & IPX4 Water Resistant",
        "price": "₹699",
        "deal_price": "₹699",
        "original_price": "₹2,899",
        "discount": "76% OFF",
        "features": "34 Hours Total Playtime, 45ms Low Latency Gaming Mode, Bluetooth 5.3 Fast Pairing",
        "affiliate_url": "https://www.amazon.in/dp/B0D78XSMSM?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/51+e7yrgPpL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+Q6Rh3OQL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/71k3gOik46L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61m5Uu4OMJL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0DDHM6D3L",
        "title": "Portronics Conch Theta C Type-C Earphones",
        "full_title": "Portronics Conch Theta C in-Ear Type-C Wired Earphones with Built-in HD Mic, 14.2mm Dynamic Drivers, In-Line Controls, TPE Anti-Tangle Cord (White)",
        "price": "₹299",
        "deal_price": "₹299",
        "original_price": "₹799",
        "discount": "63% OFF",
        "features": "14.2mm Dynamic Bass Drivers, Built-In HD Microphone, Direct Type-C Digital Audio",
        "affiliate_url": "https://www.amazon.in/dp/B0DDHM6D3L?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/51+btxzpfDL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/31jwfIOURoL.jpg",
        ],
    },
    {
        "asin": "B0CQJZD55X",
        "title": "Noise Buds VS104 Max ANC Earbuds",
        "full_title": "Noise Buds VS104 Max Truly Wireless in-Ear Earbuds with ANC (Up to 25dB), 45H Playtime, Quad Mic with ENC, Instacharge, 13mm Driver (Silver Grey)",
        "price": "₹1,299",
        "deal_price": "₹1,299",
        "original_price": "₹4,999",
        "discount": "74% OFF",
        "features": "Active Noise Cancellation 25dB, 45 Hours Total Playtime, Quad Mic With ENC",
        "affiliate_url": "https://www.amazon.in/dp/B0CQJZD55X?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/51+e7yrgPpL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61y+P8cR8rL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61+e7yrgPpL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B09NVPSCQT",
        "title": "Noise ColorFit Icon Buzz Smartwatch",
        "full_title": "Noise ColorFit Icon Buzz 1.69\" Display with Bluetooth Calling, Built-In Games, Voice Assistant Smartwatch (Jet Black)",
        "price": "₹1,199",
        "deal_price": "₹1,199",
        "original_price": "₹4,999",
        "discount": "76% OFF",
        "features": "Bluetooth Calling On Wrist, 1.69 Inch TFT Display, 7 Days Battery Life",
        "affiliate_url": "https://www.amazon.in/dp/B09NVPSCQT?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/61epn29QG0L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61xK26k8bVL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/71c3O2W2vRL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0B7J7NF7Z",
        "title": "Ambrane Unbreakable 60W Fast Charging Cable",
        "full_title": "Ambrane Unbreakable 60W / 3A Fast Charging 1.5m Braided Type C to Type C Cable for Smartphones, Tablets, Laptops & other Type C devices",
        "price": "₹149",
        "deal_price": "₹149",
        "original_price": "₹399",
        "discount": "63% OFF",
        "features": "60W Power Delivery Fast Charge, Unbreakable Nylon Braided Cord, 480Mbps Data Sync Speed",
        "affiliate_url": "https://www.amazon.in/dp/B0B7J7NF7Z?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/61d+F8v-hBL._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/71a2H6b-P4L._SL1500_.jpg",
        ],
    },
    {
        "asin": "B09YDFK58H",
        "title": "Portronics Toad 23 Wireless Optical Mouse",
        "full_title": "Portronics Toad 23 Wireless Optical Mouse with 2.4GHz USB Nano Dongle, Adjustable DPI up to 1600, Ergonomic Design for Laptop & PC (Black)",
        "price": "₹279",
        "deal_price": "₹279",
        "original_price": "₹599",
        "discount": "53% OFF",
        "features": "2.4GHz Lag-Free Wireless, Adjustable 1600 DPI Sensor, 3 Million Click Durability",
        "affiliate_url": "https://www.amazon.in/dp/B09YDFK58H?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/51I3+C-G8YL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B08TV2P1N8",
        "title": "boAt Airdopes 141 Bluetooth TWS Earbuds",
        "full_title": "boAt Airdopes 141 Bluetooth Truly Wireless in Ear Earbuds with 42H Playtime,Low Latency Mode for Gaming, ENx Tech, IWP, IPX4 Water Resistance, Smooth Touch Controls(Bold Black)",
        "price": "₹999",
        "deal_price": "₹999",
        "original_price": "₹4,490",
        "discount": "78% OFF",
        "features": "42 Hours Total Playtime, ENx Environmental Noise Cancellation, ASAP Fast Charge",
        "affiliate_url": "https://www.amazon.in/dp/B08TV2P1N8?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/61KNJav3S9L._SL1500_.jpg",
            "https://m.media-amazon.com/images/I/61m5Uu4OMJL._SL1500_.jpg",
        ],
    },
    {
        "asin": "B0B5LW5DFQ",
        "title": "SanDisk Ultra 64GB USB 3.0 Pendrive",
        "full_title": "SanDisk Ultra Flair 64GB USB 3.0 Pen Drive, Durable Metal Casing, Up to 150MB/s High-Speed Transfer (SDCZ73-064G-I35)",
        "price": "₹469",
        "deal_price": "₹469",
        "original_price": "₹1,100",
        "discount": "57% OFF",
        "features": "150MB/s High-Speed USB 3.0, Durable Brushed Metal Casing, Password Protection Ready",
        "affiliate_url": "https://www.amazon.in/dp/B0B5LW5DFQ?tag=dealcircuit08-21",
        "images": [
            "https://m.media-amazon.com/images/I/61DjwgS4cbL._SL1500_.jpg",
        ],
    },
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


REPEAT_WINDOW_DAYS = 21


def posted_same_product_recently(title: str, history_path: Path = HISTORY_FILE, days: int = REPEAT_WINDOW_DAYS) -> bool:
    """True when the same product (by name, not ASIN) went out recently: listings and colour variants get new ASINs."""
    from datetime import timedelta
    from pipeline.deal_checks import same_product_key
    key = same_product_key(title)
    if len(key.split()) < 2:
        return False
    cutoff = datetime.now() - timedelta(days=days)
    for record in load_history(history_path):
        try:
            when = datetime.fromisoformat(str(record.get("posted_at", ""))[:26])
        except ValueError:
            continue
        if when >= cutoff and same_product_key(record.get("title", "")) == key:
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
    session = amazon_session()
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
    print(f"   Target: Tech plus related gadgets (Min Discount: {min_discount_pct}% OFF)")
    print(f"   History DB: {history_path.resolve()}")
    print("=" * 65)

    def _skip_reason(deal: Dict[str, Any]) -> Optional[str]:
        """Why a fetched deal can't be used, or None when it passes every check."""
        reason = niche_skip_reason(deal.get("full_title") or deal.get("title", ""))
        if reason:
            return reason
        if posted_same_product_recently(deal.get("title", ""), history_path=history_path):
            return f"same product posted in the last {REPEAT_WINDOW_DAYS} days"
        if not deal.get("images"):
            return "no product images"
        if not deal.get("deal_price") or deal.get("deal_price") == "Special Price":
            return "no live price on the page"
        if not deal.get("original_price"):
            return "no MRP shown, so the discount can't be checked"
        match = re.search(r"(\d+)\s*%", deal.get("discount", ""))
        disc_val = int(match.group(1)) if match else 0
        if disc_val < min_discount_pct:
            return f"discount {disc_val}% is below {min_discount_pct}%"
        return None

    def _passes(deal: Dict[str, Any]) -> bool:
        reason = _skip_reason(deal)
        if reason:
            title = (deal.get("title") or "").strip().replace("\n", " ")[:60]
            print(f"   ↳ skip {deal.get('asin') or '?'}: {reason}" + (f" | {title}" if title else ""))
            return False
        return True

    def _fetch_failed(asin: str, err: Exception) -> None:
        msg = str(err).strip().replace("\n", " ")[:120] or type(err).__name__
        print(f"   ↳ skip {asin}: page didn't load ({msg})")

    def _announce(deal: Dict[str, Any], source: str) -> None:
        print(f"\n🎉 WINNING DEAL FOUND ({source})!")
        print(f"   ASIN:     {deal.get('asin')}")
        print(f"   Product:  {deal['title']}")
        print(f"   Price:    {deal['deal_price']} (MRP: {deal.get('original_price') or 'N/A'})")
        print(f"   Discount: {deal.get('discount') or 'N/A'}")
        print(f"   Images:   {len(deal.get('images') or [])} gallery shots")

    # 0. Amazon's official Creators API (when its keys are set): live prices with no scraping
    from pipeline import amazon_api
    if amazon_api.api_enabled():
        terms = list(API_SEARCH_TERMS)
        random.shuffle(terms)
        related = list(RELATED_API_SEARCH_TERMS)
        random.shuffle(related)
        searches = [(t, None) for t in terms[:API_MAX_SEARCHES]]
        searches += [(t, "All") for t in related[:API_MAX_RELATED_SEARCHES]]
        try:
            for term, index in searches:
                for deal in amazon_api.search_items(term, min_saving_percent=min_discount_pct, search_index=index):
                    if is_already_posted(deal.get("asin", ""), history_path=history_path):
                        continue
                    if _passes(deal):
                        _announce(deal, f"Creators API search: {term}")
                        return deal
            print("ℹ️ Creators API found no new deal above the discount floor; trying the deal pages.")
        except amazon_api.CreatorsApiError as e:
            print(f"ℹ️ {e}; trying the deal pages.")

    candidates = scrape_candidate_asins(limit=max_candidates * 2, hubs=TECH_DEAL_HUBS)
    print(f"✓ Discovered {len(candidates)} candidate product ASINs.")

    # 1. Live Amazon deal hubs
    already_posted = 0
    for asin in candidates:
        if is_already_posted(asin, history_path=history_path):
            already_posted += 1
            continue
        try:
            deal = fetch_amazon_deal(f"https://www.amazon.in/dp/{asin}")
        except Exception as e:
            _fetch_failed(asin, e)  # invalid, region-blocked or bot-checked listing
            continue
        if _passes(deal):
            _announce(deal, "Live Amazon hub")
            return deal

    # 2. Backup candidates (curated pool + past Telegram tech deals), re-checked live on Amazon.
    #    Saved prices go stale within days, so a backup is only used once today's price is confirmed.
    if already_posted:
        print(f"   ({already_posted} hub candidates skipped because they were already posted)")
    print("⚠️ Live Amazon hub sweep returned 0 matches. Re-checking backup deals live...")
    backup_asins: List[str] = [d["asin"] for d in FALLBACK_TECH_DEALS]
    tg_items: Dict[str, Dict[str, Any]] = {}
    tg_hist_path = Path("data/telegram_history.json")
    if tg_hist_path.exists():
        try:
            tg_data = json.load(open(tg_hist_path, "r", encoding="utf-8"))
            for tg_asin, tg_item in reversed(list(tg_data.items())):
                if re.fullmatch(r"[A-Z0-9]{10}", str(tg_asin)) and is_niche_title(str(tg_item.get("title", ""))):
                    tg_items[tg_asin] = tg_item
                    backup_asins.append(tg_asin)
        except Exception as e:
            print(f"Telegram history note: {e}")

    tries = 0
    backup_posted = 0
    unique_backups = list(dict.fromkeys(backup_asins))
    for asin in unique_backups:
        if tries >= max_candidates:
            break
        if is_already_posted(asin, history_path=history_path):
            backup_posted += 1
            continue
        tries += 1
        try:
            deal = fetch_amazon_deal(f"https://www.amazon.in/dp/{asin}")
        except Exception as e:
            _fetch_failed(asin, e)
            continue
        if _passes(deal):
            _announce(deal, "Backup deal, price re-checked live")
            return deal
    print(f"   Backups: {len(unique_backups)} in the pool, {backup_posted} already posted, {tries} re-checked.")

    # 3. Optional old behaviour: saved backup data without a live check (off by default)
    if allow_unverified_deals():
        print("⚠️ ALLOW_UNVERIFIED_DEALS is on: using a saved backup deal without a live price check.")
        for fb_deal in FALLBACK_TECH_DEALS:
            if not is_already_posted(fb_deal["asin"], history_path=history_path):
                deal = dict(fb_deal)
                deal.update({"original_price": "", "discount": "", "price_verified": False})
                _announce(deal, "Saved backup, price NOT re-checked")
                return deal
        for tg_asin, tg_item in tg_items.items():
            if is_already_posted(tg_asin, history_path=history_path):
                continue
            img_u = tg_item.get("image") or tg_item.get("image_url") or ""
            price = tg_item.get("price") or tg_item.get("deal_price") or ""
            if not img_u or not price:
                continue
            deal = {
                "asin": tg_asin,
                "title": tg_item.get("title", ""),
                "full_title": tg_item.get("title", ""),
                "price": price,
                "deal_price": price,
                "original_price": "",
                "discount": "",
                "features": "",
                "price_verified": False,
                "affiliate_url": f"https://www.amazon.in/dp/{tg_asin}?tag=dealcircuit08-21",
                "images": [img_u],
            }
            _announce(deal, "Saved Telegram deal, price NOT re-checked")
            return deal

    print("❌ No deal with a live-verified price was found this run, so nothing will be posted.")
    print("   Amazon is probably blocking this runner. Add the Creators API secrets (CREATORS_CREDENTIAL_ID and")
    print("   CREATORS_CREDENTIAL_SECRET) for official live prices. The skip lines above say why each product failed.")
    return None


if __name__ == "__main__":
    top_deal = discover_top_deal(min_discount_pct=35)
    if top_deal:
        print("\nDeal discovery test passed successfully!")
    else:
        print("\nNo deal discovered.")
