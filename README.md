# voice-input-mcp

Local MCP server giving Gemini CLI a `listen` tool: mic → whisper.cpp → text.

## Setup

```bash
# 1. Dependencies
brew install sox
pip3 install mcp[cli] pydantic --break-system-packages

# 2. whisper.cpp (if not already installed)
git clone https://github.com/ggerganov/whisper.cpp ~/whisper.cpp
cd ~/whisper.cpp
bash ./models/download-ggml-model.sh small.en
make
# binary will be at ~/whisper.cpp/main (older) or ~/whisper.cpp/build/bin/whisper-cli (newer)

# 3. (Recommended on M1) Core ML acceleration for small.en
#    Requires Xcode command line tools + python deps for the conversion script.
pip3 install ane_transformers openai-whisper coremltools --break-system-packages
./models/generate-coreml-model.sh small.en
# This produces models/ggml-small.en-encoder.mlmodelc alongside the .bin file.
# whisper.cpp automatically uses the Core ML encoder if it's present next to the model.
```

### Model choice on M1

- `base.en` — fastest, real-time, but weaker on technical/jargon terms.
- `small.en` (recommended, with Core ML) — best accuracy/latency balance for
  push-to-talk dictation of technical content on a Gen 1 M1.
- `medium.en` — noticeably slower without Core ML; usable but less snappy.
- `large-v3` — too slow for interactive use on M1; batch use only.

## Gemini CLI config

Add to your Gemini CLI MCP server config (e.g. `~/.gemini/settings.json`):

```json
{
  "mcpServers": {
    "voice-input": {
      "command": "python3",
      "args": ["/absolute/path/to/voice-input-mcp/server.py"],
      "env": {
        "WHISPER_CPP_BIN": "/Users/you/whisper.cpp/build/bin/whisper-cli",
        "WHISPER_MODEL": "/Users/you/whisper.cpp/models/ggml-small.en.bin"
      }
    }
  }
}
```

## Usage from Gemini CLI

Once registered, the `listen` tool is available to Gemini but won't run unless
you ask for it. Two ways to trigger it:

**1. Explicit (recommended for reliability)**

```bash
gemini "Call the listen tool with mode=silence, then treat the transcribed text as my next request."
```

This records until you pause speaking, transcribes it, and Gemini acts on the
result — all in one invocation.

**2. Implicit**

You can also just say "use voice input" or similar in a prompt and let Gemini
decide to call `listen` — less predictable, so the explicit form above is
better for a repeatable workflow (e.g. a hotkey binding).

**Approval mode:** if your Gemini CLI approval settings require confirming
each tool call, you'll be prompted the first time `listen` runs. For a smooth
push-to-talk feel, consider adding `listen` to your auto-approved tools.

## Tool

`listen(mode, duration_seconds, silence_threshold, silence_duration)` — records
from the default mic and returns transcribed text.
- `mode="duration"`: records exactly `duration_seconds` (default 5s).
- `mode="silence"`: records until `silence_duration` seconds of quiet, capped
  at `duration_seconds`.

## Test standalone

```bash
npx @modelcontextprotocol/inspector python3 server.py
```

## Notes

- stdio-based, runs locally per Gemini CLI session — no network exposure.
- `rec` (from sox) needs Terminal/iTerm to have microphone permission in
  System Settings > Privacy & Security > Microphone.
- If `silence` mode cuts off too early/late, tune `silence_threshold`
  (try `1%`–`5%`) and `silence_duration`.
