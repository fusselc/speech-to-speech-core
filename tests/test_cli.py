"""
tests/test_cli.py — Unit tests for Typer CLI.
"""

import os
import sys
from unittest.mock import patch

from typer.testing import CliRunner

# Make src/ importable when running pytest from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

runner = CliRunner()


def test_run_command_applies_runtime_options():
    import cli

    with (
        patch("cli._run_app") as mock_run_app,
        patch("cli.configure_logging"),
    ):
        result = runner.invoke(
            cli.cli,
            [
                "run",
                "--model",
                "small",
                "--device",
                "cpu",
                "--streaming",
                "--loop",
                "--vad-sensitivity",
                "0.7",
            ],
        )

    assert result.exit_code == 0
    mock_run_app.assert_called_once()


def test_run_command_rejects_invalid_device():
    import cli

    result = runner.invoke(cli.cli, ["run", "--device", "tpu"])
    assert result.exit_code != 0
    assert "auto, cpu, cuda" in (result.stdout + result.stderr)


def test_run_command_can_disable_recording_retention():
    import cli
    import config

    original = config.KEEP_RECORDINGS
    try:
        with (
            patch("cli._run_app") as mock_run_app,
            patch("cli.configure_logging"),
        ):
            result = runner.invoke(cli.cli, ["run", "--no-keep-recordings"])

        assert result.exit_code == 0
        mock_run_app.assert_called_once()
        assert config.KEEP_RECORDINGS is False
    finally:
        config.KEEP_RECORDINGS = original


def test_cleanup_command_deletes_saved_wav_files(tmp_path):
    import cli

    recordings_dir = tmp_path / "recordings"
    outputs_dir = tmp_path / "outputs"
    recordings_dir.mkdir()
    outputs_dir.mkdir()
    (recordings_dir / "turn.wav").write_bytes(b"rec")
    (outputs_dir / "reply.wav").write_bytes(b"out")
    (recordings_dir / ".gitkeep").write_text("", encoding="utf-8")

    with (
        patch("cli.configure_logging"),
        patch("cli.config.RECORDINGS_DIR", str(recordings_dir)),
        patch("cli.config.OUTPUTS_DIR", str(outputs_dir)),
    ):
        result = runner.invoke(cli.cli, ["cleanup"])

    assert result.exit_code == 0
    assert not (recordings_dir / "turn.wav").exists()
    assert not (outputs_dir / "reply.wav").exists()
    assert (recordings_dir / ".gitkeep").exists()
