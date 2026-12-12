from __future__ import annotations
"""Auto-Chapters, Multi-Link Description & 1280x720 Thumbnail Uploader (`upload_youtube.py`).

1. Calculates exact start timestamps from each segment's audio duration (accounting for the 0.4s crossfade)
   and injects YouTube Chapters into the description:
   - `00:00 Intro`
   - `00:18 1. {Product 1 Name} - https://www.amazon.in/dp/{ASIN1}?tag=dealcircuit08-21`
   - ... (for all 7 items) + Outro.
2. Generates a high-contrast 1280x720 thumbnail (`output/thumbnail.jpg`) showing a 3-product collage +
   bold `"7 GADGETS UNDER ₹499"` text.
3. Uploads the 16:9 compilation video to YouTube and sets the custom thumbnail via `youtube.thumbnails().set()`.
"""

import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from pipeline.asset_prep import get_montserrat_font, clean_currency
from pipeline.fetch_deal import ASSOCIATE_TAG
from pipeline.yt_uploader import get_authenticated_service, post_video_comment, send_telegram_alert


def format_mm_ss(seconds: float) -> str:
    """Formats seconds into YouTube Chapter timestamp `MM:SS`."""
    total_sec = max(0, int(round(seconds)))
    mm = total_sec // 60
    ss = total_sec % 60
    return f"{mm:02d}:{ss:02d}"


def build_longform_youtube_metadata(
    items: List[Dict[str, Any]],
    chapter_starts: List[float],
    theme: str = "Useful Amazon Gadgets",
    max_price: int = 499,
    associate_tag: str = ASSOCIATE_TAG,
) -> Dict[str, Any]:
    """Builds the YouTube title, Auto-Chapters description with direct affiliate links, pinned comment, and SEO tags."""
    count = len(items)
    theme = " ".join(str(theme).split())
    # Topics like "Pocket Tech Gadgets Under Rs. 299" already name a price; don't add a second one
    price_part = "" if "under" in theme.lower() else f" Under Rs. {max_price}"
    yt_title = f"Top {count} {theme}{price_part} You Must Have in 2026! (Amazon Deals)"
    if len(yt_title) > 98:
        yt_title = f"Top {count} {theme}{price_part} on Amazon! (2026)"

    chapter_lines = ["00:00 Intro"]
    pinned_lines = [f"🔥 ALL {count} AMAZON GADGET LINKS (UNDER Rs. {max_price}):"]

    for idx, item in enumerate(items, 1):
        start_sec = chapter_starts[idx] if idx < len(chapter_starts) else idx * 32.0
        ts = format_mm_ss(start_sec)
        asin = item.get("asin", "")
        aff_url = item.get("affiliate_url") or f"https://www.amazon.in/dp/{asin}?tag={associate_tag}"
        short_name = str(item.get("title", f"Gadget {idx}")).split("|")[0].split("(")[0].strip()
        deal_p = item.get("deal_price", "")
        chapter_lines.append(f"{ts} {idx}. {short_name} - {aff_url}")
        pinned_lines.append(f"{idx}. {short_name} ({deal_p}): {aff_url}")

    if len(chapter_starts) > count + 1:
        outro_ts = format_mm_ss(chapter_starts[count + 1])
        chapter_lines.append(f"{outro_ts} Outro & Favorite Pick")

    web_link = os.getenv("DEALS_WEBSITE_LINK", "https://dealcircuit.in")
    tg_link = os.getenv("TELEGRAM_CHANNEL_LINK", "https://t.me/DealCircuitDaily")

    desc_lines = [
        f"Top {count} {theme}{price_part} on Amazon India! Prices below were checked on Amazon when this video was made and can change at any time.",
        "",
        "⏱️ CHAPTERS & DIRECT AMAZON DEAL LINKS:",
        *chapter_lines,
        "",
        "🚀 JOIN OUR VIP DEALS COMMUNITY (24/7 Price Drops & Loot Alerts):",
        f"🌐 Live Deals Website: {web_link}",
        f"📱 Telegram VIP Channel: {tg_link}",
        "",
        f"💬 Which gadget number (#1 to #{count}) was your favorite? Drop a comment below!",
        "",
        "⚖️ AFFILIATE DISCLOSURE:",
        "This video description contains Amazon Associate affiliate links (tag: dealcircuit08-21). Purchasing through these links earns a small commission at zero extra cost to you.",
        "",
        "🎵 Music: 'Cipher' by Kevin MacLeod (incompetech.com) Licensed under Creative Commons: By Attribution 4.0",
        "",
        "#AmazonGadgets #CoolGadgets #TechUnder500 #AmazonFinds #Gadgets2026 #DealCircuit",
    ]

    pinned_lines.extend([
        "",
        f"🌐 Explore 30+ Live Price Drops: {web_link}",
        f"📱 Join Telegram Loot Alerts: {tg_link}",
    ])

    clean_desc = re.sub(r"[<>]", "", "\n".join(desc_lines))
    clean_title = re.sub(r"[<>]", "", yt_title)

    tags = [
        "top 7 gadgets under 500",
        "cool gadgets on amazon india",
        "useful amazon gadgets",
        "gadgets under 499",
        "best tech deals india",
        "amazon must haves 2026",
        "budget tech gadgets",
        "dealcircuit",
    ]

    return {
        "title": clean_title[:100],
        "description": clean_desc,
        "pinned_comment": "\n".join(pinned_lines),
        "tags": tags,
        "chapters": chapter_lines,
    }


