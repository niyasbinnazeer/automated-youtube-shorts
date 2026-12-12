from __future__ import annotations
"""Structured 9-Block Long-Form Compilation Script & Audio Engine (`script_longform.py`).

1. Prompts Gemini to generate a cohesive Hinglish or English script divided into 9 JSON blocks:
   - `intro`: ~15-second hook teasing the 7 gadgets and highlighting the best item at the end.
   - `item_1` through `item_7`: ~30-34 seconds each covering what the gadget is, 3 practical use cases/specs, and why it's worth the price.
   - `outro`: ~15-second wrap-up asking viewers to comment their favorite number and check the description links.
2. Generates separate TTS audio files (`00_intro.mp3` ... `08_outro.mp3`) and aligns widescreen ASS subtitles (`PlayResX: 1920, PlayResY: 1080`, centered at `Y=920`) for each block.
"""

import asyncio
import json
import os
import re
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import edge_tts
from mutagen.mp3 import MP3
from dotenv import load_dotenv

from pipeline.voice_gen import prepare_natural_text, DEFAULT_VOICE
from pipeline.subtitle_gen import parse_srt_entries, format_ass_time

load_dotenv()

LONGFORM_PROMPT_TEMPLATE = """You are the lead scriptwriter for a massive Indian tech YouTube channel (like Beebom, TechBurner, Trakin Tech).
Write a high-retention, cohesive {language_style} long-form compilation script for a "Top {count} {theme_phrase}" video.

Here are the {count} products in exact order:
{products_json}

Return ONLY a valid JSON object with EXACTLY these keys:
- "intro": A ~15-second (40 to 48 words) high-energy hook teasing the {count} cool gadgets ({theme_phrase}) and telling viewers not to miss Gadget #{count} at the end because it is an absolute steal.
- "item_1" through "item_{count}": Each ~32 seconds (78 to 90 words) covering:
  (a) What the gadget is and the everyday problem it solves,
  (b) Its 3 practical use cases and standout specs,
  (c) Its current deal price on Amazon (and the MRP and discount only if they are given), and a reminder that its direct link is in the description.
- "outro": A ~15-second (38 to 46 words) wrap-up asking viewers to comment which gadget number was their favorite, check all direct Amazon deal links in the description and pinned comment, and subscribe to DealCircuit for daily price drops.

CRITICAL RULES:
1. Write all prices with "Rs. " before the number (e.g. "Rs. 299").
2. Write percentages with "%" attached (e.g. "78% off").
3. Plain spoken narration text inside each JSON string value—NO stage directions, NO brackets, NO markdown, NO emojis inside the spoken strings.
4. Output ONLY raw valid JSON (no ```json fences).
5. Use ONLY the prices, discounts, ratings and features given above. If a field is empty, do not mention it and never invent a number, rating, spec or claim (do not say a product was tested).
"""


def _theme_phrase(theme: str, max_price: int) -> str:
    """'Pocket Tech Gadgets Under Rs. 299' stays as is; other themes get ' Under Rs. N' added once."""
    theme = " ".join(str(theme).split())
    return theme if "under" in theme.lower() else f"{theme} Under Rs. {max_price}"


def _clean_spoken_price(price_str: str) -> str:
    clean = str(price_str or "").replace("₹", "Rs. ").replace("Rs.", "Rs. ").strip()
    clean = " ".join(clean.split())
    if clean and clean[0].isdigit():
        clean = f"Rs. {clean}"
    return clean


