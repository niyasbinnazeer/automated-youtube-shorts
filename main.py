from __future__ import annotations
"""Master Orchestrator: Automated YouTube Shorts E-Commerce Affiliate Engine.

Supports:
- Direct product scraping via URL (--url https://amzn.to/...)
- Batch video generation via JSON (--batch sample_deals.json)
- Studio-grade asset polish & floating deal badges
- Indian Neural Voiceover (en-IN-NeerjaNeural / en-IN-PrabhatNeural)
- Kinetic word-synced subtitles (.ass)
- Ducked royalty-free background music
- Headless YouTube Data API v3 upload & Telegram notification
"""

import argparse
import sys
from pathlib import Path
from typing import Optional, Dict, Any, List

from pipeline.deal_scraper import extract_deal_info, scrape_amazon_deal, load_deals_from_json
from pipeline.asset_prep import generate_studio_backdrop
from pipeline.script_generator import generate_short_script
from pipeline.voice_gen import generate_voiceover_sync
from pipeline.video_assembler import render_short_video
from pipeline.yt_uploader import upload_short_to_youtube, format_youtube_metadata


def process_single_deal(
    title: str,
    deal_price: str,
    original_price: str = "",
    discount: str = "",
    features: str = "",
    image_path: str = "",
    image_url: str = "",
    gallery_urls: Optional[List[str]] = None,
    affiliate_url: str = "",
    music_path: str = "assets/music/upbeat_pop.mp3",
    voice: str = "en-IN-NeerjaNeural",
    upload: bool = False,
    enable_subtitles: bool = True,
) -> Path:
    """Renders a single high-converting YouTube Short from deal inputs."""
    print("\n" + "=" * 65)
    print(f"🚀 PROCESSING SHORT: {title} ({deal_price})")
    print("=" * 65)

    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "output"
    temp_dir = base_dir / "temp"
    processed_dir = base_dir / "assets" / "processed"

    output_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    # 1. Deal metadata & Multi-angle Gallery Images
    deal = extract_deal_info(
        title=title,
        deal_price=deal_price,
        original_price=original_price,
        discount=discount,
        features=features,
        local_image_path=image_path,
        image_url=image_url,
        gallery_urls=gallery_urls,
        affiliate_url=affiliate_url,
    )
    if not deal["images"]:
        raise ValueError("No valid product image found. Provide --image or --image-url.")

    raw_images = deal["images"]
    import re
    safe_slug = re.sub(r"_+", "_", "".join([c if c.isalnum() else "_" for c in title]))[:28].strip("_")

    # 2. AI Scriptwriting
    print("\n[Phase 1/4] Generating viral high-retention script...")
    script = generate_short_script(
        title=deal["title"],
        deal_price=deal["deal_price"],
        original_price=deal["original_price"],
        discount=deal["discount"],
        features=deal["features"],
    )
    print(f"✓ Script generated:\n  \"{script}\"")

    # 3. Neural Voiceover & Kinetic Captions
    print(f"\n[Phase 2/4] Synthesizing Indian Neural Voiceover & Subtitles ({voice})...")
    voice_target = temp_dir / f"voice_{safe_slug}.mp3"
    audio_path, ass_path, duration = generate_voiceover_sync(
        text=script,
        output_path=voice_target,
        voice=voice,
        generate_subtitles=enable_subtitles,
    )
    print(f"✓ Voiceover ready: {audio_path.name} ({duration:.2f}s)")
    if ass_path:
        print(f"✓ Kinetic Subtitles: {ass_path.name}")

    # 4. Video Assembly & Audio Ducking
    print("\n[Phase 3/4] Rendering 9:16 Short with 5-Layer Motion Graphics & Ducked Audio...")
    output_target = output_dir / f"{safe_slug}_short.mp4"
    bg_music = Path(music_path)
    if not bg_music.is_absolute():
        bg_music = base_dir / bg_music

    rendered = render_short_video(
        image_paths=raw_images,
        voiceover_path=audio_path,
        output_path=output_target,
        deal_price=deal_price,
        original_price=original_price,
        discount=discount or "FLASH DEAL",
        features=features,
        title=deal["title"],
        background_music_path=bg_music if bg_music.exists() else None,
        subtitles_path=ass_path if enable_subtitles else None,
        music_volume=0.12,
        voice_volume=1.25,
    )
    print(f"✓ Video rendered successfully: {rendered.name}")

    # 5. YouTube Upload (Unlisted)
    if upload:
        print("\n[Phase 4/4] Preparing YouTube upload...")
        meta = format_youtube_metadata(
            title=title,
            deal_price=deal_price,
            original_price=original_price,
            discount=discount,
            features=features,
            affiliate_url=affiliate_url,
        )
        upload_short_to_youtube(
            video_path=rendered,
            title=meta["title"],
            description=meta["description"],
            tags=meta["tags"],
            privacy_status="unlisted",
        )
    else:
        print("\n[Phase 4/4] YouTube upload skipped (add --upload to push to YouTube as Unlisted).")

    print(f"🎉 Complete! Final Short: {rendered}")
    return rendered


