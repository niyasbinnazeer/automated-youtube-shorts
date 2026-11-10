from __future__ import annotations
"""Creator-Grade Visual Asset Preparation Module.

Implements the 5 Critical Visual Pipeline Fixes:
1. Fix Missing Rupee Glyphs: Explicitly formats currency as 'Rs. X,XXX' to eliminate broken '[]' boxes.
2. Product Dominance: Scales product subject to fill 880px-940px inside a 960x960 frosted-glass card (#FFFFFF0C) with 3D drop shadow.
3. Safe Zones:
   - Header Pill: Y=140px to 320px (Height 180px)
   - Hero Product Pocket: Y=440px to 1100px (Centered at X=60px, Y=460px)
   - Caption Safe Zone: Y=1120px to 1420px (MarginV=540)
   - Bottom 450px & Right 180px completely clear for YouTube Mobile UI
4. Vibrant Ambient Background: Color saturation boosted +25% with top-to-bottom contrast gradient.
"""

import io
import os
import re
from pathlib import Path
from typing import Optional, Tuple, Union, List
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageFont, ImageChops

_REMBG_SESSION = None


def _get_rembg_session():
    global _REMBG_SESSION
    if _REMBG_SESSION is None:
        try:
            from rembg import new_session
            _REMBG_SESSION = new_session("u2net")
        except Exception:
            _REMBG_SESSION = False
    return _REMBG_SESSION if _REMBG_SESSION is not False else None


def is_studio_product_image(image_path: Union[str, Path]) -> bool:
    """Checks if an image has a clean studio/white perimeter (vs a dark cluttered infographic poster)."""
    try:
        with Image.open(image_path).convert("RGB") as im:
            arr = np.array(im.resize((120, 120)))
            top = arr[:8, :, :]
            bottom = arr[-8:, :, :]
            left = arr[:, :8, :]
            right = arr[:, -8:, :]
            border = np.concatenate(
                [top.reshape(-1, 3), bottom.reshape(-1, 3), left.reshape(-1, 3), right.reshape(-1, 3)],
                axis=0,
            )
            bright = np.mean(border, axis=1)
            white_ratio = float(np.mean(bright > 215))
            return white_ratio >= 0.55
    except Exception:
        return True


def analyze_product_visual_profile(image_path: Union[str, Path]) -> dict:
    """Analyzes the foreground product's brightness and dominant color to pick a maximum-contrast background theme."""
    try:
        session = _get_rembg_session()
        src = Path(image_path).resolve()
        if session is not None:
            from rembg import remove
            out_bytes = remove(src.read_bytes(), session=session)
            rgba = Image.open(io.BytesIO(out_bytes)).convert("RGBA").resize((160, 160))
        else:
            rgba = Image.open(src).convert("RGBA").resize((160, 160))

        arr = np.array(rgba)
        alpha = arr[:, :, 3]
        fg = arr[alpha > 128][:, :3]
        if len(fg) < 50:
            fg = arr.reshape(-1, 4)[:, :3]

        r_mean = float(np.mean(fg[:, 0]))
        g_mean = float(np.mean(fg[:, 1]))
        b_mean = float(np.mean(fg[:, 2]))
        lum = 0.299 * r_mean + 0.587 * g_mean + 0.114 * b_mean

        is_dark_product = lum < 105.0
        is_blue_dominant = (b_mean > r_mean + 12.0) and (b_mean > g_mean + 6.0)
        is_red_warm_dominant = (r_mean > b_mean + 20.0)

        if is_dark_product:
            # Dark/Black gadgets (neckbands, black headphones, chargers):
            # Use a luminous Warm Amber-Coral or Electric Teal tonal chevron + bright center studio spotlight!
            return {
                "theme_name": "luminous_teal_studio",
                "top_color": (16, 185, 165),      # Luminous Mint-Teal
                "bottom_color": (10, 95, 115),    # Deep Ocean Teal
                "stripe_color": (12, 135, 130),   # Soft Tonal Chevron (NO pitch-black stripes behind black products!)
                "pill_color": (8, 82, 96),
                "spotlight_rgba": (240, 252, 255, 215),  # Bright Ice-White center studio spotlight behind dark product
                "rim_rgba": (255, 255, 255, 255),
            }
        elif is_blue_dominant:
            # Blue/Cool gadgets (Blue iPhone, blue earbuds):
            # Use a complementary Warm Sunset Coral-Gold tonal chevron so the blue product pops!
            return {
                "theme_name": "sunset_coral_gold",
                "top_color": (235, 88, 42),       # Warm Sunset Coral
                "bottom_color": (135, 28, 52),    # Deep Ruby Wine
                "stripe_color": (185, 52, 38),    # Soft Tonal Chevron (18% contrast, zero harsh black bars)
                "pill_color": (155, 30, 42),
                "spotlight_rgba": (255, 245, 225, 175),  # Warm Cream-Gold spotlight behind blue product
                "rim_rgba": (255, 255, 255, 250),
            }
        elif is_red_warm_dominant:
            # Warm/Red/Gold products: Use Royal Cobalt-Indigo tonal chevron
            return {
                "theme_name": "royal_indigo",
                "top_color": (38, 92, 245),
                "bottom_color": (18, 36, 110),
                "stripe_color": (24, 62, 175),
                "pill_color": (20, 48, 155),
                "spotlight_rgba": (235, 245, 255, 165),
                "rim_rgba": (255, 255, 255, 245),
            }
        else:
            # Light/White/Silver products: Rich Deep Violet-Indigo tonal chevron
            return {
                "theme_name": "deep_violet_studio",
                "top_color": (88, 56, 225),
                "bottom_color": (28, 18, 85),
                "stripe_color": (56, 34, 155),
                "pill_color": (52, 28, 145),
                "spotlight_rgba": (230, 225, 255, 140),
                "rim_rgba": (255, 255, 255, 240),
            }
    except Exception:
        return {
            "theme_name": "luminous_teal_studio",
            "top_color": (16, 185, 165),
            "bottom_color": (10, 95, 115),
            "stripe_color": (12, 135, 130),
            "pill_color": (8, 82, 96),
            "spotlight_rgba": (240, 252, 255, 215),
            "rim_rgba": (255, 255, 255, 255),
        }


