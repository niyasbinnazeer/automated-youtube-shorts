from __future__ import annotations
"""High-Frequency Telegram & Omni-Channel Deals Broadcaster.

Autonomously discovers top-discount Amazon India deals and broadcasts them to:
1. Telegram Channel (via Telegram Bot API with high-res product photo & HTML card)
2. WhatsApp Channel (generates 1-click forwardable deal cards)

Features:
- Deduplication via data/telegram_history.json (never posts the same deal twice)
- Clean, official Amazon affiliate links (amazon.in/dp/{ASIN}?tag=dealcircuit08-21)
- Rich formatting: Bold discount badge, strike-through MRP, star rating, feature bullets
- Dry-run preview mode for local verification
"""

import os
import re
import json
import time
import random
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import requests
from dotenv import load_dotenv

from pipeline.url_cleaner import get_clean_affiliate_url, extract_asin
from pipeline.discover_deals import scrape_candidate_asins, OMNI_DEAL_HUBS, FALLBACK_TECH_DEALS
from pipeline.fetch_deal import fetch_amazon_deal

load_dotenv()

DATA_DIR = Path("data")
TELEGRAM_HISTORY_FILE = DATA_DIR / "telegram_history.json"

FALLBACK_OMNI_DEALS: List[Dict[str, Any]] = [
    *FALLBACK_TECH_DEALS,
    {
        "asin": "B0B8Y6R8QX",
        "title": "Milton Thermosteel Flip Lid Flask 1000ml",
        "deal_price": "₹699",
        "original_price": "₹1,235",
        "discount": "43% OFF",
        "features": ["24 Hours Hot & Cold Vacuum Insulation", "100% Rust-Free 304 Stainless Steel", "Leak-Proof Flip Lid For Travel"],
        "images": ["https://m.media-amazon.com/images/I/61kWB+uzR2L._SL1500_.jpg"],
    },
    {
        "asin": "B01M64AP2W",
        "title": "Pigeon Polypropylene Mini Handy and Compact Chopper",
        "deal_price": "₹169",
        "original_price": "₹545",
        "discount": "69% OFF",
        "features": ["3 Stainless Steel Finely Honed Blades", "Unbreakable Food-Grade Body", "Easy Pulley Mechanism"],
        "images": ["https://m.media-amazon.com/images/I/51RXzjrUmkL._SL1000_.jpg"],
    },
    {
        "asin": "B07S65MHTR",
        "title": "minimalist 10% Niacinamide Face Serum 30ml with Zinc",
        "deal_price": "₹474",
        "original_price": "₹599",
        "discount": "21% OFF",
        "features": ["Reduces Blemishes & Acne Marks", "Balances Oil & Tightens Pores", "Fragrance-Free & Non-Comedogenic"],
        "images": ["https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg"],
    },
    {
        "asin": "B089MT841W",
        "title": "Prestige Electric Kettle PKOSS 1.5 Litre 1500W",
        "deal_price": "₹599",
        "original_price": "₹1,445",
        "discount": "59% OFF",
        "features": ["Automatic Cutoff Protection", "360 Degree Swivel Power Base", "Single Touch Lid Locking"],
        "images": ["https://m.media-amazon.com/images/I/51DGcy8eBCL._SL1000_.jpg"],
    },
    {
        "asin": "B07WMS7TWB",
        "title": "Philips GC1905 1440-Watt Steam Iron with Spray",
        "deal_price": "₹1,299",
        "original_price": "₹2,295",
        "discount": "43% OFF",
        "features": ["Non-Stick Linished Soleplate", "13g/min Continuous Steam Output", "Fast Emptying Water Tank"],
        "images": ["https://m.media-amazon.com/images/I/61+Q6Rh3OQL._SL1500_.jpg"],
    },
]


