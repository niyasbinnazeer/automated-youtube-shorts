from __future__ import annotations
"""1920x1080 Widescreen Split-Screen Compilation Renderer (`render_longform.py`).

Renders each of the 9 blocks (`00_intro` .. `08_outro`) independently at 1920x1080 (30fps)
to keep RAM usage low, then concatenates all 9 clips into `output/longform_final.mp4`
with 0.4s audio/video crossfade transitions (`xfade` + `acrossfade`), subtle `whoosh.mp3` SFX
between items, and background music (`assets/music/tech_cipher.mp3`).

Layout Specification (1920x1080):
- Background: Dark tech gradient / subtle blurred ambient loop (`#070B14` -> `#0F172A`).
- Left Zone (`x=100..900`, `y=110..810`, 800x700): Rounded product card cycling through the item's
  3–4 gallery images with smooth Ken Burns zoom & pan.
- Right Zone (`x=960..1820`):
  - Top Pill: `GADGET #1` + `Rs. {Price}` + `{Discount}` badge.
  - Clean wrapped Product Title + Rating Pill.
  - 3 Animated Spec Callouts (`spec_1`, `spec_2`, `spec_3`) that reveal sequentially.
- Bottom Center (`Y=920`): Clean widescreen ASS subtitles (`PlayResX: 1920, PlayResY: 1080`, `MarginV=160`),
  completely clear of the right-side text and left product card.
"""

import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

from pipeline.asset_prep import get_montserrat_font, clean_currency
from pipeline.video_assembler import DEFAULT_FFMPEG, get_audio_duration

WIDTH = 1920
HEIGHT = 1080
FPS = 30
CROSSFADE_SEC = 0.40


def _ease_out_cubic(u: float) -> float:
    c = max(0.0, min(1.0, u))
    return 1.0 - ((1.0 - c) ** 3)


def _wrap_text(text: str, font, max_width: int, max_lines: int = 2) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for w in words:
        cand = " ".join(cur + [w])
        bbox = dummy.textbbox((0, 0), cand, font=font)
        if (bbox[2] - bbox[0]) <= max_width or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(" ".join(cur))
    return lines[:max_lines]


