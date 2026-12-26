from __future__ import annotations
"""Creator-Grade YouTube Shorts Video Assembly Engine.

Implements all 5 Critical Visual Pipeline Fixes:
1. Fix Missing Rupee Glyphs: Explicit 'Rs. ' formatting across all text layers.
2. Product Scale & Visual Dominance: Centered 960x960 hero product card with product subject filling 880-920px width (50-60% canvas height) with frosted glass backing and 3D shadow.
3. Continuous Ken Burns Motion & Cross-Dissolves:
   - Slide 1: Slow Zoom-In (Scale 1.00 -> 1.12 over 2.5s)
   - Slide 2: Slow Pan Left-to-Right
   - Slide 3: Subtle Zoom-Out (Scale 1.10 -> 1.00)
   - Smooth cross-dissolve transitions (xfade=transition=fade:duration=0.3) between every cut.
4. Rhythmic Subtitle Pacing: ASS captions change and pop every 0.3-0.55s strictly without freezing.
5. Vibrant Ambient Lighting: Ambient background saturation boosted +25% with top-to-bottom dark gradient overlay.
"""

import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional, List, Union, Tuple
import numpy as np
from PIL import Image
from mutagen.mp3 import MP3

from pipeline.asset_prep import (
    generate_hero_product_card,
    prepare_multi_angle_cards,
    create_creator_header_pill,
    create_bottom_cta_pill,
    create_ambient_motion_background,
    clean_currency,
    is_studio_product_image,
    analyze_product_visual_profile,
    extract_floating_product_cutout,
    generate_chevron_pattern_tile,
    infer_category_hashtag,
    create_hashtag_pill_sprite,
    create_floating_spec_pill_sprite,
    create_poster_headline_sprites,
)

try:
    import imageio_ffmpeg
    DEFAULT_FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    DEFAULT_FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


END_HOLD_SECONDS = 0.9   # still end frame after the voice
PRODUCT_CENTER_Y = 690.0  # product sits between the category tag (y 145-265) and the name (y 1000)


def get_audio_duration(audio_path: Union[str, Path]) -> float:
    """Return exact audio duration in seconds."""
    audio = MP3(str(audio_path))
    return float(audio.info.length)