def _build_fallback_9_blocks(
    items: List[Dict[str, Any]],
    theme: str = "Useful Amazon Gadgets",
    max_price: int = 499,
    style: str = "hinglish",
) -> Dict[str, str]:
    """Generates rich, creator-grade 9-block narration (~30-34s per item, ~15s intro/outro) when Gemini is unavailable."""
    count = len(items)
    phrase = _theme_phrase(theme, max_price)
    last_item = items[-1] if items else {"title": "our final mystery gadget", "discount": "80% OFF"}
    last_title = last_item.get("title", "our final gadget")

    if style.lower() == "hinglish":
        intro = (
            f"Stop wasting money on overpriced tech! Today we have picked the Top {count} {phrase} "
            f"that are actually super useful in daily life. Every gadget on this list is at a good price on Amazon right now, "
            f"and wait until you see Gadget number {count}, the {last_title}, because it is an absolute loot steal!"
        )
    else:
        intro = (
            f"Stop overpaying for everyday tech! In this video, we are counting down the Top {count} {phrase} "
            f"that will genuinely upgrade your daily setup. Every gadget here is at a good price on Amazon right now, "
            f"and make sure you stick around for Gadget number {count}, the {last_title}, because that deal is unbeatable!"
        )

    blocks: Dict[str, str] = {"intro": intro}

    transitions = [
        "Kicking off our list at number 1",
        "Moving on to number 2",
        "Coming in at number 3",
        "At number 4 on our list",
        "Next up at number 5",
        "Sliding in at number 6",
        "And finally, taking the top spot at number 7",
    ]

    for idx, item in enumerate(items, 1):
        title = item.get("title", f"Smart Gadget {idx}")
        deal_p = _clean_spoken_price(item.get("deal_price", ""))
        orig_p = _clean_spoken_price(item.get("original_price", ""))
        disc = str(item.get("discount") or "")
        disc = disc.lower() if "%" in disc else ""
        rating_num = re.sub(r"[^\d.]", "", str(item.get("rating") or ""))
        feats = [str(f) for f in (item.get("features") or []) if str(f).strip()]
        opener = transitions[(idx - 1) % len(transitions)]

        # Only real facts: each sentence appears only when the data behind it exists
        if feats:
            feat_sentence = "It gives you " + (", ".join(feats[:-1]) + " and " + feats[-1] if len(feats) > 1 else feats[0]) + ". "
        else:
            feat_sentence = ""
        rating_sentence = f"Buyers on Amazon rate it {rating_num} out of 5. " if rating_num else ""
        if orig_p and deal_p and disc:
            price_sentence = f"It usually sells for {orig_p}, and right now it is {deal_p}, which is {disc}. "
        elif orig_p and deal_p:
            price_sentence = f"It usually sells for {orig_p}, and right now it is {deal_p}. "
        elif deal_p:
            price_sentence = f"Right now it is {deal_p} on Amazon. "
        else:
            price_sentence = ""

        if style.lower() == "hinglish":
            block_text = (
                f"{opener}, we have the {title}. If you want something practical for your daily routine, this one is worth a look. "
                f"{feat_sentence}{rating_sentence}{price_sentence}"
                f"Check the direct link for number {idx} in the description below!"
            )
        else:
            block_text = (
                f"{opener}, we have the {title}. Whether you are upgrading your desk setup or looking for a reliable daily driver, "
                f"this one is worth a look. {feat_sentence}{rating_sentence}{price_sentence}"
                f"You can grab gadget number {idx} directly from the chapter link in the description!"
            )
        blocks[f"item_{idx}"] = block_text

    outro = (
        f"Those were the Top {count} {phrase}! Which gadget number was your favorite from today's list, "
        f"number 1 or number {count}? Drop your pick in the comments below! All {count} direct Amazon deal links with timestamps "
        f"are waiting for you in the description box, and don't forget to subscribe to DealCircuit for more crazy tech deals!"
    )
    blocks["outro"] = outro
    return blocks