def generate_compilation_thumbnail(
    items: List[Dict[str, Any]],
    output_path: Union[str, Path] = "output/thumbnail.jpg",
    headline_top: str = "7 GADGETS",
    headline_bottom: str = "UNDER ₹499",
) -> Path:
    """Generates a high-contrast 1280x720 thumbnail showing a 3-product collage + bold '7 GADGETS UNDER ₹499' text."""
    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    tw, th = 1280, 720
    yy, xx = np.mgrid[0:th, 0:tw].astype(np.float32)

    # High-contrast radial dark-indigo to electric-crimson background
    c1 = np.array([10.0, 15.0, 34.0], dtype=np.float32)
    c2 = np.array([30.0, 27.0, 75.0], dtype=np.float32)
    t_grad = (xx / float(tw))[:, :, None] * 0.65 + (yy / float(th))[:, :, None] * 0.35
    bg_arr = (c1 * (1.0 - t_grad) + c2 * t_grad)

    # Radial neon glow behind the 3-product collage
    dist = ((xx - 390.0) / 360.0) ** 2 + ((yy - 360.0) / 310.0) ** 2
    glow = np.exp(-dist * 1.3)[:, :, None] * np.array([16.0, 185.0, 129.0], dtype=np.float32)[None, None, :] * 0.55
    canvas = Image.fromarray(np.clip(bg_arr + glow, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(canvas)

    # 1. Left Side: 3-Product Collage Cards (3 elevated studio cards with price tags)
    card_specs = [
        (36, 48, 330, 295, 0),
        (386, 48, 330, 295, 1),
        (195, 368, 360, 305, 6 if len(items) >= 7 else 2),
    ]
    font_price_tag = get_montserrat_font(26, black=True)

    for cx, cy, cw, ch, item_idx in card_specs:
        item = items[item_idx % len(items)]
        # Drop shadow
        shadow = Image.new("RGBA", (cw + 24, ch + 24), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle([(12, 12), (cw + 12, ch + 12)], radius=28, fill=(0, 0, 0, 185))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=10))
        canvas.paste(shadow, (cx - 6, cy - 2), shadow)

        card = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
        locs = item.get("local_images") or []
        if locs and Path(locs[0]).exists():
            try:
                with Image.open(locs[0]).convert("RGBA") as pim:
                    pim.thumbnail((int(cw * 0.82), int(ch * 0.80)), Image.Resampling.LANCZOS)
                    card.paste(pim, ((cw - pim.width) // 2, (ch - pim.height) // 2 - 8), pim)
            except Exception:
                pass

        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (cw - 1, ch - 1)], radius=26, fill=255)
        card.putalpha(mask)
        cdraw = ImageDraw.Draw(card)
        cdraw.rounded_rectangle([(1, 1), (cw - 2, ch - 2)], radius=26, outline=(56, 189, 248, 255), width=5)

        # Price pill in top-left of each collage card
        p_txt = clean_currency(item.get("deal_price", "Rs. 299"))
        pb = cdraw.textbbox((0, 0), p_txt, font=font_price_tag)
        pw = (pb[2] - pb[0]) + 28
        cdraw.rounded_rectangle([(14, 14), (14 + pw, 58)], radius=12, fill=(244, 63, 94, 255))
        cdraw.text((28, 19), p_txt, font=font_price_tag, fill=(255, 255, 255, 255))

        canvas.paste(card, (cx, cy), card)

    # 2. Right Side: High-Contrast Bold Typography ("7 GADGETS" / "UNDER Rs. 499")
    rx = 745
    font_top_pill = get_montserrat_font(28, black=True)
    font_h1 = get_montserrat_font(68, black=True)
    font_h2 = get_montserrat_font(52, black=True)
    font_sub = get_montserrat_font(30, black=True)

    # Clean currency / non-ASCII glyphs so Montserrat-Black renders 100% box-free
    clean_bottom = clean_currency(headline_bottom)

    # Top "AMAZON MUST HAVES" badge
    draw.rounded_rectangle([(rx, 95), (rx + 465, 158)], radius=16, fill=(244, 63, 94), outline=(255, 255, 255), width=3)
    draw.text((rx + 32, 110), "AMAZON MUST HAVES", font=font_top_pill, fill=(255, 255, 255))

    # Main Line 1: "7 GADGETS" in crisp white with deep black stroke
    draw.text((rx + 5, 195 + 5), headline_top, font=font_h1, fill=(0, 0, 0))
    draw.text((rx, 195), headline_top, font=font_h1, fill=(255, 255, 255))

    # Main Line 2: Yellow-Gold Highlighter Banner with centered "UNDER Rs. 499"
    box_x1, box_y1, box_x2, box_y2 = rx - 8, 290, 1248, 396
    draw.rounded_rectangle([(box_x1, box_y1), (box_x2, box_y2)], radius=20, fill=(250, 204, 21), outline=(255, 255, 255), width=4)
    hb = draw.textbbox((0, 0), clean_bottom, font=font_h2)
    tw_h2 = hb[2] - hb[0]
    th_h2 = hb[3] - hb[1]
    tx_h2 = box_x1 + ((box_x2 - box_x1) - tw_h2) // 2
    ty_h2 = box_y1 + ((box_y2 - box_y1) - th_h2) // 2 - hb[1]
    draw.text((tx_h2, ty_h2), clean_bottom, font=font_h2, fill=(10, 15, 28))

    # Feature Callout Badges below
    draw.rounded_rectangle([(rx, 435), (1240, 515)], radius=16, fill=(16, 185, 129))
    draw.text((rx + 28, 456), "UP TO 83% OFF DEALS!", font=font_sub, fill=(6, 24, 18))

    draw.rounded_rectangle([(rx, 540), (1240, 620)], radius=16, fill=(30, 41, 59), outline=(56, 189, 248), width=3)
    draw.text((rx + 28, 561), "TESTED & VERIFIED", font=font_sub, fill=(56, 189, 248))

    canvas.save(out_file, "JPEG", quality=95)
    print(f"✓ Generated 1280x720 high-contrast thumbnail: {out_file}")
    return out_file


def upload_longform_to_youtube(
    video_path: Union[str, Path],
    thumbnail_path: Union[str, Path],
    metadata: Dict[str, Any],
    privacy_status: str = "public",
    client_secrets_file: str = "client_secrets.json",
    token_pickle_file: str = "token.pickle",
    dry_run: bool = False,
) -> Optional[str]:
    """Uploads the 16:9 compilation video to YouTube and sets its 1280x720 custom thumbnail via `youtube.thumbnails().set()`."""
    vpath = Path(video_path).resolve()
    tpath = Path(thumbnail_path).resolve()

    if not vpath.exists():
        raise FileNotFoundError(f"Compilation video not found: {vpath}")

    if dry_run:
        print("\n" + "=" * 70)
        print("🔍 [DRY-RUN] 16:9 LONG-FORM YOUTUBE UPLOAD PREVIEW")
        print("=" * 70)
        print(f"📁 Video:      {vpath} ({vpath.stat().st_size / (1024 * 1024):.2f} MB)")
        print(f"🖼️ Thumbnail:  {tpath} ({tpath.exists()})")
        print(f"📌 Title:      {metadata['title']}")
        print(f"🔒 Privacy:    {privacy_status.upper()}")
        print(f"📝 Description (with Auto-Chapters):\n{metadata['description']}")
        print("=" * 70)
        return "dry_run_longform_video_id"

    if not Path(client_secrets_file).exists():
        print(f"⚠️ {client_secrets_file} not found. Skipping live YouTube upload.")
        return None

    from googleapiclient.http import MediaFileUpload

    youtube = get_authenticated_service(client_secrets_file, token_pickle_file)
    body = {
        "snippet": {
            "title": metadata["title"][:100],
            "description": metadata["description"],
            "tags": metadata.get("tags", []),
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(vpath), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    print(f"\n🚀 Uploading 16:9 Long-Form Video {vpath.name} to YouTube ({privacy_status.upper()})...")
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"   Uploaded {int(status.progress() * 100)}%...")

    video_id = response.get("id")
    video_url = f"https://youtu.be/{video_id}"
    print(f"✓ Successfully uploaded 16:9 Compilation: {video_url}")

    # Upload 1280x720 custom thumbnail via youtube.thumbnails().set()
    if tpath.exists():
        try:
            thumb_media = MediaFileUpload(str(tpath), mimetype="image/jpeg")
            youtube.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
            print(f"✓ Custom 1280x720 thumbnail uploaded via youtube.thumbnails().set()!")
        except Exception as e:
            print(f"⚠️ Thumbnail upload note: {e}")

    # Attempt to post top-level comment with all 7 links
    if metadata.get("pinned_comment"):
        post_video_comment(youtube, video_id, metadata["pinned_comment"])

    send_telegram_alert(
        f"🎬 *New 16:9 Compilation Uploaded!* ({privacy_status.upper()})\n\n"
        f"*{metadata['title']}*\n"
        f"Watch: {video_url}"
    )
    return video_id