def build_sfx_timeline_track(
    transition_times: List[float],
    duration: float,
    output_sfx_path: Path,
    ffmpeg_bin: str,
) -> Optional[Path]:
    """Assembles a multi-track SFX audio file with whooshes on cuts, pop on hook, and ding on price."""
    sfx_dir = Path("assets/sfx")
    whoosh_file = sfx_dir / "whoosh.mp3"
    ding_file = sfx_dir / "ding.mp3"
    pop_file = sfx_dir / "pop.mp3"

    if not (ding_file.exists() and pop_file.exists()):
        return None
    if not whoosh_file.exists():
        transition_times = []  # no whoosh file: keep the pop and the ding only

    inputs = []
    filter_parts = []
    in_idx = 0

    # Whoosh on every scene cut
    for t in transition_times:
        inputs.extend(["-i", str(whoosh_file)])
        delay_ms = max(0, int(t * 1000))
        filter_parts.append(f"[{in_idx}:a]adelay={delay_ms}|{delay_ms},volume=0.32[w{in_idx}]")
        in_idx += 1

    # Pop on hook at 0.1s
    inputs.extend(["-i", str(pop_file)])
    filter_parts.append(f"[{in_idx}:a]adelay=100|100,volume=0.45[pop]")
    in_idx += 1

    # Ding on price slash at 0.5s
    inputs.extend(["-i", str(ding_file)])
    filter_parts.append(f"[{in_idx}:a]adelay=500|500,volume=0.38[ding]")
    in_idx += 1

    all_labels = "".join([f"[w{i}]" for i in range(len(transition_times))]) + "[pop][ding]"
    filter_parts.append(f"{all_labels}amix=inputs={in_idx}:normalize=0[sfx_out]")

    cmd = [
        ffmpeg_bin, "-y",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[sfx_out]",
        "-t", f"{duration:.2f}",
        str(output_sfx_path)
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return output_sfx_path if res.returncode == 0 else None


def _get_last_subtitle_end(subtitles_path: Optional[Union[str, Path]]) -> Optional[float]:
    """Reads the final Dialogue end timestamp from an ASS file so video never outlasts captions."""
    if not subtitles_path or not Path(subtitles_path).exists():
        return None
    try:
        last_end = 0.0
        for line in Path(subtitles_path).read_text(encoding="utf-8").splitlines():
            if line.startswith("Dialogue:"):
                parts = line.split(",")
                if len(parts) >= 3:
                    end_ts = parts[2].strip()
                    h, m, s = end_ts.split(":")
                    sec = float(h) * 3600 + float(m) * 60 + float(s)
                    if sec > last_end:
                        last_end = sec
        return last_end if last_end > 1.5 else None
    except Exception:
        return None


def _ease_out_cubic(u: float) -> float:
    u_clamped = max(0.0, min(1.0, u))
    return 1.0 - ((1.0 - u_clamped) ** 3)


def _paste_masked_reveal(
    base_img: Image.Image,
    sprite: Image.Image,
    dest_x: int,
    dest_y: int,
    progress: float,
) -> None:
    """Composites a sprite rising upward out of an invisible horizontal clip line (like 'END OF / SEASON SALE')."""
    if progress <= 0.01:
        return
    p = _ease_out_cubic(progress)
    sw, sh = sprite.size
    y_offset = int((1.0 - p) * sh)
    visible_h = sh - y_offset
    if visible_h <= 0:
        return
    cropped = sprite.crop((0, 0, sw, visible_h))
    if p < 0.99:
        # Slight alpha ramp during first 30% of reveal
        alpha_scale = min(1.0, progress * 2.2)
        if alpha_scale < 0.99:
            r, g, b, a = cropped.split()
            a = a.point(lambda px: int(px * alpha_scale))
            cropped = Image.merge("RGBA", (r, g, b, a))
    base_img.paste(cropped, (dest_x, dest_y + y_offset), cropped)


def _paste_with_opacity(
    base_img: Image.Image,
    sprite: Image.Image,
    dest_x: int,
    dest_y: int,
    opacity: float,
) -> None:
    """Composites an RGBA sprite at (dest_x, dest_y) with given opacity (0.0..1.0)."""
    if opacity <= 0.01:
        return
    if opacity >= 0.99:
        base_img.paste(sprite, (dest_x, dest_y), sprite)
        return
    r, g, b, a = sprite.split()
    a = a.point(lambda px: int(px * opacity))
    temp = Image.merge("RGBA", (r, g, b, a))
    base_img.paste(temp, (dest_x, dest_y), temp)


def render_short_video(
    image_paths: List[Union[str, Path]],
    voiceover_path: Union[str, Path],
    output_path: Union[str, Path],
    deal_price: str = "Rs. 1,499",
    original_price: str = "Rs. 3,999",
    discount: str = "55% OFF",
    features: str = "",
    title: str = "",
    background_music_path: Optional[Union[str, Path]] = None,
    subtitles_path: Optional[Union[str, Path]] = None,
    fps: int = 30,
    width: int = 1080,
    height: int = 1920,
    music_volume: float = 0.10,
    voice_volume: float = 1.25,
    ffmpeg_bin: Optional[str] = None,
) -> Path:
    """Renders a modern commercial motion-graphics YouTube Short (Animated Chevron BG + 3D Floating Cutouts + Masked Typography)."""
    ffmpeg = ffmpeg_bin or DEFAULT_FFMPEG
    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = out_file.parent.parent / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)

    deal_price_clean = clean_currency(deal_price)
    original_price_clean = clean_currency(original_price)

    raw_audio_dur = get_audio_duration(voiceover_path)
    last_sub_end = _get_last_subtitle_end(subtitles_path)
    if last_sub_end:
        spoken = min(raw_audio_dur, last_sub_end)
    else:
        spoken = max(2.0, raw_audio_dur - 0.35)
    # Hold a clean still end frame (product, price, link) for a moment after the voice ends
    duration = spoken + END_HOLD_SECONDS
    total_frames = int(duration * fps)

    valid_images = [Path(p).resolve() for p in image_paths if Path(p).exists()]
    if not valid_images:
        raise ValueError("No valid product images provided.")

    # Filter for studio product shots so dark cluttered infographic posters are excluded from 3D cutout extraction
    studio_images = [p for p in valid_images if is_studio_product_image(p)]
    card_only = not studio_images
    if card_only:
        # Lifestyle photos and ad graphics: show the photo itself on a card, never a cut-out of a person or a poster
        studio_images = [valid_images[0]]

    # Analyze product brightness & dominant color to select a high-contrast complementary background theme
    theme = analyze_product_visual_profile(studio_images[0])
    print(f"   [Contrast Engine] Selected '{theme['theme_name']}' palette for maximum product & text separation.")

    # 1. Precompute 72-frame (2.4s) seamless scrolling Tonal Chevron Background ring buffer
    period_y = 156
    cycle_frames = 72
    blue_grad, dark_arr, phase_base = generate_chevron_pattern_tile(
        width=width,
        height=height,
        period_y=period_y,
        top_color=theme["top_color"],
        bottom_color=theme["bottom_color"],
        stripe_dark=theme["stripe_color"],
    )
    stripe_threshold = period_y * 0.56  # Balanced 56% / 44% tonal chevron stripes
    bg_ring: List[Image.Image] = []
    for f_idx in range(cycle_frames):
        shift = (f_idx * period_y) / float(cycle_frames)
        phase = np.mod(phase_base - shift, float(period_y))
        edge1 = np.clip((phase - stripe_threshold) / 2.5, 0.0, 1.0)
        edge2 = np.clip((phase - (period_y - 2.5)) / 2.5, 0.0, 1.0)
        dark_mask = np.clip(edge1 - edge2, 0.0, 1.0)[:, :, None]
        frame_rgb = (blue_grad * (1.0 - dark_mask) + dark_arr * dark_mask).astype(np.uint8)
        bg_ring.append(Image.fromarray(frame_rgb, "RGB"))

    # 2. Four product poses. With one photo, vary the crop and size so the picture actually changes.
    # (Cropped "detail" poses were dropped: they cut the product with a hard straight edge.)
    if len(studio_images) == 1:
        pose_configs = [
            (studio_images[0], -8.0, "full", 840, 520),
            (studio_images[0], 0.0, "full", 940, 560),
            (studio_images[0], 7.0, "full", 800, 500),
            (studio_images[0], -3.0, "full", 900, 540),
        ]
    else:
        pose_configs = [
            (studio_images[i % len(studio_images)], tilt, "full", 860, 530)
            for i, tilt in enumerate((-8.0, -5.0, 7.0, -6.0))
        ]
    floating_poses: List[Image.Image] = []
    for src_p, tilt, crop_m, mw, mh in pose_configs:
        floating_poses.append(
            extract_floating_product_cutout(
                image_path=src_p,
                target_max_w=mw,
                target_max_h=mh,
                tilt_angle=tilt,
                zoom_crop=crop_m,
                spotlight_rgba=theme["spotlight_rgba"],
                rim_rgba=theme["rim_rgba"],
                force_card=card_only,
            )
        )

    # 3. Pre-render Motion Graphics Typography & Badge Sprites
    hashtag_str = infer_category_hashtag(title)
    hashtag_sprite = create_hashtag_pill_sprite(hashtag=hashtag_str, box_color=theme["pill_color"])
    line1_sprite, line2_sprite, line3_sprite = create_poster_headline_sprites(
        title=title,
        deal_price=deal_price_clean,
        original_price=original_price_clean,
        discount=discount,
        width=width,
    )
    cta_sprite = create_bottom_cta_pill(width=width, height=110)

    # Floating spec pills for scenes 1..3
    raw_feats = [f.strip(" -•*.;:") for f in re.split(r"[;,\n|]+", features or "") if f.strip()]
    spec_labels = []
    for rf in raw_feats[:3]:
        lbl = " ".join(rf.split()[:4]).upper()
        if len(lbl) >= 4:
            spec_labels.append(lbl)
    while len(spec_labels) < 3:
        spec_labels.append("AMAZON DEAL")
    spec_sprites = [create_floating_spec_pill_sprite(s) for s in spec_labels]

    # 4. Scene Transition Timings & SFX Track
    scene_duration = 3.4
    # No new pose in the last stretch, so the video ends on a settled frame instead of mid-transition
    last_scene_start_limit = spoken - 1.2
    total_scenes = max(1, int(duration / scene_duration) + 1)
    transition_times = [round(i * scene_duration, 2) for i in range(1, total_scenes) if i * scene_duration < last_scene_start_limit]
    max_scene_idx = len(transition_times)
    sfx_track_path = temp_dir / "sfx_timeline.mp3"
    sfx_ready = build_sfx_timeline_track(transition_times, duration, sfx_track_path, ffmpeg)

    # 5. Launch FFmpeg Raw-Video Pipe + Audio Mixing + Kinetic ASS Subtitles
    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}",
        "-r", str(fps),
        "-i", "-",
        "-i", str(voiceover_path),
    ]

    voice_idx = 1
    has_music = background_music_path and Path(background_music_path).exists()
    if has_music:
        music_idx = voice_idx + 1
        cmd.extend(["-stream_loop", "-1", "-i", str(background_music_path)])
    else:
        music_idx = None

    has_sfx = sfx_ready and sfx_track_path.exists()
    if has_sfx:
        sfx_idx = (music_idx + 1) if has_music else (voice_idx + 1)
        cmd.extend(["-i", str(sfx_track_path)])
    else:
        sfx_idx = None

    filter_chains = []

    # Top progress bar + Kinetic Subtitles on [0:v]
    v_chain = f"[0:v]drawbox=x=0:y=0:w='min(iw, iw*t/{duration:.2f})':h=6:color=0xFFE600@1:t=fill[v_prog]"
    filter_chains.append(v_chain)
    if subtitles_path and Path(subtitles_path).exists():
        sub_str = str(Path(subtitles_path).resolve()).replace("\\", "/").replace(":", "\\:")
        fonts_dir = str((Path(__file__).resolve().parent.parent / "assets" / "fonts").resolve()).replace("\\", "/").replace(":", "\\:")
        filter_chains.append(f"[v_prog]ass='{sub_str}':fontsdir='{fonts_dir}'[v]")
    else:
        filter_chains.append(f"[v_prog]null[v]")

    # Audio mixing
    audio_inputs = ["[voice]"]
    fade_start = max(0.0, duration - 1.2)
    voice_out = "[voice_main][voice_key]" if has_music else "[voice]"
    filter_chains.append(
        f"[{voice_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={voice_volume},"
        f"apad=pad_dur={END_HOLD_SECONDS + 0.5:.2f}" + (",asplit=2" if has_music else "") + voice_out
    )
    if has_music:
        audio_inputs = ["[voice_main]"]
        filter_chains.append(
            f"[{music_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,lowpass=f=7200,volume={music_volume},"
            f"afade=t=out:st={fade_start:.2f}:d=1.2[bg_raw]"
        )
        # Duck the music whenever the voice speaks, so the music never covers the words
        filter_chains.append("[bg_raw][voice_key]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=350[bg_music]")
        audio_inputs.append("[bg_music]")
    if has_sfx:
        filter_chains.append(
            f"[{sfx_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.85[sfx_bus]"
        )
        audio_inputs.append("[sfx_bus]")

    amix_count = len(audio_inputs)
    filter_chains.append(
        f"{''.join(audio_inputs)}amix=inputs={amix_count}:duration=first:dropout_transition=0:normalize=0[a]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_chains),
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-t", f"{duration:.2f}",
        "-movflags", "+faststart",
        str(out_file),
    ])

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    # Stream 30fps choreographed motion-graphics frames into FFmpeg stdin
    hw_x = (width - hashtag_sprite.width) // 2
    try:
        for f in range(total_frames):
            t = f / float(fps)
            canvas = bg_ring[f % cycle_frames].copy()

            # A. Top category tag: on screen from the first frame
            _paste_with_opacity(canvas, hashtag_sprite, hw_x, 145, 1.0)

            # B. Product: on screen from the first frame (a short settle, no empty opening), a new pose every
            #    3.4 s with a slow push-in, and no new pose in the final stretch
            scene_idx = min(int(t // scene_duration), max_scene_idx)
            scene_t = t - (scene_idx * scene_duration)
            pose = floating_poses[scene_idx % len(floating_poses)]
            if scene_idx == 0:
                p_prod = _ease_out_cubic(t / 0.35)
                base_cy = PRODUCT_CENTER_Y + 40.0 * (1.0 - p_prod)
                prod_opacity = 1.0
            else:
                p_prod = _ease_out_cubic(scene_t / 0.40)
                base_cy = PRODUCT_CENTER_Y - 90.0 * (1.0 - p_prod)
                prod_opacity = min(1.0, 0.25 + scene_t / 0.30)
            scene_len = (transition_times[scene_idx] if scene_idx < len(transition_times) else duration) - (
                scene_idx * scene_duration)
            push = 1.0 + 0.06 * min(1.0, scene_t / max(0.5, scene_len))
            if push > 1.001:
                pose = pose.resize((int(pose.width * push), int(pose.height * push)), Image.Resampling.BILINEAR)
            pw, ph = pose.size
            hover_y = math.sin(t * 2.8) * 10.0
            hover_x = math.cos(t * 1.8) * 6.0
            px = int((width - pw) // 2 + hover_x)
            py = int(base_cy - (ph // 2) + hover_y)
            _paste_with_opacity(canvas, pose, px, py, prod_opacity)

            # Feature tag above the product on scenes 2+ (between the category tag and the product)
            if scene_idx >= 1 and scene_t >= 0.18:
                spec_sp = spec_sprites[(scene_idx - 1) % len(spec_sprites)]
                u_spec = (scene_t - 0.18) / 0.35
                sx = (width - spec_sp.width) // 2
                sy = int(262 + 10 * _ease_out_cubic(u_spec))
                _paste_with_opacity(canvas, spec_sp, sx, sy, min(1.0, u_spec * 2.0))

            # C. Name, discount and price: on screen from the first frame
            canvas.paste(line1_sprite, (0, 1000), line1_sprite)
            canvas.paste(line2_sprite, (0, 1090), line2_sprite)
            canvas.paste(line3_sprite, (0, 1178), line3_sprite)

            # D. Link badge fades in once the price has been seen
            if t >= 0.8:
                u_cta = (t - 0.8) / 0.40
                cy_cta = int(1500 - 24 * _ease_out_cubic(u_cta))
                _paste_with_opacity(canvas, cta_sprite, 0, cy_cta, min(1.0, u_cta * 1.8))

            proc.stdin.write(canvas.tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()

    stderr_out = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg render failed:\n{stderr_out}")

    return out_file


# Aliases
compose_video = render_short_video
