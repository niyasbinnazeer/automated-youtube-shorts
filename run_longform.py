from __future__ import annotations
"""Master Orchestrator for Automated 16:9 Long-Form Compilation Videos (`run_longform.py`).

Generates 4-to-5-minute horizontal (1920x1080) "Top 7 Gadgets" compilation videos:
1. Multi-Product Discovery & Input (`pipeline/discover_bundle.py`)
2. Structured 9-Block Compilation Script & TTS Audio (`pipeline/script_longform.py`)
3. 1920x1080 Widescreen Split-Screen Renderer with 0.4s Crossfades & Whoosh SFX (`pipeline/render_longform.py`)
4. Auto-Chapters, Multi-Link Description & 1280x720 Thumbnail Uploader (`pipeline/upload_youtube.py`)

Usage Examples:
  # 1. Theme + Price Ceiling Discovery (local render preview, no YouTube upload):
  python run_longform.py --theme "Useful Amazon Gadgets" --max-price 499 --count 7 --no-upload

  # 2. Explicit list of 7 Amazon ASINs or URLs:
  python run_longform.py --urls B0DDHM6D3L,B0G48KWP3C,B0CR6JQT6F,B09YDFK58H,B0B5LW5DFQ,B0B7J7NF7Z,B0D78XSMSM --no-upload

  # 3. Full End-to-End Production & Public YouTube Upload:
  python run_longform.py --theme "Useful Amazon Gadgets" --max-price 499 --count 7 --privacy public
"""

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional, Dict, Any

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from pipeline.discover_bundle import (
    discover_bundle_deals,
    select_next_non_repeating_topic,
    record_longform_episode,
)
from pipeline.script_longform import generate_longform_script_blocks, synthesize_all_longform_blocks
from pipeline.render_longform import (
    render_bookend_block_clip,
    render_item_block_clip,
    concatenate_longform_clips,
    CROSSFADE_SEC,
)
from pipeline.upload_youtube import (
    build_longform_youtube_metadata,
    generate_compilation_thumbnail,
    upload_longform_to_youtube,
)
from pipeline.voice_gen import DEFAULT_VOICE