def _build_ambient_tech_background_ring(
    accent_rgb: Tuple[int, int, int] = (16, 185, 129),
    product_img_path: Optional[Path] = None,
    ring_frames: int = 60,
) -> List[Image.Image]:
    """Creates a 60-frame (2.0s) looping 1920x1080 dark tech gradient + subtle blurred ambient glow loop."""
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)

    # Base deep obsidian-slate gradient (#060A12 -> #0F172A)
    tx = xx / float(WIDTH)
    ty = yy / float(HEIGHT)
    top_left = np.array([7.0, 11.0, 22.0], dtype=np.float32)
    bot_right = np.array([15.0, 23.0, 42.0], dtype=np.float32)
    base_rgb = top_left[None, None, :] * (1.0 - 0.55 * ty[:, :, None] - 0.35 * tx[:, :, None]) + bot_right[None, None, :] * (0.55 * ty[:, :, None] + 0.35 * tx[:, :, None])

    # Subtle tech grid lines (every 80px) at 4% opacity
    grid_mask = ((np.mod(xx, 80.0) < 1.2) | (np.mod(yy, 80.0) < 1.2)).astype(np.float32)[:, :, None]
    base_rgb = base_rgb + grid_mask * np.array([28.0, 42.0, 68.0], dtype=np.float32)[None, None, :]

    # Optional ambient blurred product tint on the left side
    if product_img_path and product_img_path.exists():
        try:
            with Image.open(product_img_path).convert("RGB") as pim:
                blurred = pim.resize((WIDTH // 4, HEIGHT // 4)).filter(ImageFilter.GaussianBlur(radius=28))
                blurred = ImageEnhance.Color(blurred).enhance(1.35)
                blurred_full = np.array(blurred.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR), dtype=np.float32)
                base_rgb = base_rgb * 0.86 + blurred_full * 0.14
        except Exception:
            pass

    # Bottom subtitle scrim (Y=850..1080) so bottom-center subtitles at Y=920 have 18:1 contrast
    scrim_t = np.clip((yy - 840.0) / 220.0, 0.0, 1.0)[:, :, None]
    dark_scrim = np.array([4.0, 7.0, 14.0], dtype=np.float32)[None, None, :]
    base_rgb = base_rgb * (1.0 - scrim_t * 0.82) + dark_scrim * (scrim_t * 0.82)

    accent_arr = np.array(accent_rgb, dtype=np.float32)[None, None, :]
    frames: List[Image.Image] = []
    for f in range(ring_frames):
        angle = (2.0 * math.pi * f) / float(ring_frames)
        # Orbiting soft ambient glow behind left product zone & right spec zone
        gx1 = 500.0 + math.cos(angle) * 75.0
        gy1 = 450.0 + math.sin(angle) * 55.0
        gx2 = 1400.0 + math.sin(angle) * 85.0
        gy2 = 380.0 + math.cos(angle) * 45.0

        d1 = ((xx - gx1) / 420.0) ** 2 + ((yy - gy1) / 340.0) ** 2
        d2 = ((xx - gx2) / 520.0) ** 2 + ((yy - gy2) / 380.0) ** 2
        glow = (np.exp(-d1 * 1.4) * 0.22 + np.exp(-d2 * 1.5) * 0.16)[:, :, None]

        frame_arr = np.clip(base_rgb + glow * accent_arr, 0, 255).astype(np.uint8)
        frames.append(Image.fromarray(frame_arr, "RGB"))

    return frames


def _prepare_gallery_canvas(img_path: Path, card_w: int = 800, card_h: int = 700) -> Image.Image:
    """Prepares a high-resolution studio product canvas (960x840) for smooth Ken Burns zoom/pan cropping into 800x700."""
    over_w = int(card_w * 1.22)
    over_h = int(card_h * 1.22)
    canvas = Image.new("RGB", (over_w, over_h), (255, 255, 255))

    # Subtle radial studio vignette on the white product stage
    yy, xx = np.mgrid[0:over_h, 0:over_w].astype(np.float32)
    dist = ((xx - over_w * 0.5) / (over_w * 0.55)) ** 2 + ((yy - over_h * 0.5) / (over_h * 0.55)) ** 2
    vig = np.clip(255.0 - dist * 16.0, 234.0, 255.0).astype(np.uint8)
    stage_rgb = np.stack([vig, vig, np.clip(vig + 2, 0, 255)], axis=-1)
    canvas = Image.fromarray(stage_rgb, "RGB")

    try:
        with Image.open(img_path).convert("RGBA") as im:
            # Fit product cleanly inside 82% of the overscanned canvas
            max_pw = int(card_w * 0.84)
            max_ph = int(card_h * 0.84)
            im.thumbnail((max_pw, max_ph), Image.Resampling.LANCZOS)
            px = (over_w - im.width) // 2
            py = (over_h - im.height) // 2
            canvas.paste(im, (px, py), im)
    except Exception:
        pass

    return canvas


def _crop_ken_burns_card(
    overscan_img: Image.Image,
    progress: float,
    mode: int,
    card_w: int = 800,
    card_h: int = 700,
    corner_radius: int = 36,
) -> Image.Image:
    """Crops an 800x700 rounded product card with Ken Burns zoom/pan from the overscanned studio image."""
    ow, oh = overscan_img.size
    p = max(0.0, min(1.0, progress))

    if mode % 3 == 0:
        # Smooth Zoom-In (crop shrinks from 1.18x to 1.00x centered)
        scale = 1.18 - 0.18 * p
        cw, ch = int(card_w * scale), int(card_h * scale)
        x0 = (ow - cw) // 2
        y0 = (oh - ch) // 2
    elif mode % 3 == 1:
        # Pan Left-to-Right at 1.06x
        cw, ch = int(card_w * 1.06), int(card_h * 1.06)
        max_dx = max(0, ow - cw)
        x0 = int(max_dx * p)
        y0 = (oh - ch) // 2
    else:
        # Smooth Zoom-Out (crop expands from 1.00x to 1.16x)
        scale = 1.00 + 0.16 * p
        cw, ch = int(card_w * scale), int(card_h * scale)
        x0 = (ow - cw) // 2
        y0 = (oh - ch) // 2

    cropped = overscan_img.crop((x0, y0, x0 + cw, y0 + ch)).resize((card_w, card_h), Image.Resampling.BILINEAR)

    # Apply rounded mask + crisp border frame
    rgba = cropped.convert("RGBA")
    mask = Image.new("L", (card_w, card_h), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([(0, 0), (card_w - 1, card_h - 1)], radius=corner_radius, fill=255)
    rgba.putalpha(mask)

    border_draw = ImageDraw.Draw(rgba)
    border_draw.rounded_rectangle(
        [(1, 1), (card_w - 2, card_h - 2)],
        radius=corner_radius,
        outline=(56, 189, 248, 160),
        width=4,
    )
    return rgba


def _build_right_zone_sprites(
    gadget_num: int,
    item: Dict[str, Any],
) -> Dict[str, Image.Image]:
    """Pre-renders crisp RGBA sprites for the Right Zone (x=960..1820, width=860):
    - `header_sprite`: Top pill (`GADGET #1` + `Rs. 299` + `63% OFF` + MRP strikethrough) + wrapped Product Title
    - `spec_0`, `spec_1`, `spec_2`: 3 animated glassmorphic spec callout cards
    - `cta_bar`: Bottom-right link reminder badge (`Link #1 in Description`)
    """
    zone_w = 860
    font_pill = get_montserrat_font(26, black=True)
    font_price = get_montserrat_font(36, black=True)
    font_mrp = get_montserrat_font(22, black=False)
    font_disc = get_montserrat_font(22, black=True)
    font_title = get_montserrat_font(40, black=True)
    font_spec = get_montserrat_font(25, black=False)
    font_spec_num = get_montserrat_font(24, black=True)

    deal_price = clean_currency(item.get("deal_price", "Rs. 299"))
    orig_price = clean_currency(item.get("original_price", ""))
    discount = str(item.get("discount", "FLASH DEAL")).upper()
    rating = str(item.get("rating", "4.3 ★")).replace("★", "★")
    title = str(item.get("title", f"Smart Gadget #{gadget_num}"))

    # 1. Header Sprite (860 x 310)
    header = Image.new("RGBA", (zone_w, 310), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(header)

    # Pill 1: GADGET #{num}
    g_label = f"GADGET #{gadget_num}"
    gb = hdraw.textbbox((0, 0), g_label, font=font_pill)
    gw = (gb[2] - gb[0]) + 44
    gh = 58
    hdraw.rounded_rectangle([(0, 8), (gw, 8 + gh)], radius=16, fill=(79, 70, 229, 255), outline=(129, 140, 248, 255), width=2)
    hdraw.text((22, 8 + (gh - (gb[3] - gb[1])) // 2 - gb[1]), g_label, font=font_pill, fill=(255, 255, 255, 255))

    # Pill 2: Deal Price Badge (`Rs. 299`)
    px = gw + 16
    pb = hdraw.textbbox((0, 0), deal_price, font=font_price)
    pw = (pb[2] - pb[0]) + 48
    hdraw.rounded_rectangle([(px, 4), (px + pw, 4 + 66)], radius=18, fill=(16, 185, 129, 255), outline=(110, 231, 183, 255), width=2)
    hdraw.text((px + 24, 4 + (66 - (pb[3] - pb[1])) // 2 - pb[1]), deal_price, font=font_price, fill=(6, 24, 18, 255))

    # Pill 3: Discount & Strikethrough MRP
    dx = px + pw + 16
    if discount:
        db = hdraw.textbbox((0, 0), discount, font=font_disc)
        dw = (db[2] - db[0]) + 32
        hdraw.rounded_rectangle([(dx, 12), (dx + dw, 12 + 50)], radius=14, fill=(244, 63, 94, 240))
        hdraw.text((dx + 16, 12 + (50 - (db[3] - db[1])) // 2 - db[1]), discount, font=font_disc, fill=(255, 255, 255, 255))
        dx += dw + 16

    if orig_price and orig_price != deal_price:
        mrp_text = f"MRP {orig_price}"
        mb = hdraw.textbbox((0, 0), mrp_text, font=font_mrp)
        my = 24
        hdraw.text((dx, my), mrp_text, font=font_mrp, fill=(148, 163, 184, 255))
        line_y = my + (mb[3] - mb[1]) // 2 + 4
        hdraw.line([(dx - 2, line_y), (dx + (mb[2] - mb[0]) + 4, line_y)], fill=(244, 63, 94, 230), width=3)

    # Product Title (2 crisp lines max)
    title_lines = _wrap_text(title, font_title, max_width=zone_w - 10, max_lines=2)
    ty = 96
    for line in title_lines:
        hdraw.text((2, ty + 3), line, font=font_title, fill=(0, 0, 0, 190))
        hdraw.text((0, ty), line, font=font_title, fill=(248, 250, 252, 255))
        ty += 52

    # Rating & Verified Badge sub-row
    sub_y = ty + 10
    rating_clean = re.sub(r"[^\d.]", "", rating) or "4.4"
    rb_text = f"RATED {rating_clean}/5.0   •   VERIFIED AMAZON DEAL"
    hdraw.rounded_rectangle([(0, sub_y), (465, sub_y + 42)], radius=12, fill=(30, 41, 59, 220), outline=(71, 85, 105, 180), width=1)
    # Draw crisp vector 5-point star polygon at (22, sub_y + 21)
    star_cx, star_cy = 24, sub_y + 21
    star_pts = []
    for k_pt in range(10):
        ang = -math.pi / 2 + k_pt * (math.pi / 5)
        rad = 10.0 if k_pt % 2 == 0 else 4.5
        star_pts.append((star_cx + math.cos(ang) * rad, star_cy + math.sin(ang) * rad))
    hdraw.polygon(star_pts, fill=(250, 204, 21, 255))
    hdraw.text((44, sub_y + 8), rb_text, font=font_spec_num, fill=(250, 204, 21, 255))

    # 2. Three Spec Callout Cards (860 x 102 each)
    feats = item.get("features") or [
        "High-Durability Everyday Build",
        "Plug And Play Instant Setup",
        "Top-Rated Value For Money",
    ]
    spec_sprites: List[Image.Image] = []
    accent_colors = [
        ((56, 189, 248, 255), (14, 116, 144, 90)),   # Cyan
        ((16, 185, 129, 255), (6, 95, 70, 90)),      # Emerald
        ((245, 158, 11, 255), (146, 64, 14, 90)),    # Amber
    ]

    for s_idx in range(3):
        feat_str = str(feats[s_idx] if s_idx < len(feats) else feats[-1]).strip()
        if len(feat_str) > 54:
            feat_str = feat_str[:51].rstrip() + "..."
        card = Image.new("RGBA", (zone_w, 100), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(card)
        bar_col, badge_bg = accent_colors[s_idx % 3]

        # Glassmorphic card body
        cdraw.rounded_rectangle(
            [(0, 0), (zone_w - 4, 96)],
            radius=20,
            fill=(15, 23, 42, 225),
            outline=(51, 65, 85, 210),
            width=2,
        )
        # Left neon accent bar
        cdraw.rounded_rectangle([(0, 0), (12, 96)], radius=6, fill=bar_col)

        # Spec Number Circle
        cx, cy, cr = 54, 48, 24
        cdraw.ellipse([(cx - cr, cy - cr), (cx + cr, cy + cr)], fill=badge_bg, outline=bar_col, width=2)
        num_str = f"0{s_idx + 1}"
        nb = cdraw.textbbox((0, 0), num_str, font=font_spec_num)
        cdraw.text((cx - (nb[2] - nb[0]) // 2, cy - (nb[3] - nb[1]) // 2 - nb[1]), num_str, font=font_spec_num, fill=bar_col)

        # Spec Text
        tb = cdraw.textbbox((0, 0), feat_str, font=font_spec)
        cdraw.text((98, 48 - (tb[3] - tb[1]) // 2 - tb[1]), feat_str, font=font_spec, fill=(241, 245, 249, 255))
        spec_sprites.append(card)

    # 3. Link CTA Pill (860 x 64)
    cta = Image.new("RGBA", (zone_w, 64), (0, 0, 0, 0))
    ctadraw = ImageDraw.Draw(cta)
    cta_text = f"LINK #{gadget_num} IN DESCRIPTION & PINNED COMMENT  •  DEALCIRCUIT.IN"
    ctadraw.rounded_rectangle([(0, 0), (zone_w - 4, 58)], radius=16, fill=(30, 58, 138, 210), outline=(96, 165, 250, 200), width=2)
    # Draw crisp green live indicator dot
    ctadraw.ellipse([(20, 22), (34, 36)], fill=(16, 185, 129, 255))
    cb = ctadraw.textbbox((0, 0), cta_text, font=font_mrp)
    ctadraw.text((46, 29 - (cb[3] - cb[1]) // 2 - cb[1]), cta_text, font=font_mrp, fill=(219, 234, 254, 255))

    return {
        "header": header,
        "specs": spec_sprites,
        "cta": cta,
    }


def _burn_subtitles_and_mux_audio(
    raw_video_path: Path,
    audio_path: Path,
    ass_path: Optional[Path],
    output_clip_path: Path,
    duration: float,
    ffmpeg_bin: str,
) -> Path:
    """Muxes the block's MP3 narration and burns the 1920x1080 ASS captions at Y=920."""
    fonts_dir = Path("assets/fonts").resolve()
    vf_parts = []
    if ass_path and ass_path.exists():
        escaped_ass = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
        escaped_fonts = str(fonts_dir).replace("\\", "/").replace(":", "\\:")
        vf_parts.append(f"ass='{escaped_ass}':fontsdir='{escaped_fonts}'")

    cmd = [
        ffmpeg_bin, "-y",
        "-i", str(raw_video_path),
        "-i", str(audio_path),
    ]
    if vf_parts:
        cmd.extend(["-vf", ",".join(vf_parts)])
    cmd.extend([
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ac", "2",
        "-ar", "44100",
        "-t", f"{duration:.2f}",
        str(output_clip_path),
    ])
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="ignore")[-400:]
        raise RuntimeError(f"FFmpeg block mux failed for {output_clip_path.name}: {err}")
    return output_clip_path


def render_bookend_block_clip(
    block_meta: Dict[str, Any],
    items: List[Dict[str, Any]],
    output_clip_path: Path,
    theme: str = "Useful Amazon Gadgets",
    max_price: int = 499,
    is_intro: bool = True,
    ffmpeg_bin: Optional[str] = None,
) -> Path:
    """Renders the 1920x1080 Intro or Outro clip with a showcase collage of the 7 gadgets + bold typography."""
    ffmpeg = ffmpeg_bin or DEFAULT_FFMPEG
    duration = float(block_meta["duration"])
    total_frames = max(30, int(round(duration * FPS)))
    raw_video = output_clip_path.with_name(f"raw_{output_clip_path.name}")

    bg_ring = _build_ambient_tech_background_ring(accent_rgb=(79, 70, 229) if is_intro else (16, 185, 129))

    # Build Left Zone (x=100..900, y=110..810) 2x2 Gadget Showcase Grid
    collage = Image.new("RGBA", (800, 700), (15, 23, 42, 235))
    cdraw = ImageDraw.Draw(collage)
    cdraw.rounded_rectangle([(0, 0), (799, 699)], radius=36, fill=(15, 23, 42, 235), outline=(99, 102, 241, 200), width=4)

    slots = [(28, 28, 360, 310), (412, 28, 360, 310), (28, 362, 360, 310), (412, 362, 360, 310)]
    font_tag = get_montserrat_font(20, black=True)
    for idx, (sx, sy, sw, sh) in enumerate(slots):
        item = items[idx % len(items)]
        tile = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))
        locs = item.get("local_images") or []
        if locs and Path(locs[0]).exists():
            try:
                with Image.open(locs[0]).convert("RGBA") as pim:
                    pim.thumbnail((int(sw * 0.82), int(sh * 0.82)), Image.Resampling.LANCZOS)
                    tile.paste(pim, ((sw - pim.width) // 2, (sh - pim.height) // 2), pim)
            except Exception:
                pass
        tmask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(tmask).rounded_rectangle([(0, 0), (sw - 1, sh - 1)], radius=22, fill=255)
        tile.putalpha(tmask)
        collage.paste(tile, (sx, sy), tile)

        # Price badge on each mini-card
        p_txt = f"#{idx + 1} • {clean_currency(item.get('deal_price', 'Rs. 299'))}"
        cdraw.rounded_rectangle([(sx + 12, sy + 12), (sx + 195, sy + 48)], radius=10, fill=(15, 23, 42, 230))
        cdraw.text((sx + 22, sy + 18), p_txt, font=font_tag, fill=(56, 189, 248, 255))

    # Build Right Zone (x=960..1820) Headline & Callouts
    right_panel = Image.new("RGBA", (860, 700), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(right_panel)
    font_badge = get_montserrat_font(26, black=True)
    font_big = get_montserrat_font(54, black=True)
    font_sub = get_montserrat_font(28, black=False)

    pill_txt = f"TOP {len(items)} AMAZON GADGETS" if is_intro else "WHICH GADGET WAS YOUR FAVORITE?"
    rdraw.rounded_rectangle([(0, 20), (540, 84)], radius=18, fill=(244, 63, 94, 255))
    rdraw.text((24, 35), pill_txt, font=font_badge, fill=(255, 255, 255, 255))

    headline = f"{ len(items) } COOL GADGETS\nUNDER Rs. {max_price}!" if is_intro else "ALL 7 DEAL LINKS\nIN DESCRIPTION!"
    hy = 115
    for line in headline.splitlines():
        rdraw.text((3, hy + 3), line, font=font_big, fill=(0, 0, 0, 200))
        rdraw.text((0, hy), line, font=font_big, fill=(255, 255, 255, 255))
        hy += 68

    bullets = (
        [
            "01. All 7 Products Tested & Price-Verified on Amazon",
            f"02. Massive Discounts Up To 83% OFF (Under Rs. {max_price})",
            f"03. Don't Miss Gadget #{len(items)} — Insane Value Steal!",
        ]
        if is_intro
        else [
            "01. Comment Your Favorite Gadget Number (#1 to #7)",
            "02. Direct Amazon Links & Timestamps in Description",
            "03. Subscribe to DealCircuit for Daily Price Drops!",
        ]
    )
    by = 290
    for b_txt in bullets:
        rdraw.rounded_rectangle([(0, by), (850, by + 88)], radius=18, fill=(15, 23, 42, 225), outline=(56, 189, 248, 180), width=2)
        rdraw.text((26, by + 26), b_txt, font=font_sub, fill=(241, 245, 249, 255))
        by += 108

    # Pipe frames to FFmpeg
    proc = subprocess.Popen(
        [
            ffmpeg, "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{WIDTH}x{HEIGHT}",
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            str(raw_video),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    for f_idx in range(total_frames):
        t = f_idx / float(FPS)
        frame = bg_ring[f_idx % len(bg_ring)].copy()

        # Subtle floating motion on left collage
        dy = int(math.sin(t * 2.2) * 6)
        frame.paste(collage, (100, 110 + dy), collage)

        # Slide-in right panel
        reveal_p = _ease_out_cubic(min(1.0, t / 0.55))
        rx = int(960 + (1.0 - reveal_p) * 90)
        frame.paste(right_panel, (rx, 110), right_panel)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    proc.wait()

    _burn_subtitles_and_mux_audio(
        raw_video_path=raw_video,
        audio_path=block_meta["audio_path"],
        ass_path=block_meta["ass_path"],
        output_clip_path=output_clip_path,
        duration=duration,
        ffmpeg_bin=ffmpeg,
    )
    if raw_video.exists():
        raw_video.unlink()
    return output_clip_path


def render_item_block_clip(
    gadget_num: int,
    item: Dict[str, Any],
    block_meta: Dict[str, Any],
    output_clip_path: Path,
    ffmpeg_bin: Optional[str] = None,
) -> Path:
    """Renders a single gadget segment (`01_item_1.mp4` .. `07_item_7.mp4`) at 1920x1080 (30fps):
    - Left Zone (x=100..900, y=110..810): Rounded product card cycling through 3-4 gallery images with Ken Burns zoom.
    - Right Zone (x=960..1820): Top pill (`GADGET #N` + `₹Price`) + Title + 3 animated spec callouts.
    - Bottom Center (Y=920): Widescreen ASS captions burned cleanly below both zones.
    """
    ffmpeg = ffmpeg_bin or DEFAULT_FFMPEG
    duration = float(block_meta["duration"])
    total_frames = max(30, int(round(duration * FPS)))
    raw_video = output_clip_path.with_name(f"raw_{output_clip_path.name}")

    local_imgs: List[Path] = [Path(p) for p in (item.get("local_images") or []) if Path(p).exists()]
    if not local_imgs:
        raise ValueError(f"No valid local gallery images for item #{gadget_num} ({item.get('title')})")

    accents = [
        (56, 189, 248),
        (16, 185, 129),
        (139, 92, 246),
        (245, 158, 11),
        (236, 72, 153),
        (14, 165, 233),
        (34, 197, 94),
    ]
    bg_ring = _build_ambient_tech_background_ring(
        accent_rgb=accents[(gadget_num - 1) % len(accents)],
        product_img_path=local_imgs[0],
    )

    # Pre-prepare overscanned gallery canvases (3-4 angles)
    gallery_canvases = [_prepare_gallery_canvas(p, card_w=800, card_h=700) for p in local_imgs[:4]]
    num_slides = len(gallery_canvases)
    slide_duration = duration / float(num_slides)

    # Pre-render Right Zone sprites
    right_sprites = _build_right_zone_sprites(gadget_num=gadget_num, item=item)
    header_sprite = right_sprites["header"]
    spec_sprites = right_sprites["specs"]
    cta_sprite = right_sprites["cta"]

    # Soft drop shadow behind Left Zone card (840x740)
    card_shadow = Image.new("RGBA", (848, 748), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(card_shadow)
    sdraw.rounded_rectangle([(24, 24), (824, 724)], radius=40, fill=(0, 0, 0, 170))
    card_shadow = card_shadow.filter(ImageFilter.GaussianBlur(radius=16))

    proc = subprocess.Popen(
        [
            ffmpeg, "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{WIDTH}x{HEIGHT}",
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            str(raw_video),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    for f_idx in range(total_frames):
        t = f_idx / float(FPS)
        frame = bg_ring[f_idx % len(bg_ring)].copy()

        # 1. Left Zone (x=100..900, y=110..810): Rounded Product Card cycling gallery images with Ken Burns zoom
        slide_idx = min(num_slides - 1, int(t / slide_duration))
        slide_local_t = (t - slide_idx * slide_duration) / max(0.01, slide_duration)
        kb_card = _crop_ken_burns_card(
            gallery_canvases[slide_idx],
            progress=slide_local_t,
            mode=slide_idx + gadget_num,
            card_w=800,
            card_h=700,
            corner_radius=36,
        )
        frame.paste(card_shadow, (82, 96), card_shadow)
        frame.paste(kb_card, (100, 110), kb_card)

        # 2. Right Zone (x=960..1820): Header + 3 Animated Spec Callouts + CTA
        h_prog = _ease_out_cubic(min(1.0, t / 0.45))
        hx = int(960 + (1.0 - h_prog) * 70)
        frame.paste(header_sprite, (hx, 105), header_sprite)

        # Staggered spec callout entrance (at t=1.2s, t=4.5s, t=8.0s)
        spec_triggers = [1.0, min(4.2, duration * 0.25), min(7.8, duration * 0.48)]
        for s_idx, s_sprite in enumerate(spec_sprites):
            trig = spec_triggers[s_idx]
            if t >= trig:
                sp = _ease_out_cubic(min(1.0, (t - trig) / 0.45))
                sx = int(960 + (1.0 - sp) * 90)
                sy = 395 + s_idx * 112
                frame.paste(s_sprite, (sx, sy), s_sprite)

        # Bottom-right CTA bar appears at t=2.0s (at y=745, well above Y=920 subtitles)
        if t >= 1.8:
            cp = _ease_out_cubic(min(1.0, (t - 1.8) / 0.45))
            cx = int(960 + (1.0 - cp) * 60)
            frame.paste(cta_sprite, (cx, 745), cta_sprite)

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    proc.wait()

    _burn_subtitles_and_mux_audio(
        raw_video_path=raw_video,
        audio_path=block_meta["audio_path"],
        ass_path=block_meta["ass_path"],
        output_clip_path=output_clip_path,
        duration=duration,
        ffmpeg_bin=ffmpeg,
    )
    if raw_video.exists():
        raw_video.unlink()
    return output_clip_path


def concatenate_longform_clips(
    clip_paths: List[Path],
    clip_durations: List[float],
    output_path: Path,
    crossfade_sec: float = CROSSFADE_SEC,
    whoosh_sfx_path: Optional[Path] = None,
    bg_music_path: Optional[Path] = None,
    music_volume: float = 0.08,
    ffmpeg_bin: Optional[str] = None,
) -> Tuple[Path, List[float]]:
    """Concatenates all 9 independent 1920x1080 clips into `output/longform_final.mp4`
    with 0.4s audio/video crossfade transitions (`xfade` + `acrossfade`), subtle `whoosh.mp3`
    SFX on every transition, and ambient background music.

    Returns `(final_video_path, chapter_start_seconds_list)`.
    """
    ffmpeg = ffmpeg_bin or DEFAULT_FFMPEG
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Calculate exact start timestamp of each block accounting for the 0.4s crossfade overlap
    chapter_starts: List[float] = []
    cumulative = 0.0
    for idx, dur in enumerate(clip_durations):
        chapter_starts.append(max(0.0, cumulative))
        cumulative += dur - (crossfade_sec if idx < len(clip_durations) - 1 else 0.0)
    total_duration = cumulative

    inputs: List[str] = []
    for cp in clip_paths:
        inputs.extend(["-i", str(cp.resolve())])

    n = len(clip_paths)
    filter_parts: List[str] = []

    # Chain video xfade and audio acrossfade across all 9 segments
    v_prev = "[0:v]"
    a_prev = "[0:a]"
    offset = 0.0
    for i in range(1, n):
        offset += clip_durations[i - 1] - crossfade_sec
        v_out = f"[v{i}]" if i < n - 1 else "[v_xfade]"
        a_out = f"[a{i}]" if i < n - 1 else "[a_xfade]"
        filter_parts.append(
            f"{v_prev}[{i}:v]xfade=transition=fade:duration={crossfade_sec:.2f}:offset={offset:.2f}{v_out}"
        )
        filter_parts.append(
            f"{a_prev}[{i}:a]acrossfade=d={crossfade_sec:.2f}:c1=tri:c2=tri{a_out}"
        )
        v_prev = v_out
        a_prev = a_out

    next_input_idx = n
    audio_mix_labels = ["[a_xfade]"]

    # Add subtle whoosh SFX at each transition point
    if whoosh_sfx_path and whoosh_sfx_path.exists():
        transition_offsets = chapter_starts[1:]
        whoosh_labels = []
        for w_idx, t_sec in enumerate(transition_offsets):
            inputs.extend(["-i", str(whoosh_sfx_path.resolve())])
            delay_ms = max(0, int((t_sec - 0.15) * 1000))
            lbl = f"[wh{w_idx}]"
            filter_parts.append(f"[{next_input_idx}:a]adelay={delay_ms}|{delay_ms},volume=0.28{lbl}")
            whoosh_labels.append(lbl)
            next_input_idx += 1
        if whoosh_labels:
            filter_parts.append(f"{''.join(whoosh_labels)}amix=inputs={len(whoosh_labels)}:normalize=0[a_sfx]")
            audio_mix_labels.append("[a_sfx]")

    # Add subtle background music bed
    if bg_music_path and bg_music_path.exists():
        inputs.extend(["-stream_loop", "-1", "-i", str(bg_music_path.resolve())])
        filter_parts.append(f"[{next_input_idx}:a]atrim=0:{total_duration:.2f},volume={music_volume:.2f}[a_bgm]")
        audio_mix_labels.append("[a_bgm]")
        next_input_idx += 1

    if len(audio_mix_labels) > 1:
        filter_parts.append(
            f"{''.join(audio_mix_labels)}amix=inputs={len(audio_mix_labels)}:duration=first:normalize=0[a_final]"
        )
    else:
        filter_parts.append("[a_xfade]acopy[a_final]")

    cmd = [
        ffmpeg, "-y",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[v_xfade]",
        "-map", "[a_final]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-t", f"{total_duration:.2f}",
        str(output_path),
    ]

    print(f"\n🎬 Concatenating {n} widescreen clips with {crossfade_sec}s crossfades & whoosh SFX...")
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", errors="ignore")[-600:]
        raise RuntimeError(f"FFmpeg xfade concat failed: {err}")

    print(f"✓ Final 16:9 Compilation Rendered: {output_path} ({total_duration:.1f}s)")
    return output_path, chapter_starts
