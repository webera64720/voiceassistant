from __future__ import annotations

import os
import shutil
import subprocess
import sys


def beep(freq: int = 880, ms: int = 120, volume: float = 0.2, sample_rate: int = 16000) -> None:
    """Play a short system beep without engaging audio libraries to avoid I/O conflicts."""
    # Platform-specific lightweight beeps
    try:
        if sys.platform == "darwin":
            # Use system beep (non-blocking)
            if shutil.which("osascript"):
                subprocess.Popen(["osascript", "-e", "beep 1"])  # type: ignore[arg-type]
                return
            if os.path.exists("/System/Library/Sounds/Pop.aiff") and shutil.which("afplay"):
                subprocess.Popen(["afplay", "/System/Library/Sounds/Pop.aiff"])  # type: ignore[arg-type]
                return
        elif sys.platform.startswith("win"):
            try:
                import winsound  # type: ignore

                winsound.Beep(int(freq), int(ms))
                return
            except Exception:
                pass
        else:
            # Linux/BSD
            if shutil.which("paplay") and os.path.exists("/usr/share/sounds/freedesktop/stereo/bell.oga"):
                subprocess.Popen(["paplay", "/usr/share/sounds/freedesktop/stereo/bell.oga"])  # type: ignore[arg-type]
                return
            if shutil.which("canberra-gtk-play"):
                subprocess.Popen(["canberra-gtk-play", "-i", "dialog-information"])  # type: ignore[arg-type]
                return
            if shutil.which("aplay") and os.path.exists("/usr/share/sounds/alsa/Front_Center.wav"):
                subprocess.Popen(["aplay", "/usr/share/sounds/alsa/Front_Center.wav"])  # type: ignore[arg-type]
                return
    except Exception:
        pass

    # simple fallback (may be inaudible depending on terminal)
    try:
        sys.stdout.write("\a")
        sys.stdout.flush()
    except Exception:
        pass
