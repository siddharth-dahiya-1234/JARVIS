import { useEffect, useRef, useState } from "react";
import { Mic, MicOff } from "lucide-react";

const API = "http://127.0.0.1:8765/api/v1";

type Props = {
  sessionToken: string | null;
  disabled?: boolean;
  onTranscript: (text: string) => void;
};

export default function VoiceControls({ sessionToken, disabled = false, onTranscript }: Props) {
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const chunks = useRef<Blob[]>([]);
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => () => {
    if (recorder.current && recorder.current.state !== "inactive") {
      recorder.current.onstop = null;
      recorder.current.stop();
    }
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
  }, []);

  async function startRecording() {
    if (!sessionToken || disabled || recording || busy) return;
    setError("");
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
        throw new Error("Microphone recording is not supported by this WebView.");
      }
      const media = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      stream.current = media;
      const mimeType = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"]
        .find(type => MediaRecorder.isTypeSupported(type));
      const instance = new MediaRecorder(media, mimeType ? { mimeType } : undefined);
      chunks.current = [];
      instance.ondataavailable = event => {
        if (event.data.size > 0) chunks.current.push(event.data);
      };
      instance.onerror = () => setError("The microphone recording failed.");
      instance.onstop = () => {
        const blob = new Blob(chunks.current, { type: instance.mimeType || "audio/webm" });
        const extension = blob.type.includes("mp4") ? "m4a" : "webm";
        stream.current?.getTracks().forEach(track => track.stop());
        stream.current = null;
        if (blob.size > 0) void transcribe(blob, extension);
        else setError("No audio was captured.");
      };
      recorder.current = instance;
      instance.start(250);
      setRecording(true);
    } catch (err) {
      stream.current?.getTracks().forEach(track => track.stop());
      stream.current = null;
      setError(err instanceof Error ? err.message : "Could not start microphone recording.");
    }
  }

  function stopRecording() {
    if (recorder.current?.state === "recording") {
      recorder.current.stop();
    }
    setRecording(false);
  }

  async function transcribe(blob: Blob, extension: string) {
    if (!sessionToken) return;
    setBusy(true);
    setError("");
    try {
      const body = new FormData();
      body.append("audio", blob, `jarvis-recording.${extension}`);
      const response = await fetch(`${API}/voice/transcribe`, {
        method: "POST",
        headers: { "X-Jarvis-Session": sessionToken },
        body,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Speech recognition failed.");
      if (!data.text?.trim()) throw new Error("No speech was detected. Try speaking a little closer to the microphone.");
      onTranscript(data.text.trim());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Speech recognition failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="voice-controls">
      <button
        type="button"
        className={recording ? "voice-button recording" : "voice-button"}
        disabled={disabled || busy || !sessionToken}
        onClick={() => recording ? stopRecording() : void startRecording()}
        title={!sessionToken ? "Unlock the Security Console to use voice" : recording ? "Stop recording" : "Start push-to-talk recording"}
        aria-label={recording ? "Stop recording" : "Start voice recording"}
      >
        {recording ? <MicOff size={15}/> : <Mic size={15}/>}
        {recording ? "Stop" : busy ? "Transcribing..." : "Speak"}
      </button>
      <span className="voice-hint">{!sessionToken ? "Unlock security to enable local voice" : recording ? "Listening · press Stop when finished" : "Local speech recognition"}</span>
      {error && <span className="voice-error" role="alert">{error}</span>}
    </div>
  );
}

export function speakWithSystemVoice(text: string) {
  if (!("speechSynthesis" in window) || !text.trim()) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1;
  utterance.pitch = 1;
  window.speechSynthesis.speak(utterance);
}
