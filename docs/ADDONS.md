# Optional add-on packs

Junior's core does not bundle any model weights, any GPL code, or Remotion. These features are add-ons you install
yourself; Junior only calls them if you point `config.json` at them. Without them the related buttons are hidden or
return a clear "add-on not installed" message. None of these packs is published yet (TODO).

## Voice (read aloud, driving mode)

- Config: `addons.voice.path` = a directory containing `.venv/bin/python` and `kokoro_say.py`.
- Contract: `kokoro_say.py <text> <out.wav>`, voice and speed in the env vars `JR_VOICE` and `JR_SPEED`.
  Junior converts the WAV to AAC with macOS `afconvert` and caches it in `<workspace>/.tts-cache`.
- Licences: the reference setup uses kokoro-onnx (MIT) and onnxruntime (MIT), plus phonemizer (GPL-3.0-or-later) and
  espeak-ng (GPL-3.0). Because of the GPL parts it must stay a separate install, never vendored into Junior.
  Kokoro-82M weights licence: TODO.

## Image generation

- Config: `addons.image.cmd` = path to an executable.
- Contract: `<cmd> --prompt "<text>" --size 1024x1024 --out <file.png>`; exit 0 and the PNG exists on success.
- Reference setup: mflux / MLX with Z-Image-Turbo weights (weights licence: TODO). Weights are never redistributed.

## Video

- Config: `addons.video.cmd` = path to an executable.
- Contract: `<cmd> render <storyboard.json> --out <file.mp4>`; exit 0 and the MP4 exists on success. The storyboard is
  the JSON the agent writes for the `video` Make template (`app/templates/video.html` shows the format).
- Reference setup: Remotion + React, voice-over from the voice add-on.
- **Licence note:** Remotion uses the Remotion License, not an open-source licence. It is free for individuals and small
  companies, but some companies need a paid company licence. Check https://www.remotion.dev/license before using it.
  Remotion is never added to Junior's installer or dependencies.

## Jobs (scout, tracker, applications)

Not released. The core keeps two hooks for packs like this: `CHANNEL_FEEDS` in `app/server.py` (an activity feed per
channel) and `brief.sections` in `config.json` (extra sections and suggestions in the daily brief).