def main():
    parser = argparse.ArgumentParser(description="Automated YouTube Shorts E-Commerce Affiliate Engine")
    parser.add_argument("--demo", action="store_true", help="Run with built-in demo deal")
    parser.add_argument("--url", type=str, default="", help="Amazon or e-commerce product link to scrape")
    parser.add_argument("--batch", type=str, default="", help="Path to JSON file containing list of deals")
    parser.add_argument("--title", type=str, default="", help="Product title")
    parser.add_argument("--price", type=str, default="", help="Deal price (e.g. ₹999)")
    parser.add_argument("--mrp", type=str, default="", help="Original MRP (e.g. ₹2,499)")
    parser.add_argument("--discount", type=str, default="", help="Discount percentage (e.g. 60% OFF)")
    parser.add_argument("--features", type=str, default="", help="Key product highlights")
    parser.add_argument("--image", type=str, default="", help="Local product image path")
    parser.add_argument("--image-url", type=str, default="", help="Product image URL to download")
    parser.add_argument("--affiliate-url", type=str, default="", help="Affiliate store link")
    parser.add_argument("--music", type=str, default="assets/music/upbeat_pop.mp3", help="Background music path")
    parser.add_argument("--voice", type=str, default="en-IN-NeerjaNeural", help="Voice model")
    parser.add_argument("--no-subtitles", action="store_true", help="Disable kinetic subtitles")
    parser.add_argument("--upload", action="store_true", help="Upload to YouTube as Unlisted")

    args = parser.parse_args()

    # 1. Batch mode
    if args.batch:
        deals = load_deals_from_json(args.batch)
        print(f"Loaded {len(deals)} deals from {args.batch}...")
        for i, deal in enumerate(deals, 1):
            print(f"\n--- Batch item {i}/{len(deals)} ---")
            process_single_deal(
                title=deal.get("title", f"Deal_{i}"),
                deal_price=deal.get("deal_price", "Special Price"),
                original_price=deal.get("original_price", ""),
                discount=deal.get("discount", ""),
                features=deal.get("features", ""),
                image_path=deal.get("image_path", ""),
                image_url=deal.get("image_url", ""),
                affiliate_url=deal.get("affiliate_url", ""),
                music_path=args.music,
                voice=args.voice,
                upload=args.upload,
                enable_subtitles=not args.no_subtitles,
            )
        return

    # 2. URL scrape mode
    if args.url:
        print(f"Scraping product details & gallery from: {args.url}...")
        try:
            from pipeline.fetch_deal import fetch_amazon_deal
            scraped = fetch_amazon_deal(args.url)
        except Exception as e:
            print(f"fetch_amazon_deal fallback ({e}). Using deal_scraper...")
            scraped = scrape_amazon_deal(args.url)

        gallery = scraped.get("images") or scraped.get("gallery_urls") or []
        first_img = gallery[0] if gallery else scraped.get("image_url", "")

        process_single_deal(
            title=scraped["title"],
            deal_price=scraped.get("deal_price") or scraped.get("price") or "Special Price",
            original_price=scraped.get("original_price", ""),
            discount=scraped.get("discount", ""),
            features=scraped.get("features", ""),
            image_url=first_img,
            gallery_urls=gallery,
            affiliate_url=scraped.get("affiliate_url", ""),
            music_path=args.music,
            voice=args.voice,
            upload=args.upload,
            enable_subtitles=not args.no_subtitles,
        )
        return

    # 3. Explicit CLI arguments or Demo Fallback
    if args.title:
        process_single_deal(
            title=args.title,
            deal_price=args.price or "Special Price",
            original_price=args.mrp,
            discount=args.discount or "Limited Deal",
            features=args.features,
            image_path=args.image,
            image_url=args.image_url,
            affiliate_url=args.affiliate_url,
            music_path=args.music,
            voice=args.voice,
            upload=args.upload,
            enable_subtitles=not args.no_subtitles,
        )
    else:
        print("Running pipeline in DEMO mode...")
        process_single_deal(
            title="Premium Wireless Earbuds",
            deal_price="₹999",
            original_price="₹2,499",
            discount="60% OFF",
            features="active noise cancellation, deep bass, 40-hour playtime",
            image_path="assets/sample_products/test_product.jpg",
            affiliate_url="https://amzn.to/sample-deal",
            music_path=args.music,
            voice=args.voice,
            upload=args.upload,
            enable_subtitles=not args.no_subtitles,
        )


if __name__ == "__main__":
    main()