def load_telegram_history() -> Dict[str, Any]:
    """Loads history of previously broadcasted ASINs."""
    if TELEGRAM_HISTORY_FILE.exists():
        try:
            with open(TELEGRAM_HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_telegram_history(history: Dict[str, Any]) -> None:
    """Saves updated broadcast history."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(TELEGRAM_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def format_telegram_caption(deal: Dict[str, Any], channel_username: str = "", style: str = "auto") -> str:
    """Formats deal post using dynamic template rotation (Punchy Loot, Featured Showcase, or Flash Alert)."""
    title = deal.get("title", "").strip()
    short_title = title.split("|")[0].split("(")[0].strip()
    if len(short_title) > 80:
        short_title = short_title[:77].rstrip() + "..."

    deal_price = deal.get("deal_price", "")
    original_price = deal.get("original_price", "")
    discount = deal.get("discount", "")
    rating = deal.get("rating", "")
    asin = deal.get("asin", "")
    clean_url = get_clean_affiliate_url(deal.get("url") or asin)
    channel_tag = channel_username if channel_username else os.getenv("TELEGRAM_CHAT_ID", "@DealCircuitDaily")

    # Features list
    features_list = deal.get("features", [])
    if isinstance(features_list, str):
        features_list = [f.strip() for f in features_list.split(";") if f.strip()]

    # Format discount badge
    disc_badge = discount
    if disc_badge and not disc_badge.upper().endswith("OFF"):
        disc_badge += " OFF"

    disc_num = 0
    try:
        disc_num = int("".join(filter(str.isdigit, discount)))
    except Exception:
        pass

    # Dynamic Style Selector
    chosen_style = style
    if chosen_style == "auto":
        # Dynamic weighted mix: 50% punchy loot drops, 35% featured emoji showcase, 15% flash alert
        chosen_style = random.choices(["punchy", "featured", "flash"], weights=[0.50, 0.35, 0.15], k=1)[0]

    # Detect store label for dynamic CTA button
    clean_lower = clean_url.lower()
    explicit_store = str(deal.get("store") or "").upper()
    if "FLIPKART" in explicit_store or "fktr.in" in clean_lower or "flipkart" in clean_lower:
        store_btn = "FLIPKART"
    elif "MYNTRA" in explicit_store or "myntr.it" in clean_lower or "myntra" in clean_lower:
        store_btn = "MYNTRA"
    elif "AJIO" in explicit_store or "ajiio.in" in clean_lower or "ajio" in clean_lower:
        store_btn = "AJIO"
    else:
        store_btn = "AMAZON"

    # --- TEMPLATE 1: FEATURED EMOJI SHOWCASE (Rich Card) ---
    if chosen_style == "featured":
        header_text = f"🚨 <b>MEGA PRICE DROP — {disc_badge}!</b> 🚨" if disc_badge else "🔥 <b>HOT DEAL ALERT!</b> 🔥"
        price_str = f"💰 <b>Deal Price:</b> {deal_price}"
        if original_price and original_price != deal_price:
            price_str += f" <s>{original_price}</s>"
        if disc_badge:
            price_str += f" (<b>{disc_badge} SAVINGS</b>)"

        lines = [
            header_text,
            "",
            f"📦 <b>{short_title}</b>",
            "",
            price_str,
        ]
        if rating:
            lines.append(f"⭐ <b>Rating:</b> {rating}")
        if features_list:
            lines.append("")
            lines.append("⚡ <b>Highlights:</b>")
            for feat in features_list[:3]:
                lines.append(f"  • {feat[:70].rstrip()}")

        lines.extend([
            "",
            f'🛒 <a href="{clean_url}"><b>👉 TAP HERE TO BUY ON {store_btn} 👈</b></a>',
            "",
            "⚠️ <i>Price & stock may change at any moment. Grab fast!</i>",
            f"📢 <i>Share & Join: {channel_tag} | 🌐 <a href=\"https://dealcircuit.in\">dealcircuit.in</a></i>",
        ])
        return "\n".join(lines)

    # --- TEMPLATE 2: FLASH ALERT DROP ---
    elif chosen_style == "flash":
        price_str = f"<b>{deal_price}</b>"
        if original_price and original_price != deal_price:
            price_str += f" (MRP: <s>{original_price}</s>)"
        if disc_badge:
            price_str += f" — <b>{disc_badge}</b>"

        lines = [
            f"⚡ <b>FLASH SALE ALERT</b> : <b>{short_title}</b>",
            "",
            f"💰 Offer Price: {price_str}",
            "",
            f"🛒 Link: {clean_url}",
        ]
        if features_list:
            lines.append(f"\n({features_list[0][:75]})")
        lines.append("\n⚠️ <i>Limited-time deal! Grab before it sells out.</i>")
        return "\n".join(lines)

    # --- TEMPLATE 3: PUNCHY MINIMALIST LOOT (icoolzTricks style) ---
    else:
        badge = "<b>Loot Deal</b>"
        if disc_num >= 60:
            badge = f"<b>LOOT ({disc_num}% OFF)</b>"
        elif disc_num >= 45:
            badge = f"<b>GRAB FAST ({disc_num}% OFF)</b>"
        elif disc_badge:
            badge = f"<b>Flat {disc_badge}</b>"

        price_tag = f"@{deal_price}"
        if original_price and original_price != deal_price:
            price_tag += f" <s>{original_price}</s>"

        lines = [
            f"{badge} : <b>{short_title}</b> {price_tag}",
            "",
            f"👉 {clean_url}",
        ]
        if features_list:
            compact_feat = " • ".join(features_list[:2])
            if len(compact_feat) > 80:
                compact_feat = compact_feat[:77] + "..."
            lines.extend([
                "",
                f"({compact_feat})",
            ])
        return "\n".join(lines)


def format_whatsapp_share_text(deal: Dict[str, Any]) -> str:
    """Formats clean WhatsApp plain text with WhatsApp markdown bolding (*text*)."""
    title = deal.get("title", "").strip().split("|")[0].split("(")[0].strip()
    if len(title) > 80:
        title = title[:77].rstrip() + "..."
    deal_price = deal.get("deal_price", "")
    original_price = deal.get("original_price", "")
    discount = deal.get("discount", "")
    asin = deal.get("asin", "")
    clean_url = get_clean_affiliate_url(deal.get("url") or asin)

    disc_badge = discount
    if disc_badge and not disc_badge.upper().endswith("OFF"):
        disc_badge += " OFF"

    clean_lower = clean_url.lower()
    if "fktr.in" in clean_lower or "flipkart" in clean_lower:
        store_name = "Flipkart"
    elif "myntr.it" in clean_lower or "myntra" in clean_lower:
        store_name = "Myntra"
    elif "ajiio.in" in clean_lower or "ajio" in clean_lower:
        store_name = "Ajio"
    else:
        store_name = "Amazon"

    text = (
        f"🔥 *DEAL ALERT: {disc_badge}!* 🔥\n\n"
        f"📦 *{title}*\n"
        f"💰 *Deal Price:* {deal_price}" + (f" ~{original_price}~" if original_price else "") + "\n\n"
        f"🛒 *Buy on {store_name}:* {clean_url}\n\n"
        f"🌐 *Browse 25+ more live loot drops:* https://dealcircuit.in"
    )
    return text


def get_whatsapp_1click_url(deal: Dict[str, Any]) -> str:
    """Returns a 1-click shareable WhatsApp API URL."""
    text = format_whatsapp_share_text(deal)
    encoded = urllib.parse.quote(text)
    return f"https://api.whatsapp.com/send?text={encoded}"


DEFAULT_BOT_TOKEN = ""  # Never hard-code the bot token; set TELEGRAM_BOT_TOKEN (GitHub secret or .env)
DEFAULT_CHAT_ID = "@DealCircuitDaily"


def send_telegram_deal(
    deal: Dict[str, Any],
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
    style: str = "auto",
    dry_run: bool = False,
) -> bool:
    """Sends deal photo + caption to Telegram Channel via official Bot API."""
    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN") or DEFAULT_BOT_TOKEN
    target_chat = chat_id or os.getenv("TELEGRAM_CHAT_ID") or DEFAULT_CHAT_ID
    caption = format_telegram_caption(deal, target_chat, style=style)
    image_url = deal.get("image_url") or (deal.get("images", [])[0] if deal.get("images") else None)

    if dry_run:
        print("\n" + "=" * 60)
        print("📱 [TELEGRAM BROADCAST PREVIEW (Dry-Run)]")
        print("=" * 60)
        print(f"Target Channel: {target_chat}")
        print(f"Image URL:      {image_url or 'None'}")
        print("Caption:")
        print(caption)
        print("=" * 60)
        print(f"📲 WhatsApp 1-Click Link:\n{get_whatsapp_1click_url(deal)}")
        print("=" * 60)
        return True
        print(caption)
        print("=" * 60)
        print(f"📲 WhatsApp 1-Click Link:\n{get_whatsapp_1click_url(deal)}")
        print("=" * 60)
        return True

    if not token:
        print("⚠️ TELEGRAM_BOT_TOKEN is not set, so this deal was not posted to Telegram.")
        return False

    # 1. Try sending Photo with Caption
    if image_url:
        url = f"https://api.telegram.org/bot{token}/sendPhoto"
        payload = {
            "chat_id": target_chat,
            "photo": image_url,
            "caption": caption,
            "parse_mode": "HTML",
        }
        try:
            res = requests.post(url, json=payload, timeout=25)
            if res.status_code == 200:
                print(f"✓ Broadcasted to Telegram: {deal.get('title', '')[:40]}...")
                return True
            else:
                print(f"sendPhoto error ({res.status_code}): {res.text}. Falling back to sendMessage...")
        except Exception as e:
            print(f"Telegram sendPhoto request error: {e}. Falling back...")

    # 2. Fallback to sendMessage
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": target_chat,
        "text": caption,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    try:
        res = requests.post(url, json=payload, timeout=25)
        if res.status_code == 200:
            print(f"✓ Broadcasted text to Telegram: {deal.get('title', '')[:40]}...")
            return True
        else:
            print(f"Telegram sendMessage error: {res.status_code} - {res.text}")
            return False
    except Exception as e:
        print(f"Telegram request failed: {e}")
        return False


def is_duplicate_deal(details: Dict[str, Any], history: Dict[str, Any]) -> bool:
    """Checks if a deal is an ASIN repeat or a product/title variant duplicate within history."""
    asin = details.get("asin", "")
    if asin in history:
        return True

    new_title = details.get("title", "").lower()
    new_clean = re.sub(r"[^a-z0-9 ]", " ", new_title)
    new_words = [w for w in new_clean.split() if len(w) > 2][:6]

    for prev_asin, item in history.items():
        prev_title = item.get("title", "").lower()
        prev_clean = re.sub(r"[^a-z0-9 ]", " ", prev_title)
        prev_words = [w for w in prev_clean.split() if len(w) > 2][:6]

        # Exact normalized prefix match (e.g. 200ml vs 400ml packs)
        if len(new_clean[:35].strip()) > 15 and new_clean[:35].strip() == prev_clean[:35].strip():
            print(f"Skipping variant duplicate: '{new_title[:35]}' matches previously posted '{prev_title[:35]}'")
            return True

        # Word overlap check (e.g., Vaseline Deep Moisture Body Lotion with different ASINs)
        if len(new_words) >= 4 and len(prev_words) >= 4:
            overlap = set(new_words).intersection(set(prev_words))
            if len(overlap) / max(len(new_words), len(prev_words)) >= 0.75:
                print(f"Skipping product duplicate ({len(overlap)} matching words): '{new_title[:40]}'")
                return True

    return False


def broadcast_deals_batch(
    limit: int = 5,
    min_discount: int = 35,
    dry_run: bool = False,
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
) -> int:
    """Finds fresh tech/gadget deals, filters history, and broadcasts to Telegram.
    
    Returns count of deals broadcasted.
    """
    history = load_telegram_history()
    print(f"\n📡 Initiating Telegram Deals Sweep (Limit: {limit}, Min Discount: {min_discount}%)...")
    print(f"Previously broadcasted ASINs in history: {len(history)}")

    broadcasted_count = 0

    # Automatic Omni-Store Rotation: If the last 2 posted deals were Amazon (or limit >= 2),
    # broadcast 1 EarnKaro partner deal (Myntra / Flipkart / Ajio) first so Telegram has a real multi-store mix!
    recent_stores = [str(v.get("store", "Amazon")).lower() for v in list(history.values())[-2:]]
    should_post_multistore = (limit >= 2) or (len(recent_stores) == 2 and all("amazon" in s for s in recent_stores))
    if should_post_multistore:
        try:
            from pipeline.multistore_deals import broadcast_fresh_multistore_deals
            ms_posted = broadcast_fresh_multistore_deals(
                limit=1,
                min_discount=max(35, min_discount),
                dry_run=dry_run,
            )
            if ms_posted > 0:
                broadcasted_count += ms_posted
                history = load_telegram_history()
        except Exception as e:
            print(f"   [Multi-Store Rotation Note] {e}")

    if broadcasted_count >= limit:
        print(f"\n✓ Telegram Sweep Completed: {broadcasted_count} deal(s) broadcasted (EarnKaro Multi-Store).")
        return broadcasted_count

    raw_candidates = scrape_candidate_asins(limit=120, hubs=OMNI_DEAL_HUBS)
    candidates = [a for a in raw_candidates if a not in history]
    for asin in candidates:
        if broadcasted_count >= limit:
            break

        product_url = f"https://www.amazon.in/dp/{asin}"
        try:
            details = fetch_amazon_deal(product_url)
        except Exception as e:
            print(f"Skipping {asin}: fetch error ({e})")
            continue

        if not details or not details.get("deal_price"):
            continue

        if is_duplicate_deal(details, history):
            continue

        disc_str = details.get("discount", "0%")
        disc_num = 0
        try:
            disc_num = int("".join(filter(str.isdigit, disc_str)))
        except ValueError:
            pass

        # Calculate discount from MRP & Deal Price if not explicitly shown on page
        orig_price = details.get("original_price", "")
        deal_price = details.get("deal_price", "")
        if disc_num == 0 and orig_price and deal_price:
            import re
            orig_val = float(re.sub(r"[^\d.]", "", orig_price) or 0)
            deal_val = float(re.sub(r"[^\d.]", "", deal_price) or 0)
            if orig_val > deal_val and orig_val > 0:
                disc_num = int(round((1.0 - (deal_val / orig_val)) * 100))
                disc_str = f"{disc_num}% OFF"
                details["discount"] = disc_str

        if disc_num < min_discount:
            print(f"Skipping {asin}: Discount {disc_str} < {min_discount}% threshold")
            continue

        # Valid candidate!
        success = send_telegram_deal(
            details,
            bot_token=bot_token,
            chat_id=chat_id,
            dry_run=dry_run,
        )

        if success:
            broadcasted_count += 1
            if not dry_run:
                history[asin] = {
                    "timestamp": datetime.now().isoformat(),
                    "title": details.get("title", ""),
                    "price": details.get("deal_price", ""),
                    "discount": disc_str,
                    "image": details.get("images", [])[0] if details.get("images") else "",
                }
                save_telegram_history(history)
            time.sleep(2)  # Polite pacing between posts

    # Fallback: If live scraping from GitHub Actions cloud IP is rate-limited by Amazon,
    # broadcast from FALLBACK_OMNI_DEALS so the channel never goes silent
    if broadcasted_count < limit:
        for fb in FALLBACK_OMNI_DEALS:
            if broadcasted_count >= limit:
                break
            fb_asin = fb.get("asin", "")
            if not fb_asin or is_duplicate_deal(fb, history):
                continue
            success = send_telegram_deal(
                fb,
                bot_token=bot_token,
                chat_id=chat_id,
                dry_run=dry_run,
            )
            if success:
                broadcasted_count += 1
                if not dry_run:
                    history[fb_asin] = {
                        "timestamp": datetime.now().isoformat(),
                        "title": fb.get("title", ""),
                        "price": fb.get("deal_price", ""),
                        "discount": fb.get("discount", "50% OFF"),
                        "image": fb.get("images", [""])[0] if fb.get("images") else "",
                    }
                    save_telegram_history(history)
                time.sleep(2)

    print(f"\n✓ Telegram Sweep Completed: {broadcasted_count} deal(s) broadcasted.")
    return broadcasted_count


def stream_continuous_deals(
    min_interval_seconds: int = 600,  # 10 minutes
    max_interval_seconds: int = 1200, # 20 minutes
    min_discount: int = 30,
    dry_run: bool = False,
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
) -> None:
    """Continuously monitors and streams deals to Telegram with mixed 10-20 minute intervals."""
    min_m = min_interval_seconds // 60
    max_m = max_interval_seconds // 60
    print(f"\n⚡ Starting Continuous Deals Stream (Dynamic Mix: {min_m}–{max_m} mins, Min Discount: {min_discount}%)...")
    print("Press Ctrl+C to stop.")
    while True:
        try:
            posted = broadcast_deals_batch(
                limit=1,
                min_discount=min_discount,
                dry_run=dry_run,
                bot_token=bot_token,
                chat_id=chat_id,
            )
            # Randomized dynamic interval between 10 and 20 minutes (or custom bounds)
            wait_sec = random.randint(min_interval_seconds, max_interval_seconds)
            wait_min = round(wait_sec / 60, 1)
            print(f"⏳ Dynamic Interval: Next deal scheduled in {wait_min} minutes ({wait_sec}s)...")
            time.sleep(wait_sec)
        except KeyboardInterrupt:
            print("\n🛑 Deals stream stopped by user.")
            break
        except Exception as e:
            print(f"Stream note: {e}. Retrying in 60s...")
            time.sleep(60)


def broadcast_daily_roundup(top_n: int = 5, bot_token: Optional[str] = None, chat_id: Optional[str] = None) -> bool:
    """Publishes a high-engagement curated roundup of the top verified price crashes."""
    history = load_telegram_history()
    if not history:
        print("No deals in history for roundup.")
        return False

    # Pick top active deals with steepest discount
    active_deals = [d for d in history.values() if not d.get("expired")]
    sorted_deals = sorted(active_deals, key=lambda x: x.get("discount_num", 0), reverse=True)[:top_n]

    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    chat = chat_id or os.getenv("TELEGRAM_CHAT_ID", "@DealCircuitDaily")
    if not token or not chat:
        print("Telegram credentials not configured.")
        return False

    date_str = datetime.now().strftime("%d %B %Y")
    lines = [
        f"🔥 <b>TOP {len(sorted_deals)} FLASH LOOT DROPS ({date_str})</b>",
        "<i>Handpicked verified price crashes up to 90% OFF across Amazon & Flipkart!</i>\n"
    ]

    for i, d in enumerate(sorted_deals, 1):
        store_name = d.get("store", "Amazon")
        price = d.get("deal_price") or d.get("price") or ""
        disc = d.get("discount") or ""
        orig = d.get("original_price") or ""
        deal_url = d.get("url") or f"https://dealcircuit.in"
        lines.append(
            f"{i}️⃣ <b>{d.get('title', '')[:45]}...</b>\n"
            f"   💰 <b>{price}</b> <s>{orig}</s> (<b>{disc}</b>)\n"
            f"   🔗 <a href='{deal_url}'>Grab Deal on {store_name} ➔</a>\n"
        )

    lines.extend([
        "⚡ <b>Explore All 30+ Live Verified Deals & Coupons:</b>",
        "🌐 <a href='https://dealcircuit.in'>https://dealcircuit.in</a>\n",
        "🔔 <i>Turn on post notifications so you never miss a flash deal before stock runs out!</i>"
    ])

    text = "\n".join(lines)
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }

    try:
        r = requests.post(url, json=payload, timeout=12)
        if r.status_code == 200:
            print("✓ Successfully broadcasted Daily Roundup to Telegram!")
            return True
        else:
            print(f"Roundup broadcast failed: {r.status_code} {r.text}")
    except Exception as e:
        print(f"Roundup exception: {e}")
    return False


if __name__ == "__main__":
    import argparse

    def parse_int_safe(val: Any, default: int = 1) -> int:
        try:
            if not val or str(val).strip() == "":
                return default
            return int(val)
        except Exception:
            return default

    parser = argparse.ArgumentParser(description="Broadcast Amazon Deals to Telegram & WhatsApp")
    parser.add_argument("--limit", type=lambda v: parse_int_safe(v, default=1), default=1, help="Max number of deals to broadcast in batch mode")
    parser.add_argument("--min-discount", type=lambda v: parse_int_safe(v, default=30), default=30, help="Minimum discount percentage")
    parser.add_argument("--dry-run", action="store_true", help="Print preview without sending")
    parser.add_argument("--stream", action="store_true", help="Continuously stream deals non-stop with mixed 10-20 min intervals")
    parser.add_argument("--roundup", action="store_true", help="Broadcast Top 5 Flash Loot Roundup to Telegram")
    parser.add_argument("--min-interval", type=int, default=600, help="Min seconds between posts in stream mode (default: 600 = 10m)")
    parser.add_argument("--max-interval", type=int, default=1200, help="Max seconds between posts in stream mode (default: 1200 = 20m)")
    args = parser.parse_args()

    if args.roundup:
        broadcast_daily_roundup(top_n=5)
    elif args.stream:
        stream_continuous_deals(
            min_interval_seconds=args.min_interval,
            max_interval_seconds=args.max_interval,
            min_discount=args.min_discount,
            dry_run=args.dry_run,
        )
    else:
        broadcast_deals_batch(
            limit=args.limit,
            min_discount=args.min_discount,
            dry_run=args.dry_run,
        )
