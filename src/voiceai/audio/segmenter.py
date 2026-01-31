import queue
import sys
import time
from typing import Optional

import numpy as np


def _require_sound_deps():
    try:
        import sounddevice  # noqa: F401
        import webrtcvad  # noqa: F401
    except Exception as e:
        raise RuntimeError(
            "Missing audio deps. Install: pip install sounddevice webrtcvad"
        ) from e


def capture_segment(
    sample_rate: int = 16000,
    vad_aggressiveness: int = 2,
    silence_ms: int = 700,
    max_segment_ms: int = 8000,
    device: Optional[int] = None,
) -> bytes:
    """Capture a single speech segment using VAD. Returns PCM16 mono bytes.

    Strategy: wait for speech start, then collect frames until trailing silence.
    """
    _require_sound_deps()
    import sounddevice as sd
    import webrtcvad

    vad = webrtcvad.Vad(vad_aggressiveness)
    block_ms = 30
    block_frames = int(sample_rate * block_ms / 1000)
    silence_blocks = int(silence_ms / block_ms)
    max_blocks = int(max_segment_ms / block_ms)

    q: "queue.Queue[np.ndarray]" = queue.Queue()

    def cb(indata, frames, time_info, status):  # noqa: ANN001
        if status:
            print(f"[audio] {status}", file=sys.stderr)
        q.put(indata.copy())

    with sd.InputStream(
        channels=1,
        samplerate=sample_rate,
        dtype="int16",
        blocksize=block_frames,
        callback=cb,
        device=device,
    ):
        voiced = False
        trailing_silence = 0
        collected: list[bytes] = []
        blocks = 0

        while True:
            block = q.get()
            blocks += 1
            pcm = block.tobytes()
            is_speech = vad.is_speech(pcm, sample_rate)

            if not voiced:
                if is_speech:
                    voiced = True
                    collected.append(pcm)
                    trailing_silence = 0
            else:
                collected.append(pcm)
                if is_speech:
                    trailing_silence = 0
                else:
                    trailing_silence += 1
                if trailing_silence >= silence_blocks or blocks >= max_blocks:
                    return b"".join(collected)


def pcm16_to_float32(pcm: bytes) -> np.ndarray:
    arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    if arr.size == 0:
        return arr
    return arr / 32768.0

