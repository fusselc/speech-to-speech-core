# Speech-to-Speech Core

Local-first Python voice pipeline: capture, voice activity detection, faster-whisper transcription, deterministic echo response, and system TTS playback.

**Status: Phase 1 prototype.** It repeats the transcript (not an LLM assistant). Chunked capture is not streaming transcription or streaming TTS. Microphone access and a supported system voice are required.

<img src="https://img.shields.io/badge/python-3.10%2B-blue">
<a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg"></a>
<a href="https://github.com/fusselc/speech-to-speech-core/actions/workflows/ci.yml"><img src="https://github.com/fusselc/speech-to-speech-core/actions/workflows/ci.yml/badge.svg"></a>

### Quick Start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first if it is not already available.

```bash
git clone https://github.com/fusselc/speech-to-speech-core.git
cd speech-to-speech-core
uv sync --locked --dev

# Run the app
uv run --locked speech-to-speech run --model base --streaming --loop
```

Press Ctrl+C to exit. First run may download model assets; use CPU mode initially if CUDA libraries are not configured. On Linux, install PortAudio and eSpeak/eSpeak NG through your system package manager. Windows requires a usable microphone and system SAPI voice.

By default, each turn writes a WAV under `recordings/`. Transcripts and responses may appear in logs. Treat those artifacts as private. To avoid keeping recordings:

```bash
uv run --locked speech-to-speech run --no-keep-recordings
```

`--no-keep-recordings` still writes a temporary WAV for transcription, then deletes it after the turn. To delete WAV files already saved under `recordings/` and `outputs/`:

```bash
uv run --locked speech-to-speech cleanup
```

To inspect the installed command without recording audio: `uv run --locked speech-to-speech --help`.

Python 3.10 remains supported. The locked environment installs `filelock` 4.1.0 on Python 3.10 because later `filelock` releases require Python 3.11 or newer. Use Python 3.11+ if you want the patched `filelock` versions.

## CLI Reference 🧭

```bash
uv run --locked speech-to-speech run [OPTIONS]
uv run --locked speech-to-speech cleanup
```

| Flag | Type | Default | Description |
| --- | --- | --- | --- |
| `--model`, `-m` | `str` | `base` | faster-whisper model size (`tiny`, `base`, `small`, `medium`, `large`) |
| `--device`, `-d` | `auto \| cpu \| cuda` | `auto` | Preferred transcription device |
| `--streaming/--no-streaming` | `bool` | `--streaming` | Enable/disable streaming-oriented chunk capture |
| `--loop/--no-loop` | `bool` | `--loop` | Continue listening after each response |
| `--vad-sensitivity` | `float` | `0.5` | Silero VAD speech confidence threshold |
| `--keep-recordings/--no-keep-recordings` | `bool` | `--keep-recordings` | Keep or delete each turn's recorded WAV after transcription |
| `--debug/--no-debug` | `bool` | `--no-debug` | Enable debug-level logs |

Examples:

```bash
# Single turn, CPU only
uv run --locked speech-to-speech run --no-loop --device cpu

# Faster model startup and low latency on capable GPU
uv run --locked speech-to-speech run --model small --device cuda --streaming --loop

# More permissive speech detection
uv run --locked speech-to-speech run --vad-sensitivity 0.35

# Run without retaining recordings
uv run --locked speech-to-speech run --no-keep-recordings
```

## Configuration ⚙️

All tunable values live in `src/config.py`.

| Setting | Default | Description |
| --- | --- | --- |
| `SAMPLE_RATE` | `16000` | Microphone sampling rate in Hz |
| `CHANNELS` | `1` | Mono capture channel count |
| `RECORD_DURATION` | `5.0` | Max recording duration per turn (seconds) |
| `USE_STREAMING` | `True` | Toggle streaming-style chunk capture |
| `STREAMING_CHUNK_DURATION` | `0.5` | Chunk length in streaming mode (seconds) |
| `VAD_CHUNK_SECONDS` | `0.5` | Silero VAD chunk duration baseline (seconds) |
| `SILENCE_THRESHOLD` | `0.5` | VAD speech threshold (`0.0`–`1.0`) |
| `VAD_SILENCE_SECONDS` | `1.0` | Required trailing silence before finalize |
| `VAD_MIN_VOICE_CHUNKS` | `1` | Minimum voice chunks before silence stop can trigger |
| `KEEP_RECORDINGS` | `True` | Keep each turn WAV under `recordings/` after transcription |
| `WHISPER_MODEL` | `"base"` | faster-whisper model size |
| `WHISPER_DEVICE` | `"auto"` | Device preference (`auto`, `cpu`, `cuda`) |
| `LANGUAGE` | `None` | Optional language hint for transcription |
| `TTS_RATE` | `180` | pyttsx3 speaking rate |
| `TTS_ENGINE` | `"pyttsx3"` | Future-facing TTS backend selector |
| `LOOP_MODE` | `True` | Repeat turns continuously |
| `MAX_TURNS` | `0` | Loop limit (`0` means unlimited) |
| `MAX_CONSECUTIVE_FAILURES` | `5` | Stop loop mode after this many failed turns in a row |
| `FAILURE_BACKOFF_SECONDS` | `1.0` | Delay before retrying the first failed turn |
| `FAILURE_BACKOFF_MAX_SECONDS` | `8.0` | Maximum retry delay after repeated failures |

