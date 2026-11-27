"""A dependency-free sketch of Zero's core loop: one message in (from the pocket device or Telegram), routed to a
fast lane or the full brain, one streamed reply out (a JSON line for the screen, then audio).

Speech-to-text, the models and text-to-speech are stubs: plug in Whisper, Ollama and any TTS.

    python hub.py --selftest
    DEVICE_KEY=dev python hub.py          # POST text to http://127.0.0.1:8765/ask  (Authorization: Bearer dev)
"""
from __future__ import annotations

import hmac
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Clear wording is routed by rules; only unclear wording would go to a small classifier model (not shown).
FAST = re.compile(r"\b(what'?s due|due today|schedule|time is it|battery|status)\b", re.I)
NOISE_SCORE = -0.6      # transcriber confidence below this = noise, not a request


def transcribe(audio: bytes) -> tuple[str, float]:
    """Stub: (text, average log-probability). Plug in Whisper here."""
    return audio.decode("utf-8", "ignore"), 0.0


def facts() -> dict:
    """Stub: a small snapshot of live state the fast lane answers from."""
    return {"due_today": ["stats quiz 11:59 pm"], "battery": "82%"}


def fast_lane(text: str) -> str:
    """Stub: a quick model answering from facts() only. Here: a lookup."""
    f = facts()
    if "due" in text.lower():
        return "Due today: " + ", ".join(f["due_today"]) + "."
    return f"Battery is {f['battery']}."


def full_brain(text: str) -> str:
    """Stub: the LLM with tools (memory, email, files, the PC). Plug in Ollama here."""
    return f"Working on it: {text}"


def speak(text: str) -> bytes:
    """Stub: 16 kHz 16-bit mono PCM. Plug in any TTS; here a short silence per word."""
    return b"\x00\x00" * 1600 * len(text.split())


def route(text: str) -> str:
    return "fast" if FAST.search(text) else "brain"


def handle(audio: bytes) -> tuple[dict, bytes]:
    """One turn: what the screen shows, and the speech."""
    text, score = transcribe(audio)
    if not text.strip() or score < NOISE_SCORE:
        return {"route": "none", "screen": "Didn't catch that"}, b""
    lane = route(text)
    answer = fast_lane(text) if lane == "fast" else full_brain(text)
    return {"route": lane, "screen": answer[:120]}, speak(answer)


class Hub(BaseHTTPRequestHandler):
    def do_POST(self):
        key = os.environ.get("DEVICE_KEY", "")
        sent = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if self.path != "/ask" or not key or not hmac.compare_digest(sent, key):
            self.send_error(401)
            return
        head, pcm = handle(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.end_headers()
        self.wfile.write(json.dumps(head).encode() + b"\n")   # the device draws the screen from this line...
        self.wfile.write(pcm)                                  # ...then plays the audio as it arrives


def _selftest():
    head, pcm = handle(b"what's due today")
    assert head["route"] == "fast" and "stats quiz" in head["screen"] and pcm
    assert handle(b"draft a reply to the landlord")[0]["route"] == "brain"
    assert handle(b"   ")[0]["route"] == "none"
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        ThreadingHTTPServer(("127.0.0.1", 8765), Hub).serve_forever()
