from __future__ import annotations
"""Master Autonomous Pipeline Runner (Zero-Touch YouTube Shorts Affiliate Engine).

Usage:
  # 1. 100% Autonomous Zero-Touch Run (Discovers fresh Amazon deal, renders creator Short, and uploads):
  python run_pipeline.py

  # 2. Autonomous Local Only (renders fresh deal without YouTube upload):
  python run_pipeline.py --no-upload

  # 3. Specific Amazon Product URL:
  python run_pipeline.py --url "https://www.amazon.in/dp/B0GKFDM4JZ"

  # 4. Built-in Demo Deal:
  python run_pipeline.py --demo
"""

import os
import sys
import argparse
from pathlib import Path
from typing import Optional, Dict, Any, List

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline.discover_deals import discover_top_deal, record_posted_deal, is_already_posted
from pipeline.fetch_deal import fetch_amazon_deal
from pipeline.deal_scraper import extract_deal_info
from pipeline.script_generator import generate_short_script
from pipeline.voice_gen import generate_voiceover_sync
from pipeline.video_assembler import render_short_video
from pipeline.yt_uploader import upload_short_to_youtube, format_youtube_metadata, music_credit_for


def execute_deal_pipeline(
    deal: Dict[str, Any],
    upload: bool = True,
    privacy: str = "unlisted",
    voice: str = "en-IN-NeerjaNeural",
    music_path: str = "assets/music/tech_cipher.mp3",
    cta_mode: str = "auto",
    enable_subtitles: bool = True,
    renderer: Optional[str] = None,
) -> Path:
    """Executes end-to-end Short creation: Scriptwriting -> Voiceover -> Compositing -> YouTube Upload -> History Log."""
    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "output"
    temp_dir = base_dir / "temp"

    output_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    title = deal["title"]
    deal_price = deal.get("deal_price") or deal.get("price") or "Special Price"
    original_price = deal.get("original_price") or ""
    discount = deal.get("discount") or ""
    # Never show an MRP or "% OFF" that contradicts the price (the voice, the screen and the title all use these)
    from pipeline.deal_checks import reconcile_prices
    original_price, discount, price_note = reconcile_prices(deal_price, original_price, discount)
    if price_note:
        print(f"⚠️ Price check: {price_note}")
    features = deal.get("features") or ""
    affiliate_url = deal.get("affiliate_url") or deal.get("url") or ""
    images = deal.get("images") or []

    import re
    safe_slug = re.sub(r"_+", "_", "".join([c if c.isalnum() else "_" for c in title]))[:28].strip("_")

    print("\n" + "=" * 65)
    print(f"🚀 PIPELINE ACTIVE: {title}")
    print(f"   Deal Price: {deal_price} | MRP: {original_price} | {discount}")
    print(f"   Gallery:    {len(images)} product images")
    print(f"   Affiliate:  {affiliate_url}")
    print(f"   CTA Mode:   {cta_mode}")
    print("=" * 65)

    bg_music = Path(music_path)
    if not bg_music.is_absolute():
        bg_music = base_dir / bg_music
    if bg_music.exists():
        print(f"✓ Background music: {bg_music.name}")
    else:
        print(f"⚠️ Background music not found at {bg_music}; rendering with voice only.")

    # Download & resolve local image files
    local_images: List[Path] = []
    urls_to_download: List[str] = []

    for item in images:
        if isinstance(item, (str, Path)) and Path(str(item)).exists():
            local_images.append(Path(str(item)).resolve())
        elif isinstance(item, str) and item.startswith("http"):
            urls_to_download.append(item)

    if urls_to_download:
        from pipeline.deal_scraper import download_product_image
        for i, u in enumerate(urls_to_download[:4]):
            target = base_dir / "assets" / "sample_products" / f"{safe_slug}_angle_{i}.jpg"
            try:
                dl = download_product_image(u, target)
                if dl.exists() and dl not in local_images:
                    local_images.append(dl)
            except Exception as e:
                print(f"Error downloading image {u}: {e}")

    if not local_images:
        fallback = base_dir / "assets" / "sample_products" / "test_product.jpg"
        if fallback.exists():
            local_images.append(fallback)
        else:
            raise ValueError(f"No valid images available for {title}.")


    # Remotion motion graphics renderer (default). The classic renderer is used only with --renderer classic,
    # or as a fallback when ALLOW_CLASSIC_FALLBACK=1.
    renderer = (renderer or os.getenv("RENDERER", "remotion")).strip().lower()
    rendered_video: Optional[Path] = None
    if renderer == "remotion":
        try:
            rendered_video = _render_remotion_short(
                title=title, deal_price=deal_price, original_price=original_price, discount=discount,
                features=features, images=local_images, bg_music=bg_music if bg_music.exists() else None,
                output_target=output_dir / f"{safe_slug}_short.mp4", temp_dir=temp_dir, safe_slug=safe_slug,
            )
        except Exception as e:
            # Don't post the old look by accident: stop this Short unless the fallback is switched on on purpose
            if os.getenv("ALLOW_CLASSIC_FALLBACK", "").strip() != "1":
                raise RuntimeError(f"Remotion render failed, so no Short was posted this run: {e}") from e
            print(f"⚠️ Remotion render failed ({e}); ALLOW_CLASSIC_FALLBACK=1, so using the classic renderer.")
            rendered_video = None

    if rendered_video is None:
        # 1. AI Scriptwriting
        print("\n[Phase 1/4] Generating viral high-retention script...")
        script = generate_short_script(
            title=title,
            deal_price=deal_price,
            original_price=original_price,
            discount=discount,
            features=features,
            cta_mode=cta_mode,
        )
        print(f"✓ Script generated:\n  \"{script}\"")

        # 2. Neural Voiceover & Word-Synced Captions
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
            print(f"✓ Kinetic Subtitles: {ass_path.name} (MarginV=580 Safe Zone)")

        # 3. Creator-Grade Video Assembly
        print("\n[Phase 3/4] Rendering 9:16 Short with Dual-Engine Cards & Snappy Concat Cuts...")
        output_target = output_dir / f"{safe_slug}_short.mp4"
        rendered_video = render_short_video(
            image_paths=local_images,
            voiceover_path=audio_path,
            output_path=output_target,
            deal_price=deal_price,
            original_price=original_price,
            discount=discount,
            features=features,
            title=title,
            background_music_path=bg_music if bg_music.exists() else None,
            subtitles_path=ass_path if enable_subtitles else None,
            music_volume=0.08,
            voice_volume=1.25,
        )
        print(f"✓ Video rendered successfully: {rendered_video.name}")

    # 4. YouTube Upload
    video_id = ""
    if upload:
        print(f"\n[Phase 4/4] Uploading to YouTube as {privacy.upper()}...")
        meta = format_youtube_metadata(
            title=title,
            deal_price=deal_price,
            original_price=original_price,
            discount=discount,
            features=features,
            affiliate_url=affiliate_url,
            music_credit=music_credit_for(bg_music) if bg_music.exists() else "",
            price_verified=deal.get("price_verified", True) is not False,
        )
        try:
            video_id = upload_short_to_youtube(
                video_path=rendered_video,
                title=meta["title"],
                description=meta["description"],
                tags=meta["tags"],
                privacy_status=privacy,
                pinned_comment=meta.get("pinned_comment", ""),
            )
            if not video_id:
                raise RuntimeError("YouTube upload failed: No video ID returned by YouTube API.")
        except Exception as e:
            print(f"❌ YouTube upload error: {e}")
            raise
    else:
        print("\n[Phase 4/4] YouTube upload skipped (--no-upload set).")

    # 5. Persistent Deal History Logging & Google Sheets/CSV Mobile Tagging Tracker
    record_posted_deal(deal, video_path=str(rendered_video))
    if renderer == "remotion":
        from pipeline.voice_rotation import advance
        advance()  # female and male voices take turns in runs of 1 to 3 Shorts
    try:
        from pipeline.tracker import log_deal_to_trackers
        from pipeline.fetch_deal import extract_asin
        try:
            asin = deal.get("asin") or extract_asin(affiliate_url)
        except Exception:
            asin = ""
        log_deal_to_trackers(
            title=title,
            asin=asin,
            deal_price=deal_price,
            original_price=original_price,
            discount=discount,
            affiliate_url=affiliate_url,
            video_id=video_id,
            status="Uploaded (Ready to Tag)" if upload else "Rendered Local",
            pinned_comment=meta.get("pinned_comment", ""),
        )
    except Exception as e:
        print(f"Tracker note: {e}")

    print("\n" + "=" * 65)
    print(f"🎉 SHORT COMPLETE: {rendered_video}")
    print("=" * 65)

    return rendered_video


