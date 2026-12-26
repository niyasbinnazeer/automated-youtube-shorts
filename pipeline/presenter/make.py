"""Makes one DealCircuit presenter video for a deal: the presenter holds the product, uses it, and says why it's worth it.

Shots (the v6 sample Niyas approved on Dec 26, 2026):
  s1 talk    she holds the product and says the hook
  s2 insert  product close-up from the deal's own photo, first feature
  s3 action  continues from s1 with a small, steady move of the product, checked by Gemini; if it fails the check,
             a talking shot from s1 instead
  s4 insert  product close-up, today's price
  s5 talk    starts from s1's frame: "Today's price and the link are in the description. Would you buy this?"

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
GENTLE_ACTIONS = [
    "She slowly brings the product a little closer to the camera and holds it steady, with a small smile",
    "She tilts the product slightly toward the camera, holds it still and nods gently",
]
CALM_FACE = "Her face stays exactly the same person, with a calm, gentle smile and small, natural expressions."
WAN_NEGATIVE = ("blurry, distorted hands, extra fingers, warped product, product changing shape or colour, different person, "
                "face changing, laughing, wide open mouth, grimace, exaggerated expression, new room, text, watermark, cartoon")


def _gemini_json(prompt: str, schema: Dict[str, Any], images: Optional[List[bytes]] = None,
                 temperature: float = 0.6) -> Optional[Dict[str, Any]]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    import base64
    parts = [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}} for b in (images or [])]
    body = {"contents": [{"parts": parts + [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema, "temperature": temperature}}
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
                print(f"⚠️ Gemini failed: {error}")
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
    # The product shot keeps to small, steady moves: big turns make the video model invent the product's other sides
    # (Dec 26 test: a black earbuds case became a box with a gold clasp).
    action = GENTLE_ACTIONS[take % len(GENTLE_ACTIONS)]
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


def _rupees_in_words(n: int) -> str:
    """999 -> "nine hundred and ninety-nine", 1499 -> "one thousand four hundred and ninety-nine" (Indian grouping)."""
    ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
           "seventeen eighteen nineteen".split()
    tens = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()

    def under_100(x):
        return ones[x] if x < 20 else tens[x // 10] + ("-" + ones[x % 10] if x % 10 else "")

    def under_1000(x):
        h, r = divmod(x, 100)
        return (ones[h] + " hundred" + (" and " + under_100(r) if r else "")) if h else under_100(r)

    parts = []
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1000, "thousand")):
        if n >= size:
            parts.append(under_1000(n // size) + " " + name)
            n %= size
    if n or not parts:
        parts.append(under_1000(n))
    return " ".join(parts)


def _frame_jpg(video: Path, t: float, out: Path) -> bytes:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t):.2f}", "-i", str(video), "-frames:v", "1",
                    "-vf", "scale=480:-2", "-q:v", "4", str(out)], check=True)
    return out.read_bytes()


def _shot_holds_up(first_frame: bytes, clip: Path, length: float, work: Path) -> bool:
    """Gemini compares the product shot with its first frame: same woman, same product, same room, natural face.
    Any doubt (or no answer) means the shot is not used."""
    from PIL import Image
    import io
    ref = work / "qa_ref.jpg"
    Image.open(io.BytesIO(first_frame)).convert("RGB").resize((480, 854)).save(ref, quality=85)
    frames = [ref.read_bytes()] + [_frame_jpg(clip, length * f, work / f"qa_{i}.jpg") for i, f in enumerate((0.35, 0.7, 0.98))]
    verdict = _gemini_json(
        "Picture 1 is the first frame of a short phone video. Pictures 2 to 4 are later frames of it. Answer strictly: "
        "is it clearly the same woman with the same face in every frame; is the product in her hand exactly the same object "
        "(same shape, size and colour, nothing added like clasps, straps or a lid opening) in every frame; is the room the "
        "same; and does her face look natural (no grimace, no exaggerated mouth, no distortion)? Any doubt means false.",
        {"type": "OBJECT", "properties": {"same_woman": {"type": "BOOLEAN"}, "same_product": {"type": "BOOLEAN"},
                                          "same_room": {"type": "BOOLEAN"}, "natural_face": {"type": "BOOLEAN"},
                                          "problem": {"type": "STRING"}},
         "required": ["same_woman", "same_product", "same_room", "natural_face", "problem"]},
        images=frames, temperature=0.1)
    print("🔎 Product shot check:", verdict)
    return bool(verdict) and all(verdict.get(k) for k in ("same_woman", "same_product", "same_room", "natural_face"))


def _voice(lines: List[str], out_dir: Path) -> List[Dict[str, Any]]:
    """Her lines, spoken in ONE text-to-speech request and then cut at the pauses, so every shot has the same voice.
    (One request per line gave a different-sounding narrator per scene, and the daily free limit of the main voice
    model ran out partway, so later lines came from another model.) Returns [{file, text, dur}] with line0.wav..."""
    from pipeline import gemini_voice as gv
    out_dir.mkdir(parents=True, exist_ok=True)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    whole = out_dir / "whole_raw.wav"
    raws: List[Path] = []
    if key:
        try:
            gv._gemini_line("\n\n".join(lines), VOICE, whole, key)
            raws = _split_at_pauses(whole, len(lines), out_dir, lines)
        except Exception as error:
            print(f"⚠️ One-take voice failed ({error}); using Microsoft's Indian English voice for every line.")
    tempo = float(os.getenv("VOICE_TEMPO", "0.88"))
    if not raws:
        raws = [out_dir / f"raw{i}.wav" for i in range(len(lines))]
        for text, raw in zip(lines, raws):
            gv._edge_line(text, "en-IN-NeerjaExpressiveNeural", raw)
        tempo = 1.0
    result = []
    for i, (text, raw) in enumerate(zip(lines, raws)):
        dur = gv._tidy(raw, out_dir / f"line{i}.wav", tempo)
        result.append({"file": f"line{i}.wav", "text": text, "dur": round(dur, 3)})
    print("✓ Voice: one take,", [r["dur"] for r in result])
    return result


def _split_at_pauses(whole: Path, count: int, out_dir: Path, lines: Optional[List[str]] = None) -> List[Path]:
    """Cuts one recording into `count` pieces at the pauses between lines: for each line break, the longest pause near
    where the text says it should fall (by letter count). Raises if it can't find enough pauses."""
    total = _seconds(whole)
    gaps: List[tuple] = []
    for setting in ("noise=-38dB:d=0.18", "noise=-35dB:d=0.1", "noise=-32dB:d=0.08"):  # some voices pause only briefly
        found = subprocess.run(["ffmpeg", "-v", "info", "-i", str(whole), "-af", f"silencedetect={setting}",
                                "-f", "null", "-"], capture_output=True, text=True).stderr
        starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", found)]
        ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", found)]
        gaps = [(e - st, (st + e) / 2) for st, e in zip(starts, ends) if 0.3 < st and e < total - 0.3]
        if len(gaps) >= count - 1:
            break
    if len(gaps) < count - 1:
        raise RuntimeError(f"found {len(gaps)} pauses for {count} lines")
    weights = [max(1, len(t)) for t in (lines or [""] * count)]
    expected = [total * sum(weights[:i + 1]) / sum(weights) for i in range(count - 1)]
    cuts, last = [], 0.0
    for when in expected:
        options = [(length - 0.35 * abs(mid - when), mid) for length, mid in gaps if mid > last + 0.4 and mid not in cuts]
        if not options:
            raise RuntimeError("not enough pauses between lines")
        last = max(options)[1]
        cuts.append(last)
    bounds = [0.0] + cuts + [total]
    pieces = []
    for i in range(count):
        piece = out_dir / f"raw{i}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(whole), "-ss", f"{bounds[i]:.3f}", "-to", f"{bounds[i + 1]:.3f}",
                        str(piece)], check=True)
        if _seconds(piece) < 0.4:
            raise RuntimeError("a line came out empty")
        pieces.append(piece)
    return pieces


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
    spoken = list(lines)  # captions show "₹999"-style numbers; the voice says the price in words so it can't be misread
    spoken[3] = f"It's {_rupees_in_words(int(plan['price']))} rupees on Amazon right now."
    voice = _voice(spoken, work / "voice")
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
                       f"to the camera, relaxed smile. The product appears only once, in her hand: no extra pieces or copies on the "
                       f"desk. Do not add, remove or move anything else in the room. {REAL}")}]).get("s1")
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
        s3_ok = False
        for sid, data, note in wan:
            if data:
                (work / "s3.mp4").write_bytes(data)
                clips["s3"] = work / "s3.mp4"
                s3_len = round(min(s3_len, _seconds(clips["s3"])), 2)
                s3_ok = _shot_holds_up(s1, clips["s3"], s3_len, work)
            else:
                print(f"⚠️ Product shot failed on Modal: {note[:300]}")
        # Her other talking shots all start from the first frame, so she, the room and the product never drift.
        talking = [{"id": "s5", "picture": s1, "voice": vfile[4].read_bytes(), "seconds": vlen[4],
                    "prompt": "She talks to the camera, holding the product still beside her face, small natural nods, "
                              "subtle relaxed mouth movement, gentle expressions, no exaggerated faces."}]
        if not s3_ok:
            print("↩️ The product shot did not hold up, so shot 3 is a talking shot from the first frame instead.")
            talking.append({"id": "s3", "picture": s1, "voice": vfile[2].read_bytes(), "seconds": vlen[2],
                            "prompt": "She talks to the camera, holding the product still beside her face, small natural "
                                      "head movements, subtle relaxed mouth movement, gentle expressions, no exaggerated faces."})
        print("🎥 Closing shot on Modal...")
        talk_rest = talk.spawn(talking)
        for call in (talk_s1, talk_rest):
            for sid, data, note in call.get():
                if not data:
                    raise RuntimeError(f"Modal could not make shot {sid}: {note[:300]}")
                (work / f"{sid}.mp4").write_bytes(data)
                clips[sid] = work / f"{sid}.mp4"
        if not s3_ok:
            s3_len = round(min(vlen[2] + 0.3, _seconds(clips["s3"])), 2)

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