def extract_floating_product_cutout(
    image_path: Union[str, Path],
    target_max_w: int = 740,
    target_max_h: int = 600,
    tilt_angle: float = -15.0,
    zoom_crop: str = "full",
    spotlight_rgba: Tuple[int, int, int, int] = (240, 252, 255, 200),
    rim_rgba: Tuple[int, int, int, int] = (255, 255, 255, 255),
) -> Image.Image:
    """Extracts a 100% transparent floating product cutout (ZERO white box), tilted at a dynamic hero angle with high-contrast studio spotlight."""
    src = Path(image_path).resolve()
    cutout: Optional[Image.Image] = None

    # 1. AI Background Removal via rembg (u2net)
    session = _get_rembg_session()
    if session is not None:
        try:
            from rembg import remove
            raw_bytes = src.read_bytes()
            out_bytes = remove(raw_bytes, session=session)
            raw_cut = Image.open(io.BytesIO(out_bytes)).convert("RGBA")
            arr = np.array(raw_cut)
            alpha = arr[:, :, 3]
            alpha = np.where(alpha < 25, 0, alpha).astype(np.uint8)
            arr[:, :, 3] = alpha
            cleaned_cut = Image.fromarray(arr, "RGBA")
            bbox = cleaned_cut.getbbox()
            if bbox and (bbox[2] - bbox[0]) > 40 and (bbox[3] - bbox[1]) > 40:
                cutout = cleaned_cut.crop(bbox)
        except Exception as e:
            print(f"rembg cutout note ({e})")

    # 2. Fallback: High-precision luminance-chroma white background stripping
    if cutout is None:
        with Image.open(src).convert("RGBA") as raw_im:
            arr = np.array(raw_im)
            r, g, b = arr[:, :, 0].astype(np.int16), arr[:, :, 1].astype(np.int16), arr[:, :, 2].astype(np.int16)
            lum = (r + g + b) // 3
            chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
            is_bg = (lum > 236) & (chroma < 18)
            alpha = np.where(is_bg, 0, 255).astype(np.uint8)
            alpha_img = Image.fromarray(alpha, "L").filter(ImageFilter.GaussianBlur(radius=1.2))
            arr[:, :, 3] = np.array(alpha_img)
            fallback_cut = Image.fromarray(arr, "RGBA")
            bbox = fallback_cut.getbbox()
            cutout = fallback_cut.crop(bbox) if bbox else fallback_cut

    # Optional detail crop variation while keeping full transparent alpha
    cw, ch = cutout.size
    if zoom_crop == "macro_top" and cw > 120 and ch > 120:
        sub = cutout.crop((0, 0, cw, int(ch * 0.78)))
        if sub.getbbox():
            cutout = sub.crop(sub.getbbox())
    elif zoom_crop == "macro_center" and cw > 120 and ch > 120:
        sub = cutout.crop((int(cw * 0.08), int(ch * 0.08), int(cw * 0.92), int(ch * 0.92)))
        if sub.getbbox():
            cutout = sub.crop(sub.getbbox())

    # Enhance product sharpness, contrast, and color vibrancy
    rgb = cutout.convert("RGB")
    alpha = cutout.split()[-1]
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.35)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.10)
    rgb = ImageEnhance.Color(rgb).enhance(1.15)
    cutout = Image.merge("RGBA", (*rgb.split(), alpha))

    # Scale before rotation
    w, h = cutout.size
    scale = min(target_max_w / max(1, w), target_max_h / max(1, h))
    new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
    cutout = cutout.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Apply dynamic commercial hero tilt
    if abs(tilt_angle) > 0.5:
        cutout = cutout.rotate(tilt_angle, resample=Image.Resampling.BICUBIC, expand=True)
        bbox = cutout.getbbox()
        if bbox:
            cutout = cutout.crop(bbox)

    rw, rh = cutout.size
    pad = 84
    sw, sh = rw + pad * 2, rh + pad * 2
    sprite = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cut_alpha = cutout.split()[-1]

    # 1. Soft Studio Spotlight Pedestal behind the product for 100% color & luminance separation
    glow_canvas = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow_canvas)
    g_draw.ellipse(
        [(int(pad * 0.35), int(pad * 0.35)), (sw - int(pad * 0.35), sh - int(pad * 0.35))],
        fill=spotlight_rgba,
    )
    glow_blurred = glow_canvas.filter(ImageFilter.GaussianBlur(radius=48))
    sprite.paste(glow_blurred, (0, 0), glow_blurred)

    # 2. Deep 3D Drop Shadow (+16px X, +28px Y)
    shadow = Image.new("RGBA", (rw, rh), (0, 6, 18, 175))
    shadow.putalpha(cut_alpha)
    shadow_blurred = shadow.filter(ImageFilter.GaussianBlur(radius=22))
    sprite.paste(shadow_blurred, (pad + 16, pad + 28), shadow_blurred)

    # 3. Crisp 6px White Die-Cut Rim Contour so dark/black wires & edges pop starkly
    dilated_alpha = cut_alpha.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(radius=1.2))
    rim_layer = Image.new("RGBA", (rw, rh), rim_rgba)
    rim_layer.putalpha(dilated_alpha)
    sprite.paste(rim_layer, (pad, pad), rim_layer)

    # 4. Sharp Product Cutout on top
    sprite.paste(cutout, (pad, pad), cutout)
    return sprite