def _render_remotion_short(title, deal_price, original_price, discount, features, images, bg_music, output_target, temp_dir, safe_slug) -> Path:
    """Plan -> Gemini voice -> Remotion render. Raises on any failure so the caller can fall back."""
    from pipeline.short_plan import build_short_plan, plan_script_text
    from pipeline.gemini_voice import make_voice_lines
    from pipeline.remotion_render import render_with_remotion
    from pipeline.asset_prep import product_cutout_plain, is_studio_product_image

    print("\n[Phase 1/4] Planning the Short (hook, features, price, link in bio)...")
    plan = build_short_plan(title, deal_price, original_price, discount, features)
    print(f"✓ Script: \"{plan_script_text(plan)}\"")

    print("\n[Phase 2/4] Recording the voiceover (Gemini, Indian English)...")
    from pipeline.voice_rotation import current_voice
    gender, gemini_voice, edge_voice = current_voice()
    print(f"   Voice for this Short: {gender} ({gemini_voice})")
    voice_dir = temp_dir / f"voice_{safe_slug}"
    voice_lines = make_voice_lines(plan["lines"], voice_dir, voice=gemini_voice, edge_voice=edge_voice)

    print("\n[Phase 3/4] Rendering the motion graphics Short with Remotion...")
    studio = [p for p in images if is_studio_product_image(p)]
    source = studio[0] if studio else images[0]
    cut = product_cutout_plain(source, force_card=not studio)
    product_png = temp_dir / f"product_{safe_slug}.png"
    cut.save(product_png)
    return render_with_remotion(plan, voice_lines, voice_dir, product_png, output_target, music=bg_music, run_name=safe_slug)


