"""Which voice the next Short uses: female and male take turns in random runs of 1 to 3 videos.

State lives in data/voice_rotation.json (committed by the daily workflow with the deal history):
{"gender": "female", "left": 2} means the next 2 Shorts use the female voice.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

STATE = Path(__file__).resolve().parent.parent / "data" / "voice_rotation.json"
VOICES = {
    # gender: (Gemini voice, Microsoft fallback voice)
    "female": ("Kore", "en-IN-NeerjaExpressiveNeural"),
    "male": ("Puck", "en-IN-PrabhatNeural"),
}


def _read() -> dict:
    try:
        state = json.loads(STATE.read_text())
        if state.get("gender") in VOICES and int(state.get("left", 0)) > 0:
            return state
    except (OSError, ValueError):
        pass
    return {"gender": random.choice(list(VOICES)), "left": random.randint(1, 3)}


def current_voice() -> tuple[str, str, str]:
    """(gender, Gemini voice, Microsoft fallback voice) for the Short being made now."""
    gender = _read()["gender"]
    return (gender, *VOICES[gender])


def advance() -> None:
    """Call once a Short is finished: counts it, and switches voice when the current run is used up."""
    state = _read()
    state["left"] = int(state["left"]) - 1
    if state["left"] <= 0:
        state = {"gender": "male" if state["gender"] == "female" else "female", "left": random.randint(1, 3)}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state) + "\n")
