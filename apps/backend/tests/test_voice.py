from pathlib import Path

from fastapi.testclient import TestClient

from jarvis.app import app, settings, voice_service
from jarvis.voice import VoiceUnavailable


def test_voice_status_is_explicit():
    with TestClient(app) as client:
        response = client.get("/api/v1/voice/status")
        assert response.status_code == 200
        body = response.json()
        assert body["speech_to_text"] in {"READY", "NOT_INSTALLED"}
        assert body["text_to_speech"] == "BROWSER_NATIVE"
        assert "model_loaded" in body


def test_voice_transcription_requires_local_session(monkeypatch):
    monkeypatch.setattr(settings, "local_token", "voice-session-token-123456789")
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/voice/transcribe",
            files={"audio": ("sample.webm", b"audio bytes", "audio/webm")},
        )
        assert response.status_code == 401


def test_voice_transcription_uses_local_service_and_removes_temp_file(monkeypatch):
    monkeypatch.setattr(settings, "local_token", "voice-session-token-123456789")
    observed = {}

    def fake_transcribe(audio_path: Path, language=None):
        observed["path"] = audio_path
        observed["bytes"] = audio_path.read_bytes()
        observed["language"] = language
        return {
            "text": "Open my project dashboard",
            "language": "en",
            "language_probability": 0.99,
            "segments": [{"start": 0.0, "end": 1.4, "text": "Open my project dashboard"}],
            "model": "test-model",
        }

    monkeypatch.setattr(voice_service, "transcribe", fake_transcribe)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/voice/transcribe?language=en",
            headers={"X-Jarvis-Session": "voice-session-token-123456789"},
            files={"audio": ("recording.webm", b"fake-webm-audio", "audio/webm")},
        )
        assert response.status_code == 200
        assert response.json()["text"] == "Open my project dashboard"
        assert observed["bytes"] == b"fake-webm-audio"
        assert observed["language"] == "en"
        assert not observed["path"].exists()


def test_voice_transcription_rejects_unsupported_and_empty_audio(monkeypatch):
    monkeypatch.setattr(settings, "local_token", "voice-session-token-123456789")
    headers = {"X-Jarvis-Session": "voice-session-token-123456789"}
    with TestClient(app) as client:
        unsupported = client.post(
            "/api/v1/voice/transcribe",
            headers=headers,
            files={"audio": ("recording.exe", b"not audio", "application/octet-stream")},
        )
        assert unsupported.status_code == 415

        empty = client.post(
            "/api/v1/voice/transcribe",
            headers=headers,
            files={"audio": ("recording.wav", b"", "audio/wav")},
        )
        assert empty.status_code == 422


def test_voice_transcription_enforces_upload_limit(monkeypatch):
    monkeypatch.setattr(settings, "local_token", "voice-session-token-123456789")
    monkeypatch.setattr(settings, "max_voice_upload_mb", 1)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/voice/transcribe",
            headers={"X-Jarvis-Session": "voice-session-token-123456789"},
            files={"audio": ("recording.wav", b"x" * (1024 * 1024 + 1), "audio/wav")},
        )
        assert response.status_code == 413


def test_voice_transcription_reports_missing_optional_runtime(monkeypatch):
    monkeypatch.setattr(settings, "local_token", "voice-session-token-123456789")

    def unavailable(audio_path: Path, language=None):
        raise VoiceUnavailable("Install the optional voice dependencies.")

    monkeypatch.setattr(voice_service, "transcribe", unavailable)
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/voice/transcribe",
            headers={"X-Jarvis-Session": "voice-session-token-123456789"},
            files={"audio": ("recording.wav", b"audio bytes", "audio/wav")},
        )
        assert response.status_code == 503
        assert "optional voice dependencies" in response.json()["detail"]