def run_autonomous_discovery(
    upload: bool = True,
    privacy: str = "public",
    min_discount: int = 35,
    music_path: str = "assets/music/tech_cipher.mp3",
    voice: str = "en-IN-NeerjaNeural",
) -> Optional[Path]:
    """Autonomous entrypoint: finds top fresh deal from Amazon and executes pipeline."""
    deal = discover_top_deal(min_discount_pct=min_discount)
    if not deal:
        msg = "No deal with a live-checked price was found, so no Short was made this run."
        print(msg)
        if os.getenv("GITHUB_ACTIONS"):
            print(f"::warning::{msg} The skip lines in the log say why each product failed. Once Amazon approves the Creators API, add its secrets for official live prices.")
        return None

    return execute_deal_pipeline(
        deal=deal,
        upload=upload,
        privacy=privacy,
        voice=voice,
        music_path=music_path,
    )


def main():
    parser = argparse.ArgumentParser(description="Master Autonomous YouTube Shorts Affiliate Engine")
    parser.add_argument("--auto", action="store_true", help="Explicitly force autonomous deal discovery (default when no args provided)")
    parser.add_argument("--url", type=str, default="", help="Scrape and process a specific Amazon product URL")
    parser.add_argument("--demo", action="store_true", help="Run pipeline with built-in demo deal")
    parser.add_argument("--min-discount", type=int, default=35, help="Minimum discount percentage threshold for auto-discovery (default: 35)")
    parser.add_argument("--no-upload", action="store_true", help="Disable YouTube upload (local render only)")
    parser.add_argument("--privacy", type=str, default="public", choices=["public", "unlisted", "private"], help="YouTube privacy status (default: public)")
    parser.add_argument("--music", type=str, default="assets/music/tech_cipher.mp3", help="Background music track (default: safe tech_cipher.mp3)")
    parser.add_argument("--voice", type=str, default="en-IN-NeerjaNeural", help="Microsoft voice for the classic renderer")
    parser.add_argument("--renderer", type=str, default="", choices=["", "remotion", "classic"], help="remotion (default, motion graphics) or classic (the old ffmpeg look)")
    parser.add_argument("--title", type=str, default="", help="Manual product title override")
    parser.add_argument("--price", type=str, default="", help="Manual deal price override")
    parser.add_argument("--mrp", type=str, default="", help="Manual MRP override")
    parser.add_argument("--discount", type=str, default="", help="Manual discount override")
    parser.add_argument("--images", type=str, default="", help="Manual image paths (comma-separated)")
    parser.add_argument("--affiliate-url", type=str, default="", help="Manual affiliate URL override")

    args = parser.parse_args()
    if args.renderer:
        os.environ["RENDERER"] = args.renderer

    # Determine execution mode:
    # If no URL, no demo, no manual title provided -> 100% Autonomous Deal Discovery Mode
    is_auto_mode = args.auto or (not args.url and not args.demo and not args.title)

    should_upload = not args.no_upload

    if is_auto_mode:
        print("\n⚡ ZERO-TOUCH AUTONOMOUS MODE ACTIVATED")
        print("   Auto-discovering freshest Amazon India Electronics deal...")
        run_autonomous_discovery(
            upload=should_upload,
            privacy=args.privacy,
            min_discount=args.min_discount,
            music_path=args.music,
            voice=args.voice,
        )
        return

    # Specific URL mode
    if args.url:
        print(f"\n🔍 Processing specific product URL: {args.url}")
        deal = fetch_amazon_deal(args.url)
        execute_deal_pipeline(
            deal=deal,
            upload=should_upload,
            privacy=args.privacy,
            voice=args.voice,
            music_path=args.music,
        )
        return

    # Demo mode
    if args.demo:
        demo_deal = {
            "title": "Premium Wireless Noise Cancelling Earbuds",
            "deal_price": "₹1,499",
            "original_price": "₹3,999",
            "discount": "62% OFF",
            "features": "Active Noise Cancelling, 40-hr battery life, Type-C fast charge",
            "affiliate_url": "https://www.amazon.in/dp/B09XS7JWHH?tag=dealcircuit08-21",
            "images": [
                Path("assets/sample_products/test_product.jpg").resolve()
            ],
        }
        execute_deal_pipeline(
            deal=demo_deal,
            upload=should_upload,
            privacy=args.privacy,
            voice=args.voice,
            music_path=args.music,
        )
        return

    # Manual CLI parameter mode
    if args.title:
        manual_images = [Path(p.strip()).resolve() for p in args.images.split(",")] if args.images else [Path("assets/sample_products/test_product.jpg").resolve()]
        manual_deal = {
            "title": args.title,
            "deal_price": args.price or "Special Price",
            "original_price": args.mrp or "",
            "discount": args.discount or "LIMITED DEAL",
            "features": "High efficiency, durable, sleek design",
            "affiliate_url": args.affiliate_url or f"https://www.amazon.in/?tag=dealcircuit08-21",
            "images": manual_images,
        }
        execute_deal_pipeline(
            deal=manual_deal,
            upload=should_upload,
            privacy=args.privacy,
            voice=args.voice,
            music_path=args.music,
        )


if __name__ == "__main__":
    main()
