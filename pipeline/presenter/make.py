"""Makes one DealCircuit presenter video for a deal: the presenter holds the product, uses it, and says why it's worth it.

Shots (the v6 sample Niyas approved on Dec 26, 2026):
  s1 talk    she holds the product and says the hook
  s2 insert  product close-up from the deal's own photo, first feature
  s3 action  continues from s1: she lowers the product, turns it and sets it down; second feature in voice-over
  s4 insert  product close-up, today's price
  s5 talk    starts from s3's last frame: "Today's price and the link are in the description. Would you buy this?"

GPU work runs on Modal (pipeline/presenter/modal_app.py), the edit in Remotion (remotion/src/Presenter.tsx).
The presenter and her room come from assets/presenter/desk_base.png, so every video shows the same woman at the same desk.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
REMOTION_DIR = ROOT / "remotion"
DESK_BASE = ROOT / "assets" / "presenter" / "desk_base.png"
VOICE = "Kore"  # the presenter's voice; she is always the same person
CLOSING = "Today's price and the link are in the description. Would you buy this?"
REAL = ("Photorealistic vertical frame from a video shot on a modern phone, natural light, real skin texture, natural hair, "
        "real home, no beauty filter, no text, no added logos, no watermark.")
KEEP_ROOM = ("Change nothing else in Picture 1: the same woman with the same face, hair and clothes, the same room, wall, window, "
             "desk and every object on it, the same light and the same camera angle. Do not add, remove or move any object.")
CALM_FACE = "Her face stays exactly the same person, with a calm, gentle smile and small, natural expressions."
WAN_NEGATIVE = ("blurry, distorted hands, extra fingers, warped product, product changing shape or colour, different person, "
                "face changing, laughing, wide open mouth, grimace, exaggerated expression, new room, text, watermark, cartoon")


def _gemini_json(prompt: str, schema: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema, "temperature": 0.6}}
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    for wait in (15, 30, None):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                reply = json.load(response)
            return json.loads("".join(p.get("text", "") for p in reply["candidates"][0]["content"]["parts"]))
        except Exception as error:  # quota, outage or a bad reply: try again, then give up
            if wait is None:
                print(f"⚠️ Gemini screenplay failed: {error}")
                return None
            time.sleep(wait)


def write_screenplay(title: str, short_name: str, features_text: str, plan: Dict[str, Any], take: int = 0) -> Dict[str, Any]:
    """The words and actions for the five shots. Facts come only from the deal's own features (short_plan already
    grounded them); Gemini writes the hook and what she does with the product."""
    ai = _gemini_json(f"""You write a 20 second vertical video for DealCircuit, an Indian tech deals channel. A friendly Indian
woman in her late twenties presents one product at her home desk. She is a real-looking presenter talking to a friend, not a salesperson.
Product: {title}
Short name to say out loud: {short_name}
Facts you may use (the ONLY facts): {features_text or "none"}

