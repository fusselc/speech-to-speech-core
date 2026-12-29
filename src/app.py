"""
app.py — Orchestration entry point for the speech-to-speech pipeline.
"""

import os
import sys
import time

from loguru import logger

# ---------------------------------------------------------------------------
# Path setup — allow `python src/app.py` from the project root.
# ---------------------------------------------------------------------------
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import config
from audio_input import build_recording_filepath, record_audio, save_wav
from latency_logger import LatencyLogger, LatencyTracker
from logging_config import configure_logging
from responder import generate_response
from synthesize import speak_text
from transcribe import transcribe_file
from turn_controller import TurnController
from utils import delete_file_if_exists


def _safe_total_ms(latency: LatencyLogger) -> float:
    """Compute best-effort total from recorded stage timings."""
    return latency.total_stages_ms()


def _discard_recording_if_needed(wav_path: str | None) -> None:
    """Delete a turn recording when retention is disabled."""
    if wav_path is None or config.KEEP_RECORDINGS:
        return
    if delete_file_if_exists(wav_path):
        logger.info("Deleted recording because retention is disabled: {}", wav_path)


def _failure_backoff_seconds(consecutive_failures: int) -> float:
    """Return the retry delay after *consecutive_failures* failed turns."""
    delay = config.FAILURE_BACKOFF_SECONDS * (2 ** (consecutive_failures - 1))
    return min(delay, config.FAILURE_BACKOFF_MAX_SECONDS)


def run_pipeline(latency_tracker: LatencyTracker | None = None) -> bool:
    """Execute one full speech-to-speech turn.

    Returns:
        True when the turn completed or produced an empty transcript.
        False when recording, transcription, response, or synthesis failed.
    """
    logger.info("=" * 50)
    logger.info("  Speech-to-Speech Core")
    logger.info("=" * 50)

    latency = LatencyLogger()
    wav_path: str | None = None
    try:
        try:
            samples = latency.measure("recording_ms", record_audio)
            wav_path = latency.measure(
                "save_ms", save_wav, samples, build_recording_filepath()
            )
            transcript = latency.measure("transcription_ms", transcribe_file, wav_path)
        except KeyboardInterrupt:
            raise
        except Exception:
            logger.exception("Pipeline stopped due to input/transcription error.")
            logger.error("Skipping turn safely.")
            return False

        if not transcript.strip():
            logger.warning(
                "Empty transcript detected. Skipping response and synthesis."
            )
            latency.print_summary()
            if latency_tracker is not None:
                latency_tracker.record_turn(_safe_total_ms(latency))
                latency_tracker.print_rolling_summary()
            logger.info("=" * 50)
            logger.info("  Done.")
            logger.info("=" * 50)
            return True
        logger.info("Transcript: {}", transcript)

        try:
            response = latency.measure("response_ms", generate_response, transcript)
            latency.measure("synthesis_ms", speak_text, response)
        except KeyboardInterrupt:
            raise
        except Exception:
            logger.exception("Response/TTS stage failed.")
            logger.error("Could not complete synthesis for this turn.")
            return False

        latency.print_summary()
        if latency_tracker is not None:
            total_ms = _safe_total_ms(latency)
            latency_tracker.record_turn(total_ms)
            latency_tracker.print_rolling_summary()

        logger.info("=" * 50)
        logger.info("  Done.")
        logger.info("=" * 50)
        return True
    finally:
        _discard_recording_if_needed(wav_path)


def run_app(loop_mode: bool | None = None, max_turns: int | None = None) -> None:
    """Run the pipeline, looping when enabled."""
    resolved_loop_mode = config.LOOP_MODE if loop_mode is None else loop_mode
    resolved_max_turns = config.MAX_TURNS if max_turns is None else max_turns
    controller = TurnController(
        loop_mode=resolved_loop_mode,
        max_turns=resolved_max_turns,
    )
    latency_tracker = LatencyTracker()
    consecutive_failures = 0
    if resolved_loop_mode:
        logger.info("Loop mode active. Press Ctrl+C to exit.")
        if config.KEEP_RECORDINGS:
            logger.info(
                "Recordings are kept under {}. Use --no-keep-recordings or "
                "`speech-to-speech cleanup` to avoid retaining them.",
                config.RECORDINGS_DIR,
            )
        else:
            logger.info("Recording retention is disabled for this session.")
    try:
        while controller.should_continue():
            if controller.turn_count > 0:
                logger.info("-" * 50)
            succeeded = run_pipeline(latency_tracker=latency_tracker)
            controller.mark_turn_completed()
            if succeeded:
                consecutive_failures = 0
                continue

            consecutive_failures += 1
            if not controller.should_continue():
                break
            if consecutive_failures >= config.MAX_CONSECUTIVE_FAILURES:
                logger.error(
                    "Stopping after {} consecutive failed turns.",
                    consecutive_failures,
                )
                break

            delay = _failure_backoff_seconds(consecutive_failures)
            logger.warning(
                "Turn failed; retrying in {:.1f}s ({}/{} consecutive failures).",
                delay,
                consecutive_failures,
                config.MAX_CONSECUTIVE_FAILURES,
            )
            time.sleep(delay)
    except KeyboardInterrupt:
        logger.info("Exiting gracefully. Goodbye!")


if __name__ == "__main__":
    configure_logging()
    run_app()
