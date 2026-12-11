#!/usr/bin/env python3
"""Antigravity native PreToolUse(ask) / Stop notification sound hook."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import winsound

ASK_WAV = r"C:\Windows\Media\Windows Notify Messaging.wav"
DONE_WAV = r"C:\Windows\Media\Windows Notify Calendar.wav"
FALLBACK_WAV = r"C:\Windows\Media\chimes.wav"

STATE_FILE = Path(__file__).resolve().parent / ".sound_notify_state.json"
MUTE_FILE = Path(__file__).resolve().parent / ".sound_notify_muted"
DEBOUNCE_SECONDS = 2.0


def _pick_wav(preferred: str) -> str | None:
    if os.path.isfile(preferred):
        return preferred
    if os.path.isfile(FALLBACK_WAV):
        return FALLBACK_WAV
    return None


def _should_play_and_stamp() -> bool:
    if MUTE_FILE.exists():
        return False
    now = time.time()
    last_played = 0.0
    try:
        if STATE_FILE.is_file():
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            last_played = float(data.get("last_played_at", 0.0))
    except Exception:
        last_played = 0.0

    if (now - last_played) < DEBOUNCE_SECONDS:
        return False

    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_name(f".{STATE_FILE.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"last_played_at": now}, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, STATE_FILE)
    except Exception:
        pass
    return True


def _spawn_play(wav_path: str) -> None:
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen(
        [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--play", wav_path],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=creation_flags,
    )


def _play_now(wav_path: str) -> int:
    target = _pick_wav(wav_path)
    if not target:
        return 0
    try:
        winsound.PlaySound(target, winsound.SND_FILENAME)
    except Exception:
        pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--event", choices=("ask", "stop"))
    parser.add_argument("--play")
    args = parser.parse_args()

    if args.play:
        return _play_now(args.play)

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except Exception:
        payload = {}

    if args.event == "ask":
        try:
            wav = _pick_wav(ASK_WAV)
            if wav and _should_play_and_stamp():
                _spawn_play(wav)
        except Exception:
            pass
        print('{"decision": "allow"}')
        return 0

    if args.event == "stop":
        try:
            if payload.get("terminationReason") == "NO_TOOL_CALL" and payload.get("fullyIdle") is not False:
                wav = _pick_wav(DONE_WAV)
                if wav and _should_play_and_stamp():
                    _spawn_play(wav)
        except Exception:
            pass
        print("{}")
        return 0

    print("{}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        if "--event" in sys.argv and "ask" in sys.argv:
            print('{"decision": "allow"}')
        else:
            print("{}")
        raise SystemExit(0)
