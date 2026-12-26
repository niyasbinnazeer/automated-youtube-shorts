from __future__ import annotations
"""YouTube Upload & Mobile Handoff Module.

Uploads rendered Shorts as UNLISTED via YouTube Data API v3,
and alerts Telegram for the 30-second mobile product tagging checkpoint.
"""

import os
import sys
import re
import pickle
import argparse
from pathlib import Path
from typing import Optional, Dict, Any, Union, List
import requests
from dotenv import load_dotenv

from pipeline.url_cleaner import get_clean_affiliate_url

load_dotenv()


# Attribution for the bundled background tracks. Only add a track here once its licence is confirmed.
MUSIC_CREDITS = {
    "tech_cipher.mp3": "🎵 Music: 'Cipher' by Kevin MacLeod (incompetech.com) Licensed under Creative Commons By Attribution 4.0",
}


def music_credit_for(music_path: Optional[Union[str, Path]]) -> str:
    """Returns the attribution line for the track actually mixed into the video ('' when none was used)."""
    if not music_path:
        return ""
    return MUSIC_CREDITS.get(Path(str(music_path)).name, "")



def _brand_and_type(title: str):
    from pipeline.deal_checks import display_name, product_type
    brand = re.sub(r"[^a-z0-9]", "", display_name(title, max_chars=30).split(" ")[0].lower())
    kind = re.sub(r"[^a-z0-9]", "", product_type(title).lower())
    return (brand if len(brand) >= 2 else ""), kind


def shorts_hashtags(title: str) -> str:
    """Hashtags for the description: the two the channel always uses, then product type, brand and the India finds tag.

    YouTube shows the first three above the title, so the broad deal tags come first.
    """
    brand, kind = _brand_and_type(title)
    tags = ["#Shorts", "#amazondeals", "#techdeals"]
    if kind:
        tags.append("#" + kind)
    if brand and brand != kind:
        tags.append("#" + brand)
    tags.append("#amazonfindsindia")
    return " ".join(tags)


def _product_tags(title: str) -> list:
    brand, kind = _brand_and_type(title)
    out = []
    if kind:
        out += [kind, f"{kind} deal", f"best {kind} under budget"]
    if brand:
        out += [brand, f"{brand} deal"]
    return out


def format_youtube_metadata(
    title: str,
    deal_price: str,
    original_price: str = "",
    discount: str = "",
    features: str = "",
    affiliate_url: str = "",
    music_credit: str = "",
    price_verified: bool = True,
) -> Dict[str, Any]:
    """Generates high-CTR title, structured description with primary link at line 1, pinned comment, and SEO tags."""
    # Price and product first, so the feed (which cuts titles short) still shows what it is and what it costs
    from pipeline.deal_checks import display_name
    clean_title = display_name(title, max_chars=48)
    clean_aff_url = get_clean_affiliate_url(affiliate_url) if affiliate_url else ""

    disc_clean = (discount or "").strip().upper()
    if disc_clean and "%" in disc_clean:
        tail = f" | {disc_clean if 'OFF' in disc_clean else disc_clean + ' OFF'} #Shorts"
    else:
        tail = " | Today's Deal #Shorts"
    yt_title = f"{deal_price} {clean_title}{tail}"
    if len(yt_title) > 98:
        yt_title = f"{deal_price} {display_name(title, max_chars=26)}{tail}"

    tg_link = os.getenv("TELEGRAM_CHANNEL_LINK", "https://t.me/DealCircuitDaily")
    wa_link = os.getenv("WHATSAPP_CHANNEL_LINK", "")
    web_link = os.getenv("DEALS_WEBSITE_LINK", "https://dealcircuit.in")

    community_lines = [
        "🚀 JOIN OUR VIP DEALS COMMUNITY (Non-Stop Loot Deals & Price Drops!):",
        f"🌐 Website (All 20+ Live Deals): {web_link}",
        f"📱 Telegram VIP: {tg_link}",
    ]
    if wa_link:
        community_lines.append(f"💬 WhatsApp Channel: {wa_link}")
    community_lines.append("")

    desc_lines = []
    if clean_aff_url:
        desc_lines.extend([
            f"⚡ GRAB THIS DEAL HERE: {clean_aff_url}",
            ("⚠️ Price checked on Amazon at upload. It may change soon!" if price_verified
             else "⚠️ Price shown is from our last check and may have changed. See today's price on Amazon."),
            "",
        ])

    desc_lines.extend([
        f"🔥 Deal: {title}",
        f"💰 Offer Price: {deal_price}" + (f" (MRP: {original_price})" if original_price else ""),
    ] + ([f"🎯 Highlights: {features}"] if features else []) + [
        "",
        "🛒 HOW TO BUY:",
        f"👉 Direct Amazon Link: {clean_aff_url or 'Link in bio'}",
        "",
    ] + community_lines + [
        "🔔 SUBSCRIBE to @DealCircuitDaily for 3 daily hidden Amazon price crashes!",
        "",
        "⚖️ AFFILIATE DISCLOSURE:",
        "This video contains affiliate links. When you purchase through links in this description, I earn an affiliate commission at zero additional cost to you.",
        "",
    ] + ([music_credit, ""] if music_credit else []) + [
        shorts_hashtags(title),
    ])

    link_label = f"DIRECT DEAL LINK ({discount})" if disc_clean and "%" in disc_clean else "DIRECT DEAL LINK"
    pinned_comment = (
        f"🔥 {link_label}: {clean_aff_url}\n"
        f"🌐 All 20+ Live Deals & Verified Coupons: {web_link}\n"
        f"⏰ Price can change any time. Tap above to see today's price.\n"
        f"🔔 Join our Telegram for non-stop lightning drops: {tg_link}"
    )

    tags = [
        "Shorts",
        "YouTube Shorts",
        "tech gadgets",
        "amazon finds",
        "amazon tech finds",
        "gadgets 2026",
        "cool tech under 1000",
        "best tech deals",
        "amazon gadgets india",
        "smart home gadgets",
        "tech deals",
        "viral gadgets",
        "deals of the day",
        "amazon affiliate",
        "amazon deals india",
        "amazon finds india",
    ] + _product_tags(title)

    # YouTube Data API prohibits < and > in title and description
    clean_desc = re.sub(r"[<>]", "", "\n".join(desc_lines))
    clean_yt_title = re.sub(r"[<>]", "", yt_title)

    return {
        "title": clean_yt_title,
        "description": clean_desc,
        "pinned_comment": pinned_comment,
        "tags": tags,
    }