## Architecture 🏗️

```mermaid
flowchart LR
    A[AudioInput] --> B[VAD]
    B --> C[faster-whisper]
    C --> D[ResponseGenerator]
    D --> E[Synthesize]
    E --> F[Speaker]
```

Modules are intentionally isolated for easy swapping:
- `audio_input.py`
- `transcribe.py`
- `responder.py`
- `synthesize.py`
- `app.py`

## Latency

No hardware benchmark is published yet. Measure successful turns and error counts
on your own hardware with the benchmark described below. Recording duration,
transcription, and blocking system TTS all contribute to end-to-end latency.

## Hardware Recommendations 💻

These profiles are unmeasured estimates for planning. They are not published
benchmark results.

| Profile | Recommended Hardware | Notes |
| --- | --- | --- |
| Lightweight dev | 4-core CPU, 8 GB RAM | Use `tiny`/`base`, CPU mode |
| Balanced local app | 6–8 core CPU, 16 GB RAM | `base`/`small`, optional GPU |
| Low-latency power user | NVIDIA GPU (8 GB+ VRAM), 16–32 GB RAM | `small`/`medium` with CUDA |
| Heavier experimentation | NVIDIA GPU (12 GB+ VRAM), 32 GB RAM | Better for larger models and future LLM responder |

## How to Swap Components 🔌

The pipeline is designed for drop-in replacements:

1. **Swap TTS backend (`synthesize.py`)**
   - Keep `speak_text(text: str) -> None` and `save_speech(text: str) -> str`.
   - Next recommended upgrade: **Piper TTS** or **XTTS-v2**.
   - OpenVoice integration points are already documented in the module.

2. **Swap response generator (`responder.py`)**
   - Keep `ResponseGenerator` protocol and inject alternate backend.
   - Replace deterministic echo with an LLM adapter while preserving interface.

3. **Swap transcription (`transcribe.py`)**
   - Keep `transcribe_file(file_path: str) -> str`.
   - Preserve graceful fallback and error handling behavior.

4. **Adjust runtime behavior (`config.py` + CLI)**
   - Keep default values stable for backward compatibility.
   - Add new flags in `src/cli.py` before plumbing into runtime.

## Future Roadmap 🚀

- Full streaming transcripts
- Interrupt handling (barge-in)
- Voice cloning workflows
- Web UI for local/remote control

## Benchmarks 📊

Run a 10-turn latency benchmark (requires actual microphone and TTS):

```bash
uv run --locked python -m benchmarks.run_latency_benchmark
```

Optional turn override:

```bash
uv run --locked python -m benchmarks.run_latency_benchmark --turns 10
```

Only successful turns contribute to latency statistics; failed turns remain in the CSV. The benchmark uses the same recording-retention setting as the app.

Results are written to:

`benchmarks/latency_results.csv`

## Troubleshooting 🛠️

- Verify microphone permissions if recording fails.
- Repeated turn failures wait with exponential backoff and stop after `MAX_CONSECUTIVE_FAILURES` failed turns in a row.
- Install `espeak` on Linux if pyttsx3 cannot speak.
- First faster-whisper run needs network access to download model assets.
- If CUDA OOM appears, switch to smaller models or `--device cpu`.
- If VAD ends turns too early/late, tune `--vad-sensitivity`.
- Delete leftover WAV files with `uv run --locked speech-to-speech cleanup`.

## License

The source code is available under the MIT License. See [LICENSE](LICENSE).

## Contributing 🤝

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run `uv sync --locked --dev`.
2. Run validation before opening a PR:

```bash
uv run --locked ruff check .
uv run --locked black --check .
uv run --locked isort --check-only .
uv run --locked mypy src tests
uv run --locked pyright
uv run --locked pytest tests/
uv run --locked pre-commit run --all-files
```

3. Keep modules small, interfaces stable, and docs/tests updated with behavior changes.
