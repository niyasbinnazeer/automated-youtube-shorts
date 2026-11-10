from __future__ import annotations
"""Voice generation module using Microsoft Azure / Edge Indian Neural models.

Provides natural cadence, pause handling, expressive Indian English synthesis,
and word-level timestamp subtitle generation.
"""

import asyncio
import re
from pathlib import Path
from typing import Optional, Tuple, Union
import edge_tts
from mutagen.mp3 import MP3

from pipeline.subtitle_gen import generate_ass_subtitles, parse_srt_entries

DEFAULT_VOICE = "en-IN-NeerjaNeural"   # Expressive Indian English female voice
MALE_VOICE = "en-IN-PrabhatNeural"     # Clear Indian English male voice


def prepare_natural_text(text: str) -> str:
    """Prepares text with crisp cadence and explicit symbol expansion for Edge TTS WordBoundary."""
    clean = text.strip()
    clean = re.sub(r'<break\s+[^>]*\/?>', '. ', clean)
    clean = re.sub(r'<[^>]+>', '', clean)
    # Normalize Rupee symbols and bare price amounts
    clean = clean.replace("₹", "Rs. ")
    clean = re.sub(r"\bRs\.?\s*(\d)", r"Rs. \1", clean, flags=re.IGNORECASE)
    # Expand % to ' percent' so WordBoundary emits the token (subtitle_gen coalesces back to '78%')
    clean = re.sub(r"(\d+)\s*%", r"\1 percent", clean)
    # Expand DealCircuit.in so TTS speaks 'DealCircuit dot in' and subtitle_gen coalesces to 'DEALCIRCUIT.IN'
    clean = re.sub(r"\bdealcircuit\.in\b", "DealCircuit dot in", clean, flags=re.IGNORECASE)
    # Collapse ellipses into a single crisp period to avoid 0.95s dead-air pauses
    clean = re.sub(r"\.{2,}", ".", clean)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()


async def generate_voiceover(
    ssml_text: str,
    output_path: Union[str, Path],
    voice: str = DEFAULT_VOICE,
    rate: str = "+18%",
    pitch: str = "+0Hz",
) -> str:
    """Synthesizes high-fidelity Indian Neural voiceover MP3 and returns output filepath."""
    path = Path(output_path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    text_payload = prepare_natural_text(ssml_text)
    communicate = edge_tts.Communicate(
        text=text_payload,
        voice=voice,
        rate=rate,
        pitch=pitch,
    )
    await communicate.save(str(path))
    return str(path)


async def generate_voiceover_with_subtitles(
    text: str,
    output_audio_path: Union[str, Path],
    output_ass_path: Optional[Union[str, Path]] = None,
    voice: str = DEFAULT_VOICE,
    rate: str = "+18%",
    pitch: str = "+0Hz",
) -> Tuple[Path, Optional[Path], float]:
    """Generates voiceover MP3 and synchronized ASS subtitle file with word-level timings."""
    audio_file = Path(output_audio_path).resolve()
    audio_file.parent.mkdir(parents=True, exist_ok=True)

    text_payload = prepare_natural_text(text)
    communicate = edge_tts.Communicate(
        text=text_payload,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    submaker = edge_tts.SubMaker()

    with open(audio_file, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)

    audio_info = MP3(str(audio_file))
    raw_duration = float(audio_info.info.length)

    srt_data = submaker.get_srt()
    parsed_words = parse_srt_entries(srt_data)

    # Trim Edge-TTS trailing silence padding (~0.75s) by anchoring to the final spoken word + 0.25s
    if parsed_words:
        speech_end = parsed_words[-1][1] + 0.25
        duration = min(raw_duration, max(2.0, speech_end))
    else:
        duration = max(2.0, raw_duration - 0.50)

    ass_path: Optional[Path] = None
    if output_ass_path:
        ass_path = Path(output_ass_path).resolve()
        generate_ass_subtitles(srt_data, ass_path)

    return audio_file, ass_path, duration


def generate_voiceover_sync(
    text: str,
    output_path: Union[str, Path],
    voice: str = DEFAULT_VOICE,
    rate: str = "+18%",
    pitch: str = "+0Hz",
    generate_subtitles: bool = True,
) -> Tuple[Path, Optional[Path], float]:
    """Synchronous helper returning (audio_path, ass_subtitle_path, duration_seconds)."""
    audio_path = Path(output_path).resolve()
    ass_path = audio_path.with_suffix(".ass") if generate_subtitles else None

    audio, subs, dur = asyncio.run(
        generate_voiceover_with_subtitles(
            text=text,
            output_audio_path=audio_path,
            output_ass_path=ass_path,
            voice=voice,
            rate=rate,
            pitch=pitch,
        )
    )
    return audio, subs, dur


if __name__ == "__main__":
    sample_text = (
        "Stop scrolling! Premium wireless earbuds are currently 50% off. "
        "Crystal clear sound, active noise cancellation, and forty hours battery. "
        "Tap the tagged product sticker below before this flash deal expires!"
    )
    test_out = Path("temp/sample_sub_voice.mp3")
    aud, sub, length = generate_voiceover_sync(sample_text, test_out)
    print(f"Generated Audio: {aud} ({length:.2f}s)")
    print(f"Generated Subs:  {sub}")