Return:
- hook: what she says while holding the product up beside her face, 8 to 16 words, natural Indian English, names the product,
  no price, no number that is not in the facts, no hype words like "insane" or "crazy". She is presenting the product, not
  reviewing it: she never says she owns it, bought it, has used, tried or tested it, or loves it (no "I've been using", "my
  daily", "I love"). Talk about the product itself, e.g. "If you want cheap earbuds for calls, look at the boAt Airdopes 141."
- hold: how she holds this product so it is clearly visible beside her face (one short clause, e.g. "holding the closed earbuds case").
- action: what she does next, starting from holding the product up beside her face, in one short sentence, slow and simple.
  It ends with the product resting on the desk in front of her. The product stays closed and in one piece the whole time: she
  only lowers it, turns it to show another side, and sets it down. Never open it, take parts out, put it on or plug anything in
  (AI video garbles small parts). e.g. "She lowers the closed case, turns it slowly toward the camera and sets it on the desk".
- after: how the product sits on the desk for her last shot, closed and whole (one short clause, e.g.
  "the closed earbuds case resting on the desk in front of her").
Variation number {take}: if above 0, choose a different hook and action from the obvious first idea.""", {
        "type": "OBJECT",
        "properties": {"hook": {"type": "STRING"}, "hold": {"type": "STRING"},
                       "action": {"type": "STRING"}, "after": {"type": "STRING"}},
        "required": ["hook", "hold", "action", "after"]}) or {}

    hook = re.sub(r"\s+", " ", str(ai.get("hook", ""))).strip()
    allowed = set(re.findall(r"\d+(?:\.\d+)?", f"{title} {features_text}"))
    claims_use = re.search(r"\b(i've|i have|i'm using|i use|i used|i tried|i tested|i bought|i got|i love|i own|my daily|"
                           r"been using|using these|using this|using it)\b", hook, re.I)
    if (not hook or claims_use or len(hook.split()) > 20
            or any(n not in allowed for n in re.findall(r"\d+(?:\.\d+)?", hook))):
        hook = f"Here's a closer look at the {short_name}, and why it's worth it."
    hold = str(ai.get("hold", "")).strip() or "holding the product"
    action = str(ai.get("action", "")).strip()
    if not action or re.search(r"\b(open|opens|opening|takes? out|pulls? out|removes?|inserts?|slips?|puts? (it|them|one|the)|"
                               r"plugs?|wears?|ear)\b", action, re.I):
        action = "She slowly lowers the product, turns it toward the camera and sets it down on the desk in front of her"
    after = str(ai.get("after", "")).strip()
    if not after or re.search(r"\b(in (both|her) ears?|wearing|open)\b", after, re.I):
        after = "the product resting on the desk in front of her"

    feats = plan["features"]
    feat_lines = [l["say"] for l in plan["lines"][1:1 + len(feats)]]
    price_text = f"₹{int(plan['price']):,}"
    s3_line = feat_lines[1] if len(feat_lines) > 1 else f"Right now it's {plan['lines'][0]['say'].split('Now just ')[-1]}"
    return {
        "hook": hook, "hold": hold, "action": action, "after": after,
        "card1": feats[0] if feats else {"big": short_name.split()[0][:6], "unit": "", "text": "today's pick"},
        "card1_line": feat_lines[0] if feat_lines else f"The {short_name} is today's pick.",
        "s3_line": s3_line,
        "price_text": price_text,
        "price_line": f"It's {plan['lines'][0]['say'].split('Now just ')[-1].rstrip('.')} on Amazon right now.",
    }


def _voice(lines: List[str], out_dir: Path) -> List[Dict[str, Any]]:
    from pipeline.gemini_voice import make_voice_lines
    return make_voice_lines([{"text": t, "say": t} for t in lines], out_dir, voice=VOICE,
                            edge_voice="en-IN-NeerjaExpressiveNeural")


def _seconds(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def make_video(deal: Dict[str, Any], images: List[Path], work: Path, output: Path, take: int = 0,
               music: Optional[Path] = None) -> Dict[str, Any]:
    """Returns {"video": Path, "screenplay": dict, "plan": dict}. Raises on failure."""
    import modal
    from pipeline.deal_checks import reconcile_prices
    from pipeline.short_plan import build_short_plan
    from pipeline.asset_prep import is_studio_product_image, product_cutout_plain
    from pipeline.presenter.modal_app import animate, app, pictures, talk

    work.mkdir(parents=True, exist_ok=True)
    title = deal["title"]
    original, discount, _ = reconcile_prices(deal.get("deal_price"), deal.get("original_price") or "", deal.get("discount") or "")
    plan = build_short_plan(title, deal.get("deal_price"), original, discount, deal.get("features") or "")
    short_name = plan["lines"][0]["say"].split(". Now just")[0]
    play = write_screenplay(title, short_name, deal.get("features") or "", plan, take)
    print("🎬 Screenplay:", json.dumps(play, ensure_ascii=False))

    studio = [p for p in images if is_studio_product_image(p)]
    source = studio[0] if studio else images[0]
    product_png = work / "product.png"
    product_cutout_plain(source).save(product_png)  # a clean cut-out; it falls back to the photo card only when rembg fails
    product_photo = Path(source).read_bytes()

    lines = [play["hook"], play["card1_line"], play["s3_line"], play["price_line"], CLOSING]
    voice = _voice(lines, work / "voice")
    vfile = [work / "voice" / v["file"] for v in voice]
    vlen = [v["dur"] for v in voice]

    desk = DESK_BASE.read_bytes()
    seed_note = f" (take {take})" if take else ""
    print(f"🖼️ First frames on Modal{seed_note}...")
    s3_len = round(min(max(vlen[2] + 0.4, 3.0), 3.9), 2)
    with modal.enable_output(), app.run():
        # Only the first frame is drawn as a picture. The later shots continue from real video frames, so the woman, the
        # room and the product stay the same (picture edits of each shot changed the room and her face).
        s1 = pictures.remote("", desk, product_photo, [{
            "id": "s1", "base_image": desk,
            "prompt": ("Picture 1 is a frame from the same video: keep exactly the same woman, face, hair, clothes, room, "
                       "desk, window light and camera angle. Picture 2 is the product: keep its exact shape, colour, "
                       f"finish and logo at true real-life size. New frame: she is {play['hold']}, showing the product "
                       f"to the camera, relaxed smile. Do not add, remove or move anything else in the room. {REAL}")}]).get("s1")
        if not s1:
            raise RuntimeError("Modal did not make the first frame")
        (work / "s1.png").write_bytes(s1)

        print("🎥 Hook shot and the product shot on Modal...")
        talk_s1 = talk.spawn([
            {"id": "s1", "picture": s1, "voice": vfile[0].read_bytes(), "seconds": vlen[0],
             "prompt": "She talks to the camera, holding the product still beside her face, small natural head movements, "
                       "subtle relaxed mouth movement, gentle expressions, no exaggerated faces."}])
        wan = animate.remote([{"id": "s3", "picture": s1,
                               "prompt": (f"{play['action']}. Slow, small, natural movement, camera still, the room does not change. "
                                          f"The product keeps exactly its shape and colour. {CALM_FACE} Photorealistic phone video."),
                               "negative_prompt": WAN_NEGATIVE}])
        clips = {}
        for sid, data, note in wan:
            if not data:
                raise RuntimeError(f"Modal could not make shot {sid}: {note[:300]}")
            (work / "s3.mp4").write_bytes(data)
            clips["s3"] = work / "s3.mp4"
        s3_len = round(min(s3_len, _seconds(clips["s3"])), 2)
        # Her last shot starts from the frame where the product shot is cut, so the two join without a jump.
        s5_frame = work / "s5.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, s3_len - 0.08):.2f}", "-i", str(clips["s3"]),
                        "-frames:v", "1", str(s5_frame)], check=True)
        print("🎥 Closing shot on Modal...")
        talk_s5 = talk.spawn([
            {"id": "s5", "picture": s5_frame.read_bytes(), "voice": vfile[4].read_bytes(), "seconds": vlen[4],
             "prompt": "She talks to the camera with a relaxed smile, small natural nods, subtle relaxed mouth movement, "
                       "gentle expressions, no exaggerated faces, the product stays where it is."}])
        for call in (talk_s1, talk_s5):
            for sid, data, note in call.get():
                if not data:
                    raise RuntimeError(f"Modal could not make shot {sid}: {note[:300]}")
                (work / f"{sid}.mp4").write_bytes(data)
                clips[sid] = work / f"{sid}.mp4"

    card1 = play["card1"]
    segs = [
        {"id": "s1", "kind": "video", "src": "s1.mp4", "len": round(min(vlen[0] + 0.3, _seconds(clips["s1"])), 2),
         "voice": voice[0]["file"], "voiceLen": vlen[0], "text": lines[0]},
        {"id": "s2", "kind": "insert", "len": round(vlen[1] + 0.5, 2), "voice": voice[1]["file"], "voiceLen": vlen[1],
         "text": lines[1], "stat": card1["big"], "unit": card1["unit"].upper(), "serif": card1["text"],
         "label": f"{plan['brand']} · {plan['model']}".upper()[:28]},
        {"id": "s3", "kind": "video", "src": "s3.mp4", "len": s3_len,
         "voice": voice[2]["file"], "voiceLen": vlen[2], "text": lines[2]},
        {"id": "s4", "kind": "insert", "len": round(vlen[3] + 0.5, 2), "voice": voice[3]["file"], "voiceLen": vlen[3],
         "text": lines[3], "stat": play["price_text"], "unit": "", "serif": "on Amazon today", "label": "TODAY'S PRICE"},
        {"id": "s5", "kind": "video", "src": "s5.mp4", "len": round(min(vlen[4] + 0.3, _seconds(clips["s5"])), 2),
         "voice": voice[4]["file"], "voiceLen": vlen[4], "text": lines[4]},
    ]
    render(segs, clips, vfile, product_png, output, music)
    return {"video": output, "screenplay": play, "plan": plan, "lines": lines}


def render(segs, clips, voice_files, product_png: Path, output: Path, music: Optional[Path]) -> Path:
    if not (REMOTION_DIR / "node_modules" / "remotion").exists():
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=REMOTION_DIR, check=True)
    run_dir = REMOTION_DIR / "public" / "run" / "presenter"
    shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True)
    rel = "run/presenter/"
    for clip in clips.values():
        shutil.copy(clip, run_dir / clip.name)
    for v in voice_files:
        shutil.copy(v, run_dir / v.name)
    shutil.copy(product_png, run_dir / "product.png")
    props = {"segs": [{**s, **({"src": rel + s["src"]} if s.get("src") else {}), "voice": rel + s["voice"]} for s in segs],
             "product": rel + "product.png", "music": None, "musicStart": 0}
    if music and music.exists():
        shutil.copy(music, run_dir / ("music" + music.suffix))
        props["music"] = rel + "music" + music.suffix
    props_path = run_dir / "props.json"
    props_path.write_text(json.dumps(props, ensure_ascii=False, indent=1))
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["npx", "remotion", "render", "src/index.ts", "Presenter", str(output), f"--props={props_path}",
           "--codec=h264", "--crf=18", "--log=error"]
    subprocess.run(cmd, cwd=REMOTION_DIR, check=True, timeout=1800)
    shutil.rmtree(run_dir, ignore_errors=True)
    if not output.exists():
        raise RuntimeError("Remotion finished without writing the video")
    return output
