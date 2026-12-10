"""Optional offline transcription. Audio is processed in memory and never written to disk."""

import base64
import binascii
import json
from pathlib import Path

MAX_SECONDS = 30
SAMPLE_RATE = 16000
MAX_PCM_BYTES = MAX_SECONDS * SAMPLE_RATE * 2
MAX_ENCODED_BYTES = ((MAX_PCM_BYTES + 2) // 3) * 4


class SpeechUnavailable(Exception):
    pass


class LocalSpeech:
    def __init__(self, model_path=None, *, model=None, recognizer_factory=None):
        self.model = model
        self.recognizer_factory = recognizer_factory
        if model_path is not None:
            if not Path(model_path).is_dir():
                raise ValueError("Speech model folder does not exist")
            try:
                from vosk import Model, KaldiRecognizer, SetLogLevel

                SetLogLevel(-1)
                self.model = Model(str(model_path))
                self.recognizer_factory = KaldiRecognizer
            except ImportError:
                raise SpeechUnavailable(
                    "Install the optional Vosk speech package to enable local transcription."
                ) from None
            except Exception:
                raise SpeechUnavailable(
                    "The local speech model could not be loaded."
                ) from None

    def status(self):
        return {
            "available": self.model is not None and self.recognizer_factory is not None,
            "engine": "local-offline",
            "sample_rate": SAMPLE_RATE,
            "max_seconds": MAX_SECONDS,
            "audio_saved": False,
            "cloud_fallback": False,
        }

    def transcribe(self, encoded, sample_rate):
        if not self.status()["available"]:
            raise SpeechUnavailable("Local transcription is not configured.")
        if type(sample_rate) is not int or sample_rate != SAMPLE_RATE:
            raise ValueError("Expected 16000 Hz audio")
        if (
            not isinstance(encoded, str)
            or not encoded
            or len(encoded) > MAX_ENCODED_BYTES
        ):
            raise ValueError("Invalid audio size")
        try:
            pcm = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("Invalid audio encoding") from None
        if len(pcm) < 3200 or len(pcm) > MAX_PCM_BYTES or len(pcm) % 2:
            raise ValueError("Expected up to 30 seconds of mono 16-bit PCM")
        try:
            recognizer = self.recognizer_factory(self.model, SAMPLE_RATE)
            parts = []
            for offset in range(0, len(pcm), 8000):
                if recognizer.AcceptWaveform(pcm[offset : offset + 8000]):
                    parts.append(json.loads(recognizer.Result()).get("text", ""))
            parts.append(json.loads(recognizer.FinalResult()).get("text", ""))
            text = " ".join(
                part.strip() for part in parts if isinstance(part, str) and part.strip()
            )
        except Exception:
            raise SpeechUnavailable(
                "The local speech engine could not finish this recording. Please retry or type your message."
            ) from None
        return {
            "text": text[:1000],
            "truncated": len(text) > 1000,
            "engine": "local-offline",
            "audio_saved": False,
        }
