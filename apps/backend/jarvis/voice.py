import importlib.util
import threading
from pathlib import Path


class VoiceUnavailable(RuntimeError):
    pass


class VoiceTranscriptionError(RuntimeError):
    pass


class VoiceService:
    """Lazy local Whisper transcription. Model weights are downloaded only on first use."""

    def __init__(self, model_name: str = "base", model_dir: Path | None = None):
        self.model_name = model_name
        self.model_dir = model_dir
        self._model = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def status(self) -> dict:
        return {
            "speech_to_text": "READY" if self.available else "NOT_INSTALLED",
            "text_to_speech": "BROWSER_NATIVE",
            "model": self.model_name,
            "model_loaded": self._model is not None,
            "runtime": "faster-whisper" if self.available else None,
        }

    def _get_model(self):
        if self._model is not None:
            return self._model
        if not self.available:
            raise VoiceUnavailable(
                "Local speech recognition is not installed. Install JARVIS with the voice extra."
            )
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from faster_whisper import WhisperModel

                self._model = WhisperModel(
                    self.model_name,
                    device="cpu",
                    compute_type="int8",
                    download_root=str(self.model_dir) if self.model_dir else None,
                )
            except Exception as exc:
                raise VoiceUnavailable(
                    "The local speech model could not be initialized. Check model download and disk space."
                ) from exc
        return self._model

    def transcribe(self, audio_path: Path, language: str | None = None) -> dict:
        model = self._get_model()
        try:
            segments, info = model.transcribe(
                str(audio_path),
                language=language,
                beam_size=5,
                vad_filter=True,
            )
            parts = []
            for segment in segments:
                text = segment.text.strip()
                if text:
                    parts.append({
                        "start": round(float(segment.start), 3),
                        "end": round(float(segment.end), 3),
                        "text": text,
                    })
            transcript = " ".join(part["text"] for part in parts).strip()
            return {
                "text": transcript,
                "language": getattr(info, "language", None),
                "language_probability": getattr(info, "language_probability", None),
                "segments": parts,
                "model": self.model_name,
            }
        except VoiceUnavailable:
            raise
        except Exception as exc:
            raise VoiceTranscriptionError(
                "The audio could not be transcribed. Check that the recording is valid and try again."
            ) from exc