def generate_longform_script_blocks(
    items: List[Dict[str, Any]],
    theme: str = "Useful Amazon Gadgets",
    max_price: int = 499,
    language_style: str = "hinglish",
    api_key: Optional[str] = None,
) -> Dict[str, str]:
    """Generates the 9 structured script blocks (`intro`, `item_1`..`item_7`, `outro`)."""
    key = api_key or os.getenv("GEMINI_API_KEY")
    count = len(items)
    fallback_blocks = _build_fallback_9_blocks(items, theme=theme, max_price=max_price, style=language_style)

    if key and key.strip() and key != "your_gemini_api_key_here":
        try:
            from google import genai
            client = genai.Client(api_key=key)
            summary_list = []
            for idx, it in enumerate(items, 1):
                summary_list.append({
                    "number": idx,
                    "title": it.get("title"),
                    "deal_price": _clean_spoken_price(it.get("deal_price", "")),
                    "original_price": _clean_spoken_price(it.get("original_price", "")),
                    "discount": it.get("discount", ""),
                    "rating": it.get("rating", ""),
                    "features": it.get("features", []),
                })
            lang_desc = (
                "natural Indian YouTube Hinglish-English mix (primarily crisp English with natural Indian tech creator energy, written in Latin script)"
                if language_style.lower() == "hinglish"
                else "crisp, energetic Indian English"
            )
            prompt = LONGFORM_PROMPT_TEMPLATE.format(
                language_style=lang_desc,
                count=count,
                theme_phrase=_theme_phrase(theme, max_price),
                products_json=json.dumps(summary_list, indent=2, ensure_ascii=False),
            )
            model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
            response = client.models.generate_content(model=model_name, contents=prompt)
            raw_text = response.text if hasattr(response, "text") and response.text else ""
            raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text.strip())
            raw_text = re.sub(r"\s*```$", "", raw_text.strip())
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict) and "intro" in parsed and "outro" in parsed:
                merged: Dict[str, str] = {}
                merged["intro"] = str(parsed.get("intro") or fallback_blocks["intro"]).strip()
                for idx in range(1, count + 1):
                    k = f"item_{idx}"
                    val = str(parsed.get(k) or fallback_blocks[k]).strip()
                    # Ensure item block is substantial (~25-35s)
                    if len(val.split()) < 55:
                        val = fallback_blocks[k]
                    merged[k] = val
                merged["outro"] = str(parsed.get("outro") or fallback_blocks["outro"]).strip()
                print("✓ Generated 9-block compilation script via Gemini API.")
                return merged
        except Exception as e:
            print(f"   [Gemini Longform Script Note] Using structured creator template ({e}).")

    print("✓ Generated 9-block compilation script using high-retention creator template.")
    return fallback_blocks


