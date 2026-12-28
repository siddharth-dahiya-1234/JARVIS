# JARVIS Voice and Audio Design

## Audio pipeline
Capture device -> format/resampling -> local wake/VAD -> session activation -> audio stream -> speech/agent processing -> TTS stream -> playback -> barge-in monitor.

## Standby state
- Wake-word detection is local.
- No audio is sent to a cloud service before explicit activation.
- User can disable wake-word mode and use push-to-talk.
- Visible microphone status and mute control are mandatory.
- Buffer length is short and bounded; discarded audio is not persisted by default.

## Active session
- VAD determines speech boundaries.
- Streaming transport keeps UI responsive.
- Partial transcripts may be displayed with an explicit provisional state.
- Tool execution runs in backend; voice session receives task state via events.
- Barge-in immediately stops or fades TTS and switches to listening.
- Session timeout and reconnect behavior are configurable.

## Provider adapters
- Realtime speech-to-speech adapter.
- Chained STT -> text orchestration -> TTS adapter.
- Offline STT and TTS adapter.
- Offline local model adapter.
The chosen transport (WebRTC/WebSocket) depends on the desktop WebView integration and trusted backend topology; keep it behind the adapter.

## Wake-word quality
Wake-word recognition is probabilistic. Thresholds trade missed activations against false triggers. Benchmark on target microphone, room acoustics, speakers, music and background noise. Record aggregate metrics only unless user opts to retain audio. Provide threshold control, refractory period, false-trigger feedback and push-to-talk.

## Device management
Support microphone/speaker enumeration, default-device changes, hot-plug, device disconnect recovery, sample rate/channel negotiation, output routing and audio-level diagnostics.

## Acceptance tests
- No cloud audio before activation.
- Wake detector can be paused/muted.
- Push-to-talk works if wake model missing.
- Barge-in interrupts speech.
- Device removal does not crash the backend.
- Realtime provider outage can fall back or explain unavailable.
- Audio and transcript retention follow user settings.