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

import os
import re
from pathlib import Path
from typing import Optional, Tuple, Union, List
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageFont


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
    dangling_upper = {"TO", "FOR", "WITH", "AND", "OR", "IN", "ON", "OF", "BY", "FROM", "AT", "A", "AN", "THE", "IN-EAR"}
    if len(display_title) > 46:
        words = display_title.split()
        trimmed = []
        for w in words:
            if len(" ".join(trimmed + [w])) <= 46:
                trimmed.append(w)
            else:
                break
        while len(trimmed) > 2 and trimmed[-1].strip(" -:,|") in dangling_upper:
            trimmed.pop()
        display_title = " ".join(trimmed) if trimmed else display_title[:46].rstrip()
    else:
        words = display_title.split()
        while len(words) > 2 and words[-1].strip(" -:,|") in dangling_upper:
            words.pop()
        display_title = " ".join(words)

    if len(display_title) > 36:
        font_product = get_montserrat_font(26, black=True)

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
        "SHOP AT DEALCIRCUIT.IN  •  LINK IN CHANNEL BIO",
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


# Backward compatibility aliases
generate_isolated_cutout = generate_hero_product_card
create_motion_header_badge = create_creator_header_pill
compose_short_frame = create_ambient_motion_background
generate_studio_backdrop = create_ambient_motion_background
