---
name: n95-audio-01
description: Transcribe short spoken WAV audio clips (clean or noisy phone-line speech) with an audio quality gate so deterministic scripts extract structured logs across 9 audio-omni workflows and refuse unusable audio.
---

# n95-audio-01

Listen to the attached audio clip and output ONE compact single-line JSON object with exact keys `heard` and `quality` (no markdown, no prose):

- `heard`: exact verbatim spoken words (empty string `""` if no speech is audible). Never invent or guess words.
- `quality`: one of:
  - `"clear_speech"` when intelligible human speech is present and complete (all spoken fields heard),
  - `"no_speech_silence"` when the clip is silent or has no audible speech,
  - `"static_or_noise"` when the clip is mostly static, hiss, waterfall, or heavy noise drowning out speech,
  - `"cut_off_incomplete"` when speech is abruptly cut off mid-phrase before fields finish.

Preserve exact spoken numbers, digit sequences (do not round or swap similar-sounding digits like 14/40 or 15/50), dollar amounts (e.g. `$24.50`), units (`pounds`/`kilograms`), dates, times, and names verbatim in `heard` even under phone-line filtering, reverb, or background noise.
An audited script parses `heard` and `quality` into the final structured log deterministically.
