"""Renders a Short with the Remotion project in remotion/ (the motion graphics look approved on Dec 26, 2026).

Set REMOTION_BROWSER_EXECUTABLE to use a Chrome that is already installed instead of Remotion's own download.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

REMOTION_DIR = Path(__file__).resolve().parent.parent / "remotion"


def _music_start(music: Path) -> float:
    """Skips a long track's intro; short tracks start from the top."""
    try:
        out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(music)])
        length = float(out)
    except Exception:
        return 0.0
    return 30.0 if length > 75 else 0.0


def _ensure_node_modules() -> None:
    if not (REMOTION_DIR / "node_modules" / "remotion").exists():
        print("Installing the Remotion renderer (npm ci)...")
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=REMOTION_DIR, check=True)


def render_with_remotion(
    plan: Dict,
    voice_lines: List[Dict],
    voice_dir: Path,
    product_png: Path,
    output_path: Path,
    music: Optional[Path] = None,
    run_name: str = "short",
    label: str = "Don't miss it",
) -> Path:
    """plan: from short_plan.build_short_plan. voice_lines: from gemini_voice.make_voice_lines (files in voice_dir)."""
    _ensure_node_modules()
    run_dir = REMOTION_DIR / "public" / "run" / run_name
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)

    shutil.copy(product_png, run_dir / "product.png")
    lines = []
    for line in voice_lines:
        shutil.copy(voice_dir / line["file"], run_dir / line["file"])
        lines.append({**line, "file": f"run/{run_name}/{line['file']}"})
    music_rel = None
    music_start = 0.0
    if music and music.exists():
        shutil.copy(music, run_dir / ("music" + music.suffix))
        music_rel = f"run/{run_name}/music{music.suffix}"
        music_start = _music_start(music)

    props = {
        "brand": plan["brand"],
        "model": plan["model"],
        "kicker": plan["kicker"],
        "price": plan["price"],
        "mrp": plan["mrp"],
        "features": plan["features"],
        "lines": lines,
        "product": f"run/{run_name}/product.png",
        "music": music_rel,
        "musicStart": music_start,
        "label": label,
    }
    props_path = run_dir / "props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=1))

    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["npx", "remotion", "render", "src/index.ts", "DealShort", str(output_path),
           f"--props={props_path}", "--codec=h264", "--crf=18", "--log=error"]
    browser = os.getenv("REMOTION_BROWSER_EXECUTABLE", "").strip()
    if browser:
        cmd.append(f"--browser-executable={browser}")
    subprocess.run(cmd, cwd=REMOTION_DIR, check=True, timeout=1800)
    shutil.rmtree(run_dir, ignore_errors=True)
    if not output_path.exists():
        raise RuntimeError("Remotion finished without writing the video")
    return output_path
