"""
tests/test_utils.py — Unit tests for src/utils.py.

Tests cover the two public helpers without requiring any audio hardware
or heavy ML libraries.
"""

import os
import re
import sys

# Make src/ importable when running pytest from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from utils import (
    delete_file_if_exists,
    delete_wav_files,
    ensure_dir,
    timestamped_filename,
)


class TestEnsureDir:
    def test_creates_new_directory(self, tmp_path):
        new_dir = str(tmp_path / "new_folder")
        assert not os.path.exists(new_dir)
        result = ensure_dir(new_dir)
        assert os.path.isdir(new_dir)

    def test_returns_path(self, tmp_path):
        target = str(tmp_path / "return_check")
        result = ensure_dir(target)
        assert result == target

    def test_existing_directory_does_not_raise(self, tmp_path):
        existing = str(tmp_path)
        # Should not raise even though the directory already exists
        ensure_dir(existing)

    def test_creates_nested_directories(self, tmp_path):
        nested = str(tmp_path / "a" / "b" / "c")
        ensure_dir(nested)
        assert os.path.isdir(nested)


class TestTimestampedFilename:
    def test_contains_prefix(self):
        name = timestamped_filename("recording", "wav")
        assert name.startswith("recording_")

    def test_contains_extension(self):
        name = timestamped_filename("recording", "wav")
        assert name.endswith(".wav")

    def test_matches_expected_pattern(self):
        name = timestamped_filename("response", "mp3")
        # Expected pattern: response_YYYYMMDD_HHMMSS.mp3
        pattern = r"^response_\d{8}_\d{6}\.mp3$"
        assert re.match(pattern, name), f"Unexpected filename: {name}"

    def test_two_calls_differ(self):
        import time

        name1 = timestamped_filename("test", "wav")
        time.sleep(1.1)  # Ensure the second is different
        name2 = timestamped_filename("test", "wav")
        assert name1 != name2

    def test_no_directory_component(self):
        name = timestamped_filename("rec", "wav")
        assert os.sep not in name


class TestDeleteFileIfExists:
    def test_removes_existing_file(self, tmp_path):
        target = tmp_path / "clip.wav"
        target.write_bytes(b"wav")
        assert delete_file_if_exists(str(target)) is True
        assert not target.exists()

    def test_missing_file_returns_false(self, tmp_path):
        assert delete_file_if_exists(str(tmp_path / "missing.wav")) is False


class TestDeleteWavFiles:
    def test_removes_only_wav_files(self, tmp_path):
        (tmp_path / "keep.txt").write_text("keep", encoding="utf-8")
        (tmp_path / ".gitkeep").write_text("", encoding="utf-8")
        (tmp_path / "one.wav").write_bytes(b"a")
        (tmp_path / "two.wav").write_bytes(b"b")

        removed = delete_wav_files(str(tmp_path))

        assert removed == 2
        assert not (tmp_path / "one.wav").exists()
        assert not (tmp_path / "two.wav").exists()
        assert (tmp_path / "keep.txt").exists()
        assert (tmp_path / ".gitkeep").exists()

    def test_missing_directory_returns_zero(self, tmp_path):
        assert delete_wav_files(str(tmp_path / "missing")) == 0
