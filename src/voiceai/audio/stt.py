from typing import Optional

import numpy as np


class WhisperSTT:
    def __init__(self, model_name: str = "small", language: Optional[str] = None):
        try:
            from faster_whisper import WhisperModel  # type: ignore
        except Exception as e:
            raise RuntimeError(
                "Missing faster-whisper. Install: pip install faster-whisper"
            ) from e
        self.model = WhisperModel(model_name)
        self.language = language

    def transcribe_pcm(self, pcm16: bytes, sample_rate: int = 16000) -> str:
        audio = np.frombuffer(pcm16, dtype=np.int16).astype("float32") / 32768.0
        if audio.size == 0:
            return ""
        segments, _info = self.model.transcribe(
            audio=audio, language=self.language, vad_filter=False
        )
        texts = [seg.text.strip() for seg in segments]
        return " ".join([t for t in texts if t])

