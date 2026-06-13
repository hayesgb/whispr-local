# Voice Input MCP — Claude Code Handoff

## Context
This is a local MCP server (`server.py`) exposing a single `listen` tool:
records mic audio via `sox` and transcribes it with `whisper.cpp`, for use as
voice input to Gemini CLI on a Gen 1 Apple Silicon (M1) MacBook Pro.

The Python server code is complete. What remains is environment setup, build,
testing, and Gemini CLI registration — all of which need to run on the target
Mac, not in this sandbox.

## Tasks for Claude Code

1. **Install dependencies**
   - `brew install sox`
   - `pip3 install mcp[cli] pydantic --break-system-packages`

2. **Build whisper.cpp with small.en + Core ML**
   - Clone `https://github.com/ggerganov/whisper.cpp` to `~/whisper.cpp`
   - Download `small.en` model: `bash ./models/download-ggml-model.sh small.en`
   - `make`
   - Install Core ML conversion deps: `pip3 install ane_transformers openai-whisper coremltools --break-system-packages`
   - Run `./models/generate-coreml-model.sh small.en`
   - Verify `models/ggml-small.en-encoder.mlmodelc` exists alongside the `.bin`

3. **Verify mic permissions**
   - Confirm Terminal/iTerm has microphone access in System Settings >
     Privacy & Security > Microphone (may require a manual user step —
     prompt the user if so)

4. **Test the MCP server standalone**
   - `npx @modelcontextprotocol/inspector python3 server.py`
   - Confirm `listen` tool appears and a test recording transcribes correctly
   - Tune `silence_threshold` / `silence_duration` defaults in `server.py` if
     `mode="silence"` cuts off too early/late based on real testing

5. **Register with Gemini CLI**
   - Add the `voice-input` server to `~/.gemini/settings.json` per the
     README's `mcpServers` config block, with correct absolute paths to
     `WHISPER_CPP_BIN` (likely `~/whisper.cpp/build/bin/whisper-cli` or
     `~/whisper.cpp/main` depending on build layout) and `WHISPER_MODEL`
     (`~/whisper.cpp/models/ggml-small.en.bin`)
   - Consider adding `listen` to auto-approved tools for smooth push-to-talk

6. **End-to-end test**
   - Run: `gemini "Call the listen tool with mode=silence, then treat the
     transcribed text as my next request."`
   - Speak a test instruction, confirm Gemini transcribes and acts on it

## Possible follow-ups (not required, discuss with user)
- Hotkey/Hammerspoon binding to trigger the above command via tmux send-keys
  to an existing Gemini CLI session
- Bumping to `medium.en` if `small.en` accuracy is insufficient (slower on M1)

## Files
- `server.py` — MCP server implementation (complete, no changes expected
  unless silence-detection tuning is needed)
- `README.md` — full setup docs and Gemini CLI config example