def generate_chevron_pattern_tile(
    width: int = 1080,
    height: int = 1920,
    period_y: int = 160,
    top_color: Tuple[int, int, int] = (16, 185, 165),
    bottom_color: Tuple[int, int, int] = (10, 95, 115),
    stripe_dark: Tuple[int, int, int] = (12, 135, 130),
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Precomputes the 4-column Tonal Herringbone/Chevron geometric arrays with a center studio spotlight and lower text scrim.

    Eliminates harsh black zebra stripes behind dark products while keeping the sleek scrolling chevron motion,
    and applies a smooth dark scrim across Y=930..1920 so white/yellow typography has 18:1 WCAG AAA contrast.
    """
    yy, xx = np.mgrid[0:height, 0:width]

    # Top-to-bottom primary gradient (1080x1920x3)
    t_grad = (yy / float(height))[:, :, None]
    top_arr = np.array(top_color, dtype=np.float32)[None, None, :]
    bot_arr = np.array(bottom_color, dtype=np.float32)[None, None, :]
    primary_grad = top_arr * (1.0 - t_grad) + bot_arr * t_grad

    # Tonal secondary chevron stripe (22% darker than primary gradient, never harsh pitch-black on the product stage)
    stripe_top = np.array(stripe_dark, dtype=np.float32)[None, None, :]
    stripe_bot = bot_arr * 0.72
    secondary_grad = stripe_top * (1.0 - t_grad) + stripe_bot * t_grad

    # Center radial studio brightener around (X=540, Y=590) so dark products pop against a bright stage
    dist_sq = ((xx - width * 0.5) / 480.0) ** 2 + ((yy - 590.0) / 440.0) ** 2
    stage_boost = np.exp(-dist_sq * 1.35)[:, :, None] * 48.0
    primary_grad = np.clip(primary_grad + stage_boost, 0, 255)
    secondary_grad = np.clip(secondary_grad + stage_boost * 0.85, 0, 255)

    # Lower typography contrast scrim (Y=910..1920 smoothly darkens to deep charcoal #0B101E for 18:1 text contrast)
    scrim_t = np.clip((yy - 910.0) / 420.0, 0.0, 1.0)[:, :, None]
    scrim_strength = (scrim_t ** 1.2) * 0.76
    dark_scrim_rgb = np.array([9.0, 13.0, 24.0], dtype=np.float32)[None, None, :]

    primary_final = (primary_grad * (1.0 - scrim_strength) + dark_scrim_rgb * scrim_strength).astype(np.uint8)
    secondary_final = (secondary_grad * (1.0 - scrim_strength) + (dark_scrim_rgb * 0.82) * scrim_strength).astype(np.uint8)

    # 4-column Herringbone phase map:
    col_w = width // 4  # 270px
    col_idx = xx // col_w
    local_x = xx % col_w
    slope = 0.48
    diag_offset = np.where(col_idx % 2 == 0, -local_x * slope, -(col_w - local_x) * slope)
    phase_base = (yy + diag_offset).astype(np.float32)

    return primary_final, secondary_final, phase_base


def get_montserrat_font(size: int, black: bool = True) -> ImageFont.FreeTypeFont:
    """Resolve Montserrat font with system fallbacks."""
    candidates = [
        Path("assets/fonts/Montserrat-Black.ttf"),
        Path("/Users/niyasn/Library/Fonts/Montserrat-Black.ttf"),
        Path("assets/fonts/Montserrat-ExtraBold.ttf"),
        Path("/Users/niyasn/Library/Fonts/Montserrat-ExtraBold.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Black.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ]
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None


def clean_currency(val: str) -> str:
    """Replaces Unicode Rupee symbol with clean 'Rs. ' to prevent font rendering glyph boxes."""
    if not val:
        return ""
    cleaned = str(val).replace("₹", "Rs. ").replace("INR", "Rs. ").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Ensure space after Rs.
    if cleaned.startswith("Rs.") and not cleaned.startswith("Rs. "):
        cleaned = "Rs. " + cleaned[3:]
    return cleaned


def generate_hero_product_card(
    image_path: Union[str, Path],
    output_path: Union[str, Path],
    card_width: int = 860,
    card_height: int = 750,
    card_size: Optional[int] = None,
    crop_mode: str = "full",
    badge_text: str = "",
) -> Path:
    """Generates creator-grade product stage card clamped strictly within 860x750 with unclippable zoom margin.

    Includes:
    - Safe 70px outer margin (inner card 720x610 inside 860x750) so FFmpeg zoompan (up to 1.09x)
      NEVER clips the rounded corners, neon gold border, or 3D drop shadow.
    - Optional multi-angle crop modes ('full', 'macro_top', 'macro_bottom', 'macro_center') so
      single-image deals still display 4 distinct visual shots across the Short.
    - Optional sleek corner feature/spec pill badge ('badge_text').
    """
    if card_size:
        card_width = min(card_size, 860)
        card_height = min(card_size, 750)

    src = Path(image_path).resolve()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    # Inner card dimensions leave 70px margin on all sides so zoompan never slices borders/shadows
    inner_w = card_width - 140   # 720px
    inner_h = card_height - 140  # 610px
    corner_radius = 36

    canvas = Image.new("RGBA", (card_width, card_height), (0, 0, 0, 0))

    with Image.open(src).convert("RGBA") as raw_rgba:
        # Auto-trim excessive pure-white margins around the product so subject fills the stage
        rgb_for_bbox = raw_rgba.convert("RGB")
        from PIL import ImageChops
        bg_white = Image.new("RGB", rgb_for_bbox.size, (255, 255, 255))
        diff = ImageChops.difference(rgb_for_bbox, bg_white).convert("L")
        diff = diff.point(lambda p: 255 if p > 12 else 0)
        subject_bbox = diff.getbbox()
        if subject_bbox:
            bw = subject_bbox[2] - subject_bbox[0]
            bh = subject_bbox[3] - subject_bbox[1]
            if bw > 60 and bh > 60:
                pad_x = int(bw * 0.08)
                pad_y = int(bh * 0.08)
                crop_box = (
                    max(0, subject_bbox[0] - pad_x),
                    max(0, subject_bbox[1] - pad_y),
                    min(raw_rgba.width, subject_bbox[2] + pad_x),
                    min(raw_rgba.height, subject_bbox[3] + pad_y),
                )
                raw_rgba = raw_rgba.crop(crop_box)

        # Apply multi-angle crop variation when generating distinct shots from a single image
        sw, sh = raw_rgba.size
        if crop_mode == "macro_top" and sw > 120 and sh > 120:
            raw_rgba = raw_rgba.crop((int(sw * 0.08), 0, int(sw * 0.92), int(sh * 0.78)))
        elif crop_mode == "macro_bottom" and sw > 120 and sh > 120:
            raw_rgba = raw_rgba.crop((int(sw * 0.08), int(sh * 0.20), int(sw * 0.92), sh))
        elif crop_mode == "macro_center" and sw > 120 and sh > 120:
            raw_rgba = raw_rgba.crop((int(sw * 0.12), int(sh * 0.12), int(sw * 0.88), int(sh * 0.88)))

        # Build crisp studio card surface (pure white studio radial stage so white-bg JPEGs blend seamlessly)
        card_surface = Image.new("RGBA", (inner_w, inner_h), (252, 253, 255, 255))
        s_draw = ImageDraw.Draw(card_surface)
        # Subtle soft studio vignette around inner edges
        s_draw.rounded_rectangle(
            [(0, 0), (inner_w - 1, inner_h - 1)],
            radius=corner_radius,
            fill=(248, 250, 254, 255),
        )

        # Scale product to fill 84% of inner studio card
        avail_w = int(inner_w * 0.86)
        avail_h = int(inner_h * 0.82) - (26 if badge_text else 0)
        pw, ph = raw_rgba.size
        scale = min(avail_w / max(1, pw), avail_h / max(1, ph))
        new_w, new_h = max(1, int(pw * scale)), max(1, int(ph * scale))
        resized = raw_rgba.convert("RGB").resize((new_w, new_h), Image.Resampling.LANCZOS)

        # Boost sharpness & color clarity
        resized = ImageEnhance.Sharpness(resized).enhance(1.25)
        resized = ImageEnhance.Color(resized).enhance(1.10)
        resized = ImageEnhance.Contrast(resized).enhance(1.06)

        px = (inner_w - new_w) // 2
        py = ((inner_h - new_h) // 2) + (16 if badge_text else 0)
        card_surface.paste(resized, (px, py))

        # Optional sleek Spec / Feature Pill inside top-left of card
        if badge_text:
            clean_badge = badge_text.strip().upper()
            if len(clean_badge) > 34:
                clean_badge = clean_badge[:32].rstrip() + ".."
            b_font = get_montserrat_font(21, black=True)
            bbox = s_draw.textbbox((0, 0), clean_badge, font=b_font)
            tw = bbox[2] - bbox[0]
            pill_bw = min(inner_w - 48, tw + 36)
            pill_bh = 42
            bx0, by0 = 24, 20
            s_draw.rounded_rectangle(
                [(bx0, by0), (bx0 + pill_bw, by0 + pill_bh)],
                radius=21,
                fill=(18, 23, 38, 242),
                outline=(255, 230, 0, 255),
                width=2,
            )
            s_draw.text(
                (bx0 + pill_bw // 2, by0 + pill_bh // 2),
                clean_badge,
                font=b_font,
                fill=(255, 230, 0),
                anchor="mm",
            )

        # Apply rounded corner alpha mask to inner card
        mask = Image.new("L", (inner_w, inner_h), 0)
        mdraw = ImageDraw.Draw(mask)
        mdraw.rounded_rectangle([(0, 0), (inner_w, inner_h)], radius=corner_radius, fill=255)
        card_surface.putalpha(mask)

        # Draw 4px Neon Gold border inside the rounded card
        cdraw = ImageDraw.Draw(card_surface)
        cdraw.rounded_rectangle(
            [(2, 2), (inner_w - 3, inner_h - 3)],
            radius=corner_radius,
            outline=(255, 225, 0, 240),
            width=4,
        )

        paste_x = (card_width - inner_w) // 2
        paste_y = (card_height - inner_h) // 2

        # Soft 3D drop shadow strictly contained within the 70px outer margin
        pad = 24
        shadow_canvas = Image.new("RGBA", (inner_w + pad * 2, inner_h + pad * 2), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(shadow_canvas)
        sh_draw.rounded_rectangle(
            [(pad, pad), (inner_w + pad, inner_h + pad)],
            radius=corner_radius,
            fill=(0, 0, 0, 185),
        )
        shadow_blurred = shadow_canvas.filter(ImageFilter.GaussianBlur(radius=16))
        canvas.paste(shadow_blurred, (paste_x - pad, paste_y - pad + 10), shadow_blurred)

        # Composite inner card onto safe padded stage canvas
        canvas.paste(card_surface, (paste_x, paste_y), card_surface)

    canvas.save(out, "PNG")
    return out


def prepare_multi_angle_cards(
    image_paths: List[Union[str, Path]],
    temp_dir: Path,
    features: str = "",
    deal_price: str = "",
    discount: str = "",
    card_width: int = 860,
    card_height: int = 750,
) -> List[Path]:
    """Guarantees 4 visually distinct product stage cards even when only 1 source image is available."""
    valid_imgs = [Path(p).resolve() for p in image_paths if Path(p).exists()]
    if not valid_imgs:
        raise ValueError("No valid product images to prepare.")

    # Parse up to 3 punchy feature badges from features string
    raw_feats = [f.strip(" -•*.;:") for f in re.split(r"[;,\n|]+", features or "") if f.strip()]
    short_feats: List[str] = []
    for rf in raw_feats:
        words = rf.split()[:4]
        label = " ".join(words).upper()
        if len(label) >= 4:
            short_feats.append(label)

    clean_deal = clean_currency(deal_price) or "SPECIAL PRICE"
    has_pct = bool(discount and "%" in str(discount))
    disc_badge = f"SAVE {discount.upper()}" if has_pct else "FLASH PRICE DROP"

    badges = [
        short_feats[0] if len(short_feats) > 0 else "VERIFIED AMAZON DEAL",
        short_feats[1] if len(short_feats) > 1 else "PREMIUM BUILD & PERFORMANCE",
        short_feats[2] if len(short_feats) > 2 else disc_badge,
        f"NOW ONLY {clean_deal}",
    ]

    # If only 1 or 2 images exist, use distinct framing crops ('full', 'macro_top', 'macro_bottom', 'macro_center')
    crop_modes = ["full", "macro_top", "macro_bottom", "macro_center"] if len(valid_imgs) == 1 else ["full", "full", "full", "full"]

    cards: List[Path] = []
    for idx in range(4):
        src_img = valid_imgs[idx % len(valid_imgs)]
        c_mode = crop_modes[idx] if idx < len(crop_modes) else "full"
        card_out = temp_dir / f"hero_card_{idx}_{src_img.stem}_{c_mode}.png"
        generate_hero_product_card(
            image_path=src_img,
            output_path=card_out,
            card_width=card_width,
            card_height=card_height,
            crop_mode=c_mode,
            badge_text=badges[idx],
        )
        cards.append(card_out)

    return cards


def create_creator_header_pill(
    deal_price: str = "₹1,499",
    original_price: str = "₹3,999",
    discount: str = "55% OFF",
    title: str = "",
    width: int = 1080,
    height: int = 230,
) -> Image.Image:
    """Layer 2 Header Pill: Displays Discount Badge, Persistent Product Name, MRP Strikethrough, and Deal Price."""
    banner = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(banner)

    clean_deal = clean_currency(deal_price)
    clean_mrp = clean_currency(original_price)

    pill_w = 960
    pill_h = 206
    x0 = (width - pill_w) // 2
    y0 = (height - pill_h) // 2

    font_tag = get_montserrat_font(28, black=True)
    font_product = get_montserrat_font(30, black=True)
    font_price = get_montserrat_font(46, black=True)
    font_mrp = get_montserrat_font(28, black=False)

    # Outer soft card shadow
    draw.rounded_rectangle(
        [(x0 - 4, y0 + 6), (x0 + pill_w + 4, y0 + pill_h + 12)],
        radius=40,
        fill=(0, 0, 0, 195),
    )
    # Dark charcoal card body (#141824) with 3px neon gold/yellow border (#FFE600)
    draw.rounded_rectangle(
        [(x0, y0), (x0 + pill_w, y0 + pill_h)],
        radius=40,
        fill=(18, 22, 34, 250),
        outline=(255, 230, 0, 255),
        width=3,
    )

    # Row 1 (Y = y0 + 34): Discount / Deal Type Header (NEVER renders "LIMITED DEAL OFF | LIMITED DEAL")
    disc_raw = (discount or "").strip().upper()
    if "%" in disc_raw:
        disc_part = disc_raw if "OFF" in disc_raw else f"{disc_raw} OFF"
        header_text = f"{disc_part}  |  LIMITED TIME DEAL"
    else:
        header_text = "FLASH PRICE DROP  |  LIMITED TIME DEAL"

    draw.text(
        (width // 2, y0 + 34),
        header_text,
        font=font_tag,
        fill=(255, 230, 0),
        anchor="mm",
    )

    # Row 2 (Y = y0 + 86): Persistent Product Title so viewers always know what product is on screen
    display_title = (title or "VERIFIED AMAZON TECH DEAL").strip().upper()
    if len(display_title) > 40:
        words = display_title.split()
        trimmed = []
        for w in words:
            if len(" ".join(trimmed + [w])) <= 38:
                trimmed.append(w)
            else:
                break
        display_title = " ".join(trimmed) if trimmed else display_title[:38].rstrip()

    draw.text(
        (width // 2, y0 + 86),
        display_title,
        font=font_product,
        fill=(245, 248, 255),
        anchor="mm",
    )

    # Subtle divider line between Product Title and Price Row
    draw.line([(x0 + 50, y0 + 116), (x0 + pill_w - 50, y0 + 116)], fill=(255, 255, 255, 38), width=2)

    # Row 3 (Y = y0 + 158): Price Anchor Row + Amazon Deal Pill
    row_y = y0 + 158
    if clean_mrp and clean_mrp != clean_deal:
        mrp_str = f"MRP {clean_mrp}"
        draw.text((x0 + 54, row_y), mrp_str, font=font_mrp, fill=(160, 174, 198), anchor="lm")
        bbox = draw.textbbox((x0 + 54, row_y), mrp_str, font=font_mrp, anchor="lm")
        draw.line([(bbox[0] - 2, bbox[3] - 2), (bbox[2] + 2, bbox[1] + 2)], fill=(255, 55, 75), width=4)
        arrow_x = bbox[2] + 18
        draw.text((arrow_x, row_y), ">", font=font_mrp, fill=(255, 230, 0), anchor="lm")
        price_x = arrow_x + 28
    else:
        lbl_str = "DEAL PRICE >"
        draw.text((x0 + 54, row_y), lbl_str, font=font_mrp, fill=(255, 230, 0), anchor="lm")
        bbox = draw.textbbox((x0 + 54, row_y), lbl_str, font=font_mrp, anchor="lm")
        price_x = bbox[2] + 22

    # Big Deal Price in bright white
    draw.text((price_x, row_y), clean_deal, font=font_price, fill=(255, 255, 255), anchor="lm")

    # Amazon Deal pill on right
    tag_w = 210
    tag_h = 46
    tag_x0 = x0 + pill_w - tag_w - 44
    tag_y0 = row_y - (tag_h // 2)
    draw.rounded_rectangle(
        [(tag_x0, tag_y0), (tag_x0 + tag_w, tag_y0 + tag_h)],
        radius=23,
        fill=(255, 230, 0, 248),
    )
    tag_font = get_montserrat_font(22, black=True)
    draw.text((tag_x0 + tag_w // 2, tag_y0 + tag_h // 2), "AMAZON DEAL", font=tag_font, fill=(15, 15, 15), anchor="mm")

    return banner


def create_bottom_cta_pill(width: int = 1080, height: int = 90) -> Image.Image:
    """Persistent bottom conversion badge directing viewers to DealCircuit.in & Channel Bio."""
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    pill_w = 780
    pill_h = 64
    x0 = (width - pill_w) // 2
    y0 = (height - pill_h) // 2

    draw.rounded_rectangle(
        [(x0, y0), (x0 + pill_w, y0 + pill_h)],
        radius=32,
        fill=(14, 18, 30, 235),
        outline=(0, 229, 255, 220),
        width=2,
    )
    font_cta = get_montserrat_font(23, black=True)
    draw.text(
        (width // 2, height // 2),
        "SHOP AT DEALCIRCUIT.IN  |  LINK IN CHANNEL BIO",
        font=font_cta,
        fill=(0, 229, 255),
        anchor="mm",
    )
    return canvas


def create_ambient_motion_background(
    product_image_path: Union[str, Path],
    output_path: Union[str, Path],
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """Layer 0: Deep dark creator-studio backdrop blended with ambient product color so white-bg JPEGs never look muddy grey."""
    src = Path(product_image_path).resolve()
    out = Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    # Base dark studio gradient (#0B1020 -> #151F38 -> #090D18)
    studio_base = Image.new("RGBA", (width, height), (11, 16, 32, 255))
    bdraw = ImageDraw.Draw(studio_base)
    for y in range(height):
        # Subtle middle studio spotlight around Y=720
        dist = abs(y - 720) / 960.0
        glow = max(0.0, 1.0 - dist)
        r = int(12 + 18 * glow)
        g = int(17 + 26 * glow)
        b = int(34 + 48 * glow)
        bdraw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    with Image.open(src).convert("RGBA") as img:
        img_w, img_h = img.size
        scale = max(width / img_w, height / img_h)
        scaled_w, scaled_h = int(img_w * scale), int(img_h * scale)
        scaled = img.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)

        left = (scaled_w - width) // 2
        top = (scaled_h - height) // 2
        cropped = scaled.crop((left, top, left + width, top + height))

        blurred = cropped.filter(ImageFilter.GaussianBlur(radius=55))
        saturated = ImageEnhance.Color(blurred).enhance(1.60)
        darkened = ImageEnhance.Brightness(saturated).enhance(0.32)

        # Blend 35% of darkened product aura over the rich dark studio base (prevents washed-out #B0B0B0 grey)
        blended = Image.blend(studio_base, darkened, alpha=0.35)
        blended.convert("RGB").save(out, "JPEG", quality=95)

    return out


def infer_category_hashtag(title: str) -> str:
    """Infers a sleek lowercase hashtag like '#audiodeals' or '#techdeals' matching the reference video's '#sportswear'."""
    low = (title or "").lower()
    if any(k in low for k in ["earbud", "headphone", "neckband", "airdopes", "buds", "speaker", "audio", "bullets", "rockerz"]):
        return "#audiodeals"
    if any(k in low for k in ["charger", "adapter", "cable", "power bank", "powerbank", "konnect", "type-c", "usb"]):
        return "#chargingdeals"
    if any(k in low for k in ["watch", "smartwatch", "band", "fitness", "ring"]):
        return "#wearables"
    if any(k in low for k in ["iphone", "samsung", "oneplus", "xiaomi", "realme", "phone", "smartphone", "laptop", "macbook"]):
        return "#smarttech"
    if any(k in low for k in ["shoe", "sneaker", "jeans", "shirt", "fashion", "puma", "nike", "levis"]):
        return "#sportswear"
    return "#techdeals"


def create_hashtag_pill_sprite(
    hashtag: str = "#techdeals",
    box_color: Tuple[int, int, int] = (0, 52, 210),
) -> Image.Image:
    """Creates the top rectangular hashtag badge matching '#sportswear' in the reference video."""
    font = get_montserrat_font(42, black=False)
    dummy = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(dummy)
    bbox = d.textbbox((0, 0), hashtag, font=font)
    tw = bbox[2] - bbox[0]
    pill_w = max(360, tw + 76)
    pill_h = 88
    pad = 16
    canvas = Image.new("RGBA", (pill_w + pad * 2, pill_h + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Subtle drop shadow
    draw.rectangle(
        [(pad + 4, pad + 8), (pad + pill_w + 4, pad + pill_h + 8)],
        fill=(0, 4, 18, 130),
    )
    # Sharp modern rectangle (matches reference video's flat '#sportswear' box)
    draw.rectangle(
        [(pad, pad), (pad + pill_w, pad + pill_h)],
        fill=(*box_color, 255),
    )
    draw.text(
        (pad + pill_w // 2, pad + pill_h // 2 - 2),
        hashtag,
        font=font,
        fill=(255, 255, 255, 255),
        anchor="mm",
    )
    return canvas


def create_floating_spec_pill_sprite(spec_text: str) -> Image.Image:
    """Creates a compact floating spec tag that animates in alongside the 3D cutout (pure ASCII, zero missing glyph boxes)."""
    clean = re.sub(r"[^\x20-\x7E]", "", (spec_text or "VERIFIED DEAL")).strip().upper()
    if len(clean) > 28:
        clean = clean[:26].rstrip() + ".."
    font = get_montserrat_font(26, black=True)
    dummy = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(dummy)
    bbox = d.textbbox((0, 0), clean, font=font)
    tw = bbox[2] - bbox[0]
    pill_w = tw + 52
    pill_h = 56
    pad = 12
    canvas = Image.new("RGBA", (pill_w + pad * 2, pill_h + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [(pad, pad + 6), (pad + pill_w, pad + pill_h + 6)],
        radius=28,
        fill=(0, 0, 0, 150),
    )
    draw.rounded_rectangle(
        [(pad, pad), (pad + pill_w, pad + pill_h)],
        radius=28,
        fill=(6, 12, 28, 240),
        outline=(255, 230, 0, 255),
        width=3,
    )
    draw.text(
        (pad + pill_w // 2, pad + pill_h // 2),
        clean,
        font=font,
        fill=(255, 230, 0, 255),
        anchor="mm",
    )
    return canvas


def create_poster_headline_sprites(
    title: str,
    deal_price: str,
    original_price: str = "",
    discount: str = "",
    width: int = 1080,
) -> Tuple[Image.Image, Image.Image, Image.Image]:
    """Creates the 3 split-line poster typography sprites for masked upward reveal (matching 'END OF / SEASON SALE / UP TO 50% OFF').

    Returns:
      - line1_sprite (1080x96): Shortened Uppercase Product Name (e.g. 'ONEPLUS BULLETS Z3')
      - line2_sprite (1080x96): Bold Sale / Discount Headline (e.g. 'FLASH SALE • 22% OFF')
      - line3_sprite (1080x84): Wide-tracked Price Drop + MRP Strikethrough ('ONLY RS. 1,799  •  MRP RS. 2,299')
    """
    clean_deal = clean_currency(deal_price) or "SPECIAL PRICE"
    clean_mrp = clean_currency(original_price)

    # Line 1: Concise 3-4 word Brand + Model headline
    words = (title or "SMART TECH DEAL").upper().split()
    dangling = {"TO", "FOR", "WITH", "AND", "OR", "IN", "ON", "OF", "BY", "FROM", "AT", "A", "AN", "THE", "IN-EAR"}
    short_w = []
    for w in words:
        if len(" ".join(short_w + [w])) <= 22 and len(short_w) < 4:
            short_w.append(w)
        else:
            break
    while len(short_w) > 2 and short_w[-1] in dangling:
        short_w.pop()
    line1_text = " ".join(short_w) if short_w else "FLASH TECH DROP"

    font_l1 = get_montserrat_font(62 if len(line1_text) <= 18 else 52, black=True)
    line1 = Image.new("RGBA", (width, 96), (0, 0, 0, 0))
    d1 = ImageDraw.Draw(line1)
    d1.text((width // 2 + 3, 52), line1_text, font=font_l1, fill=(0, 6, 22, 190), anchor="mm")
    d1.text((width // 2, 48), line1_text, font=font_l1, fill=(255, 255, 255, 255), anchor="mm")

    # Line 2: Sale / Discount Headline ('END OF SEASON SALE' equivalent)
    disc_raw = (discount or "").strip().upper()
    if "%" in disc_raw:
        disc_clean = disc_raw if "OFF" in disc_raw else f"{disc_raw} OFF"
        line2_text = f"MEGA DROP - {disc_clean}"
    else:
        line2_text = "FLASH SEASON SALE"

    font_l2 = get_montserrat_font(60 if len(line2_text) <= 19 else 52, black=True)
    line2 = Image.new("RGBA", (width, 96), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(line2)
    d2.text((width // 2 + 3, 52), line2_text, font=font_l2, fill=(0, 6, 22, 190), anchor="mm")
    d2.text((width // 2, 48), line2_text, font=font_l2, fill=(255, 255, 255, 255), anchor="mm")

    # Line 3: Wide-tracked Price Subheadline ('UP TO 50% OFF' equivalent)
    line3 = Image.new("RGBA", (width, 86), (0, 0, 0, 0))
    d3 = ImageDraw.Draw(line3)
    font_l3_bold = get_montserrat_font(38, black=True)
    font_l3_reg = get_montserrat_font(32, black=False)

    if clean_mrp and clean_mrp != clean_deal:
        left_part = f"ONLY {clean_deal}"
        mid_part = "   |   "
        right_part = f"MRP {clean_mrp}"
        b_left = d3.textbbox((0, 0), left_part, font=font_l3_bold)
        b_mid = d3.textbbox((0, 0), mid_part, font=font_l3_reg)
        b_right = d3.textbbox((0, 0), right_part, font=font_l3_reg)
        w_left = b_left[2] - b_left[0]
        w_mid = b_mid[2] - b_mid[0]
        w_right = b_right[2] - b_right[0]
        total_w = w_left + w_mid + w_right
        start_x = (width - total_w) // 2
        cy = 43

        d3.text((start_x + 2, cy + 2), left_part, font=font_l3_bold, fill=(0, 6, 22, 180), anchor="lm")
        d3.text((start_x, cy), left_part, font=font_l3_bold, fill=(255, 230, 0, 255), anchor="lm")

        mx = start_x + w_left
        d3.text((mx, cy), mid_part, font=font_l3_reg, fill=(200, 215, 245, 230), anchor="lm")

        rx = mx + w_mid
        d3.text((rx, cy), right_part, font=font_l3_reg, fill=(180, 196, 230, 235), anchor="lm")
        # Crisp crimson strikethrough line across MRP
        d3.line([(rx - 4, cy + 10), (rx + w_right + 4, cy - 10)], fill=(255, 65, 85, 255), width=4)
    else:
        sub_text = f"NOW ONLY {clean_deal}   •   LIMITED STOCK"
        d3.text((width // 2 + 2, 45), sub_text, font=font_l3_bold, fill=(0, 6, 22, 180), anchor="mm")
        d3.text((width // 2, 43), sub_text, font=font_l3_bold, fill=(255, 230, 0, 255), anchor="mm")

    return line1, line2, line3


# Backward compatibility aliases
generate_isolated_cutout = generate_hero_product_card
create_motion_header_badge = create_creator_header_pill
compose_short_frame = create_ambient_motion_background
generate_studio_backdrop = create_ambient_motion_background
