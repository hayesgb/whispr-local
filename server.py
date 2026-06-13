#!/usr/bin/env python3
"""
Voice input MCP server for Gemini CLI on macOS.

Exposes one tool:
  - listen: record audio from the mic and transcribe it with whisper.cpp

Requires:
  - sox (brew install sox)            -> provides `rec` for recording
  - whisper.cpp built with a model     -> https://github.com/ggerganov/whisper.cpp

Configure via environment variables (set these in your Gemini CLI MCP config):
  WHISPER_CPP_BIN   - path to whisper.cpp's `main` (or `whisper-cli`) binary
  WHISPER_MODEL     - path to the ggml model file (e.g. ggml-base.en.bin)
"""

import os
import subprocess
import tempfile
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from pydantic import Field

mcp = FastMCP("voice-input")

WHISPER_CPP_BIN = os.environ.get("WHISPER_CPP_BIN", "whisper-cli")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "")


def _check_whisper_model() -> str | None:
    if not WHISPER_MODEL:
        return (
            "WHISPER_MODEL is not set. Set it to the path of a ggml model file "
            "(e.g. /path/to/whisper.cpp/models/ggml-base.en.bin)."
        )
    if not Path(WHISPER_MODEL).exists():
        return f"WHISPER_MODEL path does not exist: {WHISPER_MODEL}"
    return None


@mcp.tool(
    annotations={"readOnlyHint": True, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
def listen(
    mode: str = Field(
        default="duration",
        description="Recording mode: 'duration' records for a fixed time, 'silence' records until silence is detected.",
    ),
    duration_seconds: float = Field(
        default=5.0,
        description="Max recording length in seconds. Used as the fixed length in 'duration' mode, and as a safety cap in 'silence' mode.",
    ),
    silence_threshold: str = Field(
        default="2%",
        description="Silence amplitude threshold for 'silence' mode (sox percentage, e.g. '2%'). Lower = more sensitive.",
    ),
    silence_duration: float = Field(
        default=1.0,
        description="How many seconds of silence end the recording in 'silence' mode.",
    ),
) -> str:
    """Record audio from the default microphone and transcribe it to text using a local whisper.cpp model.

    Use this to get spoken input from the user. In 'duration' mode it records for a fixed
    number of seconds. In 'silence' mode it starts recording immediately and stops once the
    user has paused speaking (or after duration_seconds, whichever comes first).

    Returns the transcribed text, or an error message if recording/transcription failed.
    """
    err = _check_whisper_model()
    if err:
        return f"Error: {err}"

    if mode not in ("duration", "silence"):
        return "Error: mode must be 'duration' or 'silence'."

    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = Path(tmpdir) / "input.wav"

        rec_cmd = ["rec", "-q", "-r", "16000", "-c", "1", "-b", "16", str(wav_path)]
        if mode == "duration":
            rec_cmd += ["trim", "0", str(duration_seconds)]
        else:
            # Start recording immediately (above threshold), then stop once
            # `silence_duration` seconds of audio falls below `silence_threshold`.
            rec_cmd += [
                "silence",
                "1", "0.1", silence_threshold,
                "1", str(silence_duration), silence_threshold,
            ]
            # duration_seconds acts as a hard safety cap via subprocess timeout below.

        try:
            subprocess.run(rec_cmd, check=True, capture_output=True, timeout=duration_seconds + 5)
        except subprocess.CalledProcessError as e:
            return f"Error: recording failed: {e.stderr.decode(errors='ignore')}"
        except subprocess.TimeoutExpired:
            return "Error: recording timed out."
        except FileNotFoundError:
            return "Error: 'rec' command not found. Install sox with `brew install sox`."

        if not wav_path.exists() or wav_path.stat().st_size == 0:
            return "Error: no audio was recorded."

        whisper_cmd = [
            WHISPER_CPP_BIN,
            "-m", WHISPER_MODEL,
            "-f", str(wav_path),
            "-nt",  # no timestamps
            "-otxt",
            "-of", str(Path(tmpdir) / "out"),
        ]

        try:
            subprocess.run(whisper_cmd, check=True, capture_output=True, timeout=120)
        except subprocess.CalledProcessError as e:
            return f"Error: whisper.cpp failed: {e.stderr.decode(errors='ignore')}"
        except subprocess.TimeoutExpired:
            return "Error: transcription timed out."
        except FileNotFoundError:
            return (
                f"Error: whisper binary not found at '{WHISPER_CPP_BIN}'. "
                "Set WHISPER_CPP_BIN to the full path of whisper.cpp's main/whisper-cli binary."
            )

        out_txt = Path(tmpdir) / "out.txt"
        if not out_txt.exists():
            return "Error: whisper.cpp did not produce output."

        text = out_txt.read_text().strip()
        return text if text else "(no speech detected)"


if __name__ == "__main__":
    mcp.run(transport="stdio")