def generate_widescreen_ass_subtitles(
    srt_content: str,
    output_path: Path,
    font_name: str = "Montserrat Black",
    font_size: int = 46,
    play_res_x: int = 1920,
    play_res_y: int = 1080,
    target_y: int = 920,
) -> Path:
    """Generates 1920x1080 widescreen ASS subtitles anchored at bottom-center Y=920 (MarginV = 1080 - 920 = 160)."""
    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    words = parse_srt_entries(srt_content)
    if not words:
        out_file.write_text("[Script Info]\nScriptType: v4.00+\n", encoding="utf-8")
        return out_file

    margin_v = max(80, play_res_y - target_y)
    header = f"""[Script Info]
Title: Widescreen 16:9 Compilation Captions
ScriptType: v4.00+
WrapStyle: 0
PlayResX: {play_res_x}
PlayResY: {play_res_y}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: WideDefault,{font_name},{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,4,2,2,120,120,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events: List[str] = []
    max_chunk_words = 5
    max_chunk_chars = 36
    i = 0
    n = len(words)

    while i < n:
        chunk = [words[i]]
        char_len = len(words[i][2])
        k = i + 1
        while k < n and len(chunk) < max_chunk_words:
            prev_end = chunk[-1][1]
            prev_word = chunk[-1][2]
            next_start, _, next_word = words[k]
            if (next_start - prev_end) >= 0.18:
                break
            if prev_word.endswith((".", "!", "?", ",")):
                break
            if char_len + 1 + len(next_word) > max_chunk_chars and len(chunk) >= 2:
                break
            chunk.append(words[k])
            char_len += 1 + len(next_word)
            k += 1

        chunk_words = [c[2] for c in chunk]
        for active_idx in range(len(chunk)):
            w_start, w_end, _ = chunk[active_idx]
            event_start = w_start
            if active_idx + 1 < len(chunk):
                event_end = chunk[active_idx + 1][0]
            else:
                if k < n:
                    event_end = min(w_end + 0.25, words[k][0])
                else:
                    event_end = w_end + 0.35
            if event_end <= event_start:
                event_end = event_start + 0.20

            ass_start = format_ass_time(event_start)
            ass_end = format_ass_time(event_end)

            styled_words = []
            for j, w in enumerate(chunk_words):
                if j == active_idx:
                    styled_words.append(r"{\c&H0000FFFF&\fscx106\fscy106}" + w + r"{\r}")
                else:
                    styled_words.append(r"{\c&H00FFFFFF&\fscx100\fscy100}" + w)

            line_text = " ".join(styled_words)
            events.append(f"Dialogue: 0,{ass_start},{ass_end},WideDefault,,0,0,0,,{line_text}")

        i = k

    out_file.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_file


async def _synthesize_block_audio_and_subs(
    text: str,
    audio_path: Path,
    ass_path: Path,
    voice: str = DEFAULT_VOICE,
    rate: str = "+12%",
) -> Tuple[Path, Path, float]:
    """Synthesizes a single block's MP3 audio and 1920x1080 ASS subtitle file."""
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    clean_payload = prepare_natural_text(text)

    communicate = edge_tts.Communicate(
        text=clean_payload,
        voice=voice,
        rate=rate,
        pitch="+0Hz",
        boundary="WordBoundary",
    )
    submaker = edge_tts.SubMaker()

    with open(audio_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)

    audio_info = MP3(str(audio_path))
    raw_duration = float(audio_info.info.length)
    srt_data = submaker.get_srt()
    parsed_words = parse_srt_entries(srt_data)

    if parsed_words:
        speech_end = parsed_words[-1][1] + 0.30
        duration = min(raw_duration, max(2.5, speech_end))
    else:
        duration = max(2.5, raw_duration - 0.35)

    generate_widescreen_ass_subtitles(srt_data, ass_path, target_y=920)
    return audio_path, ass_path, duration


def synthesize_all_longform_blocks(
    script_blocks: Dict[str, str],
    output_dir: Path,
    voice: str = DEFAULT_VOICE,
    rate: str = "+12%",
) -> List[Dict[str, Any]]:
    """Synthesizes `00_intro.mp3` ... `08_outro.mp3` and `.ass` files for all 9 blocks.

    Returns ordered list of block metadata dicts with keys:
    `index`, `key`, `file_stem`, `text`, `audio_path`, `ass_path`, `duration`.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    ordered_keys = ["intro"] + [k for k in script_blocks.keys() if k.startswith("item_")] + ["outro"]

    results: List[Dict[str, Any]] = []
    for idx, key in enumerate(ordered_keys):
        stem = f"{idx:02d}_{key}"
        audio_path = output_dir / f"{stem}.mp3"
        ass_path = output_dir / f"{stem}.ass"
        text = script_blocks[key]
        print(f"  🎙️ Synthesizing [{stem}] ({len(text.split())} words)...")
        aud, sub, dur = asyncio.run(
            _synthesize_block_audio_and_subs(
                text=text,
                audio_path=audio_path,
                ass_path=ass_path,
                voice=voice,
                rate=rate,
            )
        )
        print(f"     ✓ {aud.name} ({dur:.2f}s) + {sub.name}")
        results.append({
            "index": idx,
            "key": key,
            "file_stem": stem,
            "text": text,
            "audio_path": aud,
            "ass_path": sub,
            "duration": dur,
        })

    return results
