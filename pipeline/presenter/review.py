"""Telegram review for presenter videos: the video goes to Niyas's private chat with Approve and Redo buttons, and
nothing is posted until Approve is pressed in that chat.

Needs TELEGRAM_BOT_TOKEN and TELEGRAM_REVIEW_CHAT_ID (a private chat: a positive number, never the public channel).
The bot is read with getUpdates (long polling); nothing else in this repo reads updates, so no webhook is involved.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Optional


def _token() -> str:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")
    return token


def review_chat() -> str:
    chat = os.getenv("TELEGRAM_REVIEW_CHAT_ID", "").strip()
    if not chat.isdigit():
        raise SystemExit("TELEGRAM_REVIEW_CHAT_ID must be your private chat ID (a number), not a channel or group.")
    return chat


def _api(method: str, data: Optional[dict] = None, timeout: int = 70) -> dict:
    url = f"https://api.telegram.org/bot{_token()}/{method}"
    body = urllib.parse.urlencode({k: (json.dumps(v) if isinstance(v, (dict, list)) else v)
                                   for k, v in (data or {}).items()}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # never print the URL: it holds the token
        raise RuntimeError(f"Telegram {method} failed: HTTP {e.code} {e.read().decode()[:200]}")


def send_message(text: str) -> None:
    _api("sendMessage", {"chat_id": review_chat(), "text": text[:4000]})


def send_for_review(video: Path, caption: str, redo_left: int) -> str:
    """Sends the video with buttons and returns the review id that the buttons carry."""
    rid = uuid.uuid4().hex[:10]
    buttons = [[{"text": "✅ Approve and post", "callback_data": f"pv:approve:{rid}"}]]
    if redo_left > 0:
        buttons.append([{"text": "🔁 Redo (about $1.20 of Modal credit)", "callback_data": f"pv:redo:{rid}"}])
    buttons.append([{"text": "✖️ Skip this one", "callback_data": f"pv:skip:{rid}"}])
    mark = uuid.uuid4().hex
    fields = {"chat_id": review_chat(), "caption": caption[:1000], "reply_markup": json.dumps({"inline_keyboard": buttons})}
    body = b""
    for k, v in fields.items():
        body += f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    body += (f'--{mark}\r\nContent-Disposition: form-data; name="video"; filename="{video.name}"\r\n'
             "Content-Type: video/mp4\r\n\r\n").encode() + video.read_bytes() + f"\r\n--{mark}--\r\n".encode()
    request = urllib.request.Request(f"https://api.telegram.org/bot{_token()}/sendVideo", data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={mark}"})
    for wait in (20, 60, None):
        try:
            with urllib.request.urlopen(request, timeout=600) as r:
                json.load(r)
            return rid
        except Exception as e:
            if wait is None:
                raise RuntimeError(f"Could not send the video to Telegram: {type(e).__name__}")
            time.sleep(wait)
    return rid


def wait_for_decision(rid: str, hours: float) -> str:
    """'approve', 'redo', 'skip' or 'timeout'. Only a button press in the review chat on this video counts."""
    chat = review_chat()
    deadline = time.time() + hours * 3600
    offset = None
    while time.time() < deadline:
        data = {"timeout": 50, "allowed_updates": ["callback_query"]}
        if offset is not None:
            data["offset"] = offset
        try:
            updates = _api("getUpdates", data, timeout=70).get("result", [])
        except Exception as e:
            print(f"Telegram read failed ({e}); trying again in 30 s")
            time.sleep(30)
            continue
        for u in updates:
            offset = u["update_id"] + 1
            q = u.get("callback_query") or {}
            parts = str(q.get("data", "")).split(":")
            from_chat = str(((q.get("message") or {}).get("chat") or {}).get("id", ""))
            if len(parts) == 3 and parts[0] == "pv" and parts[2] == rid and from_chat == chat:
                _api("answerCallbackQuery", {"callback_query_id": q["id"], "text": {
                    "approve": "Posting it now", "redo": "Making a new take", "skip": "Skipped"}.get(parts[1], "OK")})
                _api("editMessageReplyMarkup", {"chat_id": chat, "message_id": q["message"]["message_id"],
                                                "reply_markup": {"inline_keyboard": []}})
                return parts[1]
    return "timeout"
