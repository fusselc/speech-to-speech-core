"""
cli.py — Typer-based command-line interface.
"""

import os
import sys
from typing import Annotated

import typer
from loguru import logger

# ---------------------------------------------------------------------------
# Path setup — allow `python src/cli.py` and package entrypoint compatibility.
# ---------------------------------------------------------------------------
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import config
from logging_config import configure_logging
from utils import delete_wav_files

cli = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Speech-to-speech pipeline CLI.",
)


@cli.callback()
def main() -> None:
    """Root CLI command group."""


def _run_app(loop_mode: bool, max_turns: int) -> None:
    """Import app lazily to avoid hardware imports during CLI bootstrap."""
    from app import run_app

    run_app(loop_mode=loop_mode, max_turns=max_turns)


@cli.command()
def run(
    model: Annotated[
        str,
        typer.Option("--model", "-m", help="Whisper model size (e.g. base, small)."),
    ] = config.WHISPER_MODEL,
    device: Annotated[
        str,
        typer.Option("--device", "-d", help="Device: auto, cpu, or cuda."),
    ] = config.WHISPER_DEVICE,
    streaming: Annotated[
        bool,
        typer.Option(
            "--streaming/--no-streaming", help="Enable streaming capture mode."
        ),
    ] = config.USE_STREAMING,
    loop: Annotated[
        bool,
        typer.Option("--loop/--no-loop", help="Repeat turns until interrupted."),
    ] = config.LOOP_MODE,
    vad_sensitivity: Annotated[
        float,
        typer.Option(
            "--vad-sensitivity",
            min=0.0,
            max=1.0,
            help="Silero speech threshold sensitivity.",
        ),
    ] = config.SILENCE_THRESHOLD,
    debug: Annotated[
        bool,
        typer.Option("--debug/--no-debug", help="Enable debug-level logs."),
    ] = False,
    keep_recordings: Annotated[
        bool,
        typer.Option(
            "--keep-recordings/--no-keep-recordings",
            help="Keep recorded WAV files after each turn.",
        ),
    ] = config.KEEP_RECORDINGS,
) -> None:
    """Run the speech-to-speech pipeline."""
    device_normalized = device.lower().strip()
    if device_normalized not in {"auto", "cpu", "cuda"}:
        raise typer.BadParameter("--device must be one of: auto, cpu, cuda")

    config.WHISPER_MODEL = model
    config.WHISPER_DEVICE = device_normalized
    config.USE_STREAMING = streaming
    config.LOOP_MODE = loop
    config.SILENCE_THRESHOLD = vad_sensitivity
    config.KEEP_RECORDINGS = keep_recordings

    configure_logging(debug=debug)
    logger.info(
        "Starting pipeline with model='{}', device='{}', streaming={}, loop={}, vad_sensitivity={:.2f}, keep_recordings={}",
        config.WHISPER_MODEL,
        config.WHISPER_DEVICE,
        config.USE_STREAMING,
        config.LOOP_MODE,
        config.SILENCE_THRESHOLD,
        config.KEEP_RECORDINGS,
    )
    _run_app(loop_mode=config.LOOP_MODE, max_turns=config.MAX_TURNS)


@cli.command()
def cleanup() -> None:
    """Delete saved recording and output WAV files."""
    configure_logging()
    recordings_removed = delete_wav_files(config.RECORDINGS_DIR)
    outputs_removed = delete_wav_files(config.OUTPUTS_DIR)
    logger.info(
        "Removed {} recording WAV file(s) and {} output WAV file(s).",
        recordings_removed,
        outputs_removed,
    )


if __name__ == "__main__":
    cli()
