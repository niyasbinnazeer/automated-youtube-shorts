"""DealCircuit presenter video, every 2 days: find a deal, make the presenter video on Modal, send it to Niyas's
Telegram with Approve / Redo / Skip, and post it to YouTube only after Approve.

  python run_presenter.py                    find today's deal and run the whole thing
  python run_presenter.py --url URL          use this Amazon product
  python run_presenter.py --no-upload        everything but the YouTube upload (Approve then only prints the upload)
  python run_presenter.py --deal-json f.json a deal written by hand (tests)

Needs, besides the Shorts pipeline's secrets: MODAL_TOKEN_ID, MODAL_TOKEN_SECRET and TELEGRAM_REVIEW_CHAT_ID.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline.presenter import review

BASE = Path(__file__).resolve().parent
DISCLOSURE = ("#ad Affiliate link: as an Amazon Associate I earn from qualifying purchases. "
              "The presenter in this video is AI-generated.")


def local_images(deal: Dict[str, Any], slug: str) -> List[Path]:
    from pipeline.deal_scraper import download_product_image
    found: List[Path] = []
    for i, item in enumerate(deal.get("images") or []):
        if isinstance(item, (str, Path)) and Path(str(item)).exists():
            found.append(Path(str(item)).resolve())
        elif isinstance(item, str) and item.startswith("http") and len(found) < 4:
            target = BASE / "assets" / "sample_products" / f"{slug}_presenter_{i}.jpg"
            try:
                found.append(download_product_image(item, target))
            except Exception as e:
                print(f"Image download failed: {e}")
    if not found:
        raise ValueError("No product images for this deal")
    return found


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="")
    parser.add_argument("--deal-json", default="", help="a deal written by hand (title, deal_price, original_price, discount, features, affiliate_url, images), for tests")
    parser.add_argument("--no-upload", action="store_true")
    parser.add_argument("--hours", type=float, default=float(os.getenv("REVIEW_HOURS", "5")), help="how long to wait for a button press")
    parser.add_argument("--redos", type=int, default=2)
    parser.add_argument("--min-discount", type=int, default=35)
    parser.add_argument("--make-only", action="store_true", help="make the video and stop, with no Telegram review (tests)")
    args = parser.parse_args()
    review.review_chat()  # stop early if the review chat is missing

    from pipeline.discover_deals import discover_top_deal, record_posted_deal
    from pipeline.fetch_deal import fetch_amazon_deal
    from pipeline.presenter.make import make_video

    if args.deal_json:
        import json
        deal = json.loads(Path(args.deal_json).read_text())
    else:
        deal = fetch_amazon_deal(args.url) if args.url else discover_top_deal(min_discount_pct=args.min_discount)
    if not deal:
        review.send_message("Presenter video: no deal with a live-checked price was found today, so nothing was made.")
        print("No deal found.")
        return
    slug = re.sub(r"_+", "_", "".join(c if c.isalnum() else "_" for c in deal["title"]))[:28].strip("_")
    images = local_images(deal, slug)
    music = BASE / "assets" / "music" / "tech_cipher.mp3"

    for take in range(args.redos + 1):
        work = BASE / "temp" / f"presenter_{slug}_{take}"
        out = BASE / "output" / f"{slug}_presenter_{take}.mp4"
        try:
            made = make_video(deal, images, work, out, take=take, music=music)
        except Exception as e:
            review.send_message(f"Presenter video for {deal['title'][:80]} failed while being made: {str(e)[:300]}")
            raise
        if args.make_only:
            print(f"Made {made['video']}")
            return
        caption = (f"Presenter video to review{' (take ' + str(take + 1) + ')' if take else ''}: {deal['title'][:120]}\n"
                   f"Price checked: {deal.get('deal_price')}"
                   + (f" (MRP {deal.get('original_price')})" if deal.get("original_price") else "")
                   + f"\nSays: {' / '.join(made['lines'])}"[:700]
                   + "\nNothing is posted until you tap Approve.")
        rid = review.send_for_review(made["video"], caption, redo_left=args.redos - take)
        decision = review.wait_for_decision(rid, args.hours)
        print(f"Decision: {decision}")
        if decision == "redo":
            continue
        if decision in ("skip", "timeout"):
            review.send_message("Skipped: this presenter video was not posted." if decision == "skip" else
                                f"No answer within {args.hours:g} hours, so this presenter video was not posted.")
            return
        post(deal, made, args.no_upload)
        if not args.no_upload:
            record_posted_deal(deal, video_path=str(made["video"]))
        return
    review.send_message("No more redos for this deal, so nothing was posted.")


def post(deal: Dict[str, Any], made: Dict[str, Any], dry_run: bool) -> None:
    from pipeline.yt_uploader import format_youtube_metadata, upload_short_to_youtube, music_credit_for
    meta = format_youtube_metadata(
        title=deal["title"], deal_price=deal.get("deal_price"), original_price=deal.get("original_price") or "",
        discount=deal.get("discount") or "", features=deal.get("features") or "",
        affiliate_url=deal.get("affiliate_url") or deal.get("url") or "",
        music_credit=music_credit_for(BASE / "assets" / "music" / "tech_cipher.mp3"),
        price_verified=deal.get("price_verified", True) is not False)
    lines = meta["description"].split("\n")
    description = "\n".join(lines[:1] + [DISCLOSURE] + lines[1:])  # the disclosure sits right under the deal link
    video_id = upload_short_to_youtube(made["video"], meta["title"], description, tags=meta["tags"],
                                       privacy_status="public", pinned_comment=meta.get("pinned_comment", ""),
                                       dry_run=dry_run, synthetic=True)
    if not video_id:
        raise RuntimeError("YouTube upload returned no video ID")
    review.send_message(("Test run, not posted. Would have uploaded: " if dry_run else "Posted: ")
                        + f"https://youtube.com/shorts/{video_id}")


if __name__ == "__main__":
    main()