def execute_longform_pipeline(
    theme: str = "auto",
    max_price: int = 0,
    count: int = 7,
    urls_or_asins: Optional[List[str]] = None,
    style: str = "hinglish",
    voice: str = DEFAULT_VOICE,
    output_path: str = "output/longform_final.mp4",
    thumbnail_path: str = "output/thumbnail.jpg",
    upload: bool = False,
    privacy: str = "public",
    dry_run_upload: bool = False,
    min_items: int = 5,
) -> Dict[str, Any]:
    """Executes the complete 4-stage 16:9 long-form compilation pipeline."""
    temp_dir = BASE_DIR / "temp" / "longform"
    audio_dir = temp_dir / "audio"
    clips_dir = temp_dir / "clips"
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips_dir.mkdir(parents=True, exist_ok=True)

    # Resolve 30-day non-repeating topic if theme is "auto" or empty
    topic_id = "custom_topic"
    topic_query = ""
    if not theme or theme.lower() == "auto":
        chosen_topic = select_next_non_repeating_topic()
        topic_id = chosen_topic["id"]
        theme = chosen_topic["theme"].strip()
        topic_query = chosen_topic.get("query", "")
        if max_price <= 0:
            max_price = int(chosen_topic["max_price"])
        print(f"\n📅 [30-Day Non-Repeating Topic Selector] Picked '{theme}' (ID: {topic_id}, Max Price: ₹{max_price})")
    elif max_price <= 0:
        max_price = 499

    # ------------------------------------------------------------------
    # STAGE 1: Multi-Product Discovery & Input (7 Gadgets)
    # ------------------------------------------------------------------
    print("\n[Stage 1/4] Discovering & Scraping Gallery Assets for Compilation Bundle...")
    items = discover_bundle_deals(
        theme=theme,
        max_price=max_price,
        count=count,
        urls_or_asins=urls_or_asins,
        base_dir=BASE_DIR,
        query=topic_query,
    )
    required = min(min_items, count)
    if len(items) < required:
        # A "Top 1" or "Top 2" video with off-topic fillers hurts the channel more than a skipped day.
        msg = (f"Only {len(items)} on-topic items with live-checked prices were found for '{theme}' "
               f"(need {required}), so no long-form video was made today.")
        print(f"\n⏭️ {msg}")
        if os.getenv("GITHUB_ACTIONS"):
            print(f"::warning::{msg} If Amazon is blocking the runner, add the Creators API secrets once Amazon approves access.")
        if topic_id != "custom_topic":
            record_longform_episode(topic_id=topic_id, theme=theme, max_price=max_price, items=[], skipped=True)
        return {"skipped": True, "theme": theme, "found": len(items)}

    # ------------------------------------------------------------------
    # STAGE 2: 9-Block Script Generation & Separate TTS + Widescreen Subtitles
    # ------------------------------------------------------------------
    print(f"\n[Stage 2/4] Generating 9-Block {style.title()} Compilation Script & TTS Audio...")
    script_blocks = generate_longform_script_blocks(
        items=items,
        theme=theme,
        max_price=max_price,
        language_style=style,
    )
    synthesized_blocks = synthesize_all_longform_blocks(
        script_blocks=script_blocks,
        output_dir=audio_dir,
        voice=voice,
    )

    # ------------------------------------------------------------------
    # STAGE 3: Independent 1920x1080 Segment Rendering + FFmpeg Crossfade Concat
    # ------------------------------------------------------------------
    print("\n[Stage 3/4] Rendering 9 Independent 1920x1080 (30fps) Split-Screen Clips...")
    rendered_clips: List[Path] = []
    clip_durations: List[float] = []

    for b_meta in synthesized_blocks:
        key = b_meta["key"]
        stem = b_meta["file_stem"]
        clip_out = clips_dir / f"{stem}.mp4"
        print(f"  🎞️ Rendering 1920x1080 clip [{clip_out.name}] ({b_meta['duration']:.2f}s)...")

        if key == "intro":
            render_bookend_block_clip(
                block_meta=b_meta,
                items=items,
                output_clip_path=clip_out,
                theme=theme,
                max_price=max_price,
                is_intro=True,
            )
        elif key == "outro":
            render_bookend_block_clip(
                block_meta=b_meta,
                items=items,
                output_clip_path=clip_out,
                theme=theme,
                max_price=max_price,
                is_intro=False,
            )
        elif key.startswith("item_"):
            gadget_num = int(key.split("_")[1])
            item_data = items[gadget_num - 1]
            render_item_block_clip(
                gadget_num=gadget_num,
                item=item_data,
                block_meta=b_meta,
                output_clip_path=clip_out,
            )

        rendered_clips.append(clip_out)
        clip_durations.append(float(b_meta["duration"]))

    final_video_path = (BASE_DIR / output_path).resolve()
    whoosh_sfx = BASE_DIR / "assets" / "sfx" / "whoosh.mp3"
    bg_music = BASE_DIR / "assets" / "music" / "tech_cipher.mp3"

    final_video, chapter_starts = concatenate_longform_clips(
        clip_paths=rendered_clips,
        clip_durations=clip_durations,
        output_path=final_video_path,
        crossfade_sec=CROSSFADE_SEC,
        whoosh_sfx_path=whoosh_sfx if whoosh_sfx.exists() else None,
        bg_music_path=bg_music if bg_music.exists() else None,
        music_volume=0.08,
    )

    # ------------------------------------------------------------------
    # STAGE 4: Auto-Chapters Metadata, 1280x720 Thumbnail & YouTube Upload
    # ------------------------------------------------------------------
    print("\n[Stage 4/4] Building Auto-Chapters Description & 1280x720 Thumbnail...")
    metadata = build_longform_youtube_metadata(
        items=items,
        chapter_starts=chapter_starts,
        theme=theme,
        max_price=max_price,
    )
    thumb_file = generate_compilation_thumbnail(
        items=items,
        output_path=BASE_DIR / thumbnail_path,
        headline_top=f"{len(items)} GADGETS",
        headline_bottom=f"UNDER ₹{max_price}",
    )

    print("\n" + "=" * 70)
    print("⏱️ GENERATED YOUTUBE AUTO-CHAPTERS & MULTI-LINK DESCRIPTION:")
    print("=" * 70)
    for ch_line in metadata["chapters"]:
        print(f"  {ch_line}")
    print("=" * 70)

    video_id = None
    if upload or dry_run_upload:
        video_id = upload_longform_to_youtube(
            video_path=final_video,
            thumbnail_path=thumb_file,
            metadata=metadata,
            privacy_status=privacy,
            dry_run=dry_run_upload,
        )
    else:
        print(f"\nℹ️ YouTube upload skipped (--no-upload). Final video ready at: {final_video}")
        print(f"ℹ️ Thumbnail ready at: {thumb_file}")

    if not dry_run_upload:
        record_longform_episode(
            topic_id=topic_id,
            theme=theme,
            max_price=max_price,
            items=items,
            video_id=video_id,
            video_path=str(final_video),
        )

    return {
        "video_path": final_video,
        "thumbnail_path": thumb_file,
        "metadata": metadata,
        "chapter_starts": chapter_starts,
        "video_id": video_id,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated 16:9 Long-Form 'Top 7 Gadgets' Compilation Pipeline")
    parser.add_argument("--theme", type=str, default="auto", help="Compilation theme ('auto' rotates through 32 monthly topics without repeating)")
    parser.add_argument("--max-price", type=int, default=0, help="Maximum gadget price ceiling in INR (0 uses topic's price ceiling)")
    parser.add_argument("--count", type=int, default=7, help="Number of gadgets to include (default: 7)")
    parser.add_argument("--min-items", type=int, default=5, help="Skip the day if fewer on-topic items are found (default: 5)")
    parser.add_argument("--urls", type=str, default="", help="Comma-separated list of 7 Amazon URLs or ASINs")
    parser.add_argument("--style", type=str, default="hinglish", choices=["hinglish", "english"], help="Script language style")
    parser.add_argument("--voice", type=str, default=DEFAULT_VOICE, help="Edge-TTS neural voice model")
    parser.add_argument("--output", type=str, default="output/longform_final.mp4", help="Output MP4 path")
    parser.add_argument("--thumbnail", type=str, default="output/thumbnail.jpg", help="Output 1280x720 thumbnail path")
    parser.add_argument("--upload", action="store_true", help="Upload rendered compilation to YouTube")
    parser.add_argument("--no-upload", action="store_true", help="Skip YouTube upload (render locally only)")
    parser.add_argument("--dry-run-upload", action="store_true", help="Preview YouTube metadata & chapters without uploading")
    parser.add_argument("--privacy", type=str, default="public", choices=["public", "unlisted", "private"], help="YouTube privacy status")

    args = parser.parse_args()
    url_list = [u.strip() for u in args.urls.split(",") if u.strip()] if args.urls else None
    should_upload = args.upload and not args.no_upload

    execute_longform_pipeline(
        theme=args.theme,
        max_price=args.max_price,
        count=args.count,
        urls_or_asins=url_list,
        style=args.style,
        voice=args.voice,
        output_path=args.output,
        thumbnail_path=args.thumbnail,
        upload=should_upload,
        privacy=args.privacy,
        dry_run_upload=args.dry_run_upload,
        min_items=args.min_items,
    )


if __name__ == "__main__":
    main()