def send_telegram_alert(message: str) -> bool:
    """Sends notification to Telegram bot."""
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not bot_token or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown",
    }
    try:
        res = requests.post(url, json=payload, timeout=10)
        return res.status_code == 200
    except Exception as e:
        print(f"Telegram notification warning: {e}")
        return False


def get_authenticated_service(
    client_secrets_file: str = "client_secrets.json",
    token_pickle_file: str = "token.pickle",
):
    """Performs or refreshes OAuth2 authentication and returns YouTube service."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    SCOPES = [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.force-ssl",
    ]
    creds = None

    if Path(token_pickle_file).exists():
        try:
            with open(token_pickle_file, "rb") as token:
                creds = pickle.load(token)
        except Exception:
            creds = None

    # Check if existing credentials lack youtube.force-ssl (required for posting comments & custom thumbnails)
    if creds and getattr(creds, "scopes", None):
        if "https://www.googleapis.com/auth/youtube.force-ssl" not in creds.scopes and not (os.getenv("CI") or os.getenv("GITHUB_ACTIONS")):
            print("ℹ️ Upgrading OAuth token to include youtube.force-ssl (for auto-comments & custom thumbnails)...")
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as ref_err:
                if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
                    raise RuntimeError(
                        f"YouTube OAuth refresh token failed ({ref_err}). "
                        "Please re-authorize locally and update YOUTUBE_TOKEN_BASE64 in GitHub Secrets."
                    )
                print(f"⚠️ Saved YouTube token expired/revoked ({ref_err}). Re-authorizing via browser...")
                creds = None

        if not creds or not creds.valid:
            if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
                raise RuntimeError(
                    "YouTube OAuth credentials missing or unauthenticated in CI runner. "
                    "Ensure YOUTUBE_CLIENT_SECRETS and YOUTUBE_TOKEN_BASE64 are properly configured in GitHub Secrets."
                )
            print("\n🔑 Launching browser for YouTube OAuth authorization...")
            print("Please select your YouTube account/channel and grant permission.")
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets_file, SCOPES)
            creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
        with open(token_pickle_file, "wb") as token:
            pickle.dump(creds, token)
        print("✓ Successfully authenticated! Credentials saved to token.pickle.")

    return build("youtube", "v3", credentials=creds)


def upload_short_to_youtube(
    video_path: Union[str, Path],
    title: str,
    description: str,
    tags: Optional[List[str]] = None,
    client_secrets_file: str = "client_secrets.json",
    token_pickle_file: str = "token.pickle",
    privacy_status: str = "unlisted",
    pinned_comment: str = "",
    dry_run: bool = False,
    synthetic: bool = False,
) -> Optional[str]:
    """Uploads video to YouTube using official YouTube Data API v3.

    Returns the uploaded YouTube Video ID or None if credentials are not configured.
    """
    path = Path(video_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Video file not found: {path}")

    if dry_run:
        print("\n" + "=" * 60)
        print("🔍 [DRY-RUN] YOUTUBE UPLOAD PREVIEW")
        print("=" * 60)
        print(f"📁 Video:       {path.name} ({path.stat().st_size / (1024*1024):.2f} MB)")
        print(f"📌 Title:       {title}")
        print(f"🔒 Visibility:  {privacy_status.upper()}")
        print(f"🏷️ Tags:        {', '.join(tags or [])}")
        print(f"📝 Description:\n{description}")
        print("=" * 60)
        return "mock_video_id_dry_run"

    secrets_path = Path(client_secrets_file)
    if not secrets_path.exists():
        print(f"\n[YouTube Upload Pending] {client_secrets_file} not found.")
        print(f"Video is ready for manual upload at: {path}")
        return None

    from googleapiclient.http import MediaFileUpload

    youtube = get_authenticated_service(client_secrets_file, token_pickle_file)

    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags or ["Shorts", "Deals", "Affiliate"],
            "categoryId": "22",  # People & Blogs / Shopping
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }
    if synthetic:
        # YouTube's "altered or synthetic content" setting: required for a realistic AI-generated person
        body["status"]["containsSyntheticMedia"] = True

    media = MediaFileUpload(str(path), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    print(f"Uploading {path.name} to YouTube ({privacy_status})...")
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploaded {int(status.progress() * 100)}%...")

    video_id = response.get("id")
    video_url = f"https://youtube.com/shorts/{video_id}"
    print(f"\nSuccessfully uploaded: {video_url} (Status: {privacy_status})")

    # Attempt to post top-level affiliate deal comment automatically
    if pinned_comment:
        post_video_comment(youtube, video_id, pinned_comment)

    # Send mobile handoff alert
    alert_msg = (
        f"🎬 *Short Uploaded!* ({privacy_status.upper()})\n\n"
        f"*{title}*\n"
        f"Link: {video_url}\n"
    )
    send_telegram_alert(alert_msg)

    return video_id


def post_video_comment(youtube, video_id: str, comment_text: str) -> Optional[str]:
    """Posts a top-level affiliate link comment on the uploaded video."""
    if not comment_text:
        return None
    try:
        body = {
            "snippet": {
                "videoId": video_id,
                "topLevelComment": {
                    "snippet": {
                        "textOriginal": comment_text
                    }
                }
            }
        }
        res = youtube.commentThreads().insert(part="snippet", body=body).execute()
        print(f"✓ Top affiliate comment posted on video {video_id}!")
        return res.get("id")
    except Exception as e:
        print(f"Auto-comment note (requires youtube.force-ssl scope): {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description="YouTube Uploader & Telegram Handoff")
    parser.add_argument("--video", type=str, default="", help="Path to MP4 video file to upload")
    parser.add_argument("--title", type=str, default="", help="Custom video title")
    parser.add_argument("--desc", type=str, default="", help="Custom video description")
    parser.add_argument("--price", type=str, default="", help="Deal price for metadata formatting")
    parser.add_argument("--mrp", type=str, default="", help="Original MRP")
    parser.add_argument("--discount", type=str, default="", help="Discount percentage")
    parser.add_argument("--affiliate-url", type=str, default="", help="Amazon affiliate product link")
    parser.add_argument("--privacy", type=str, default="unlisted", choices=["public", "unlisted", "private"], help="Privacy status (default: unlisted)")
    parser.add_argument("--test-meta", action="store_true", help="Print formatted metadata sample")
    parser.add_argument("--test-telegram", action="store_true", help="Send test message to Telegram bot")
    parser.add_argument("--auth", action="store_true", help="Run one-time YouTube OAuth authorization in browser")
    args = parser.parse_args()

    if args.auth:
        print("Starting one-time YouTube OAuth setup...")
        get_authenticated_service()
    elif args.video:
        vid_path = Path(args.video).resolve()
        if not vid_path.exists():
            print(f"Error: Video file not found: {args.video}")
            sys.exit(1)

        title = args.title or vid_path.stem.replace("_short", "").replace("_", " ")
        if args.desc:
            desc = args.desc
            tags = ["Shorts", "Deals", "Affiliate"]
        else:
            meta = format_youtube_metadata(
                title=title,
                deal_price=args.price or "Special Price",
                original_price=args.mrp or "",
                discount=args.discount or "",
                affiliate_url=args.affiliate_url or "",
            )
            title = meta["title"]
            desc = meta["description"]
            tags = meta["tags"]

        upload_short_to_youtube(
            video_path=vid_path,
            title=title,
            description=desc,
            tags=tags,
            privacy_status=args.privacy,
        )
    elif args.test_meta:
        meta = format_youtube_metadata(
            title="Premium Wireless Earbuds",
            deal_price="₹1,499",
            original_price="₹3,999",
            discount="62% OFF",
            features="Active Noise Cancelling, 40-hr battery, fast USB-C charge",
            affiliate_url="https://amzn.to/sample-earbuds",
        )
        print("TITLE:\n", meta["title"])
        print("\nDESCRIPTION:\n", meta["description"])
        print("\nTAGS:\n", meta["tags"])
    elif args.test_telegram:
        success = send_telegram_alert("🚀 *Test Alert:* Antigravity YouTube Shorts pipeline is ready!")
        print("Telegram alert sent successfully!" if success else "Telegram credentials not configured in .env.")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
