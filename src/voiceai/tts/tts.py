from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np


@dataclass
class TTSOptions:
    engine: str = "auto"  # auto | say | pyttsx3 | piper
    rate: Optional[int] = None
    voice: Optional[str] = None
    piper_voice: Optional[str] = None  # path to .onnx


def _speak_mac_say(text: str, rate: Optional[int], voice: Optional[str], blocking: bool = False) -> bool:
    if sys.platform != "darwin" or not shutil.which("say"):
        return False
    cmd = ["say"]
    if rate:
        cmd += ["-r", str(rate)]
    if voice:
        cmd += ["-v", voice]
    cmd += [text]
    try:
        if blocking:
            subprocess.run(cmd, check=False)
        else:
            subprocess.Popen(cmd)
        return True
    except Exception:
        return False


def _speak_pyttsx3(text: str, rate: Optional[int], voice: Optional[str]) -> bool:
    try:
        import pyttsx3  # type: ignore

        engine = pyttsx3.init()
        if rate:
            try:
                engine.setProperty("rate", int(rate))
            except Exception:
                pass
        # Auto-select a German voice if available and none specified
        if not voice:
            try:
                for v in engine.getProperty("voices"):
                    name = (getattr(v, "name", "") or "").lower()
                    lang = "".join(getattr(v, "languages", []) or [])
                    if "de" in name or "german" in name or "de_DE" in lang or "de" in lang:
                        voice = v.id
                        break
            except Exception:
                pass
        if voice:
            try:
                engine.setProperty("voice", voice)
            except Exception:
                pass
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception:
        return False


def _speak_piper(text: str, model_path: str) -> bool:
    if not shutil.which("piper"):
        return False
    try:
        import sounddevice as sd  # type: ignore
    except Exception:
        return False
    # Synthesize to a temp wav, then play via sounddevice
    try:
        with tempfile.TemporaryDirectory() as td:
            wav_path = Path(td) / "tts.wav"
            cmd = [
                "piper",
                "-q",
                "-m",
                model_path,
                "-f",
                str(wav_path),
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            assert proc.stdin is not None
            proc.stdin.write(text.encode("utf-8"))
            proc.stdin.close()
            proc.wait(timeout=30)
            # play
            with wave.open(str(wav_path), "rb") as wf:
                sr = wf.getframerate()
                n_channels = wf.getnchannels()
                width = wf.getsampwidth()
                frames = wf.readframes(wf.getnframes())
                if width != 2:
                    return False
                audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
                if n_channels == 2:
                    audio = audio.reshape(-1, 2)
                sd.play(audio, sr)
                sd.wait()
            return True
    except Exception:
        return False


def speak(text: str, opts: TTSOptions, blocking: bool = False) -> None:
    text = (text or "").strip()
    if not text:
        return
    engine = (opts.engine or "auto").lower()
    # Preferred order for 'auto': piper (if model provided) -> mac say -> pyttsx3
    tried = False
    if engine in ("auto", "piper") and opts.piper_voice:
        tried = True
        if _speak_piper(text, opts.piper_voice):
            return
    if engine in ("auto", "say"):
        tried = True
        if _speak_mac_say(text, opts.rate, opts.voice, blocking=blocking):
            return
    if engine in ("auto", "pyttsx3"):
        tried = True
        if _speak_pyttsx3(text, opts.rate, opts.voice):
            return
    if not tried:
        # If a specific engine was requested but failed silently, try pyttsx3 as last resort
        _speak_pyttsx3(text, opts.rate, opts.voice)
    else:
        # Last resort: print
        print(f"[tts] {text}")
