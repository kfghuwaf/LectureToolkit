import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audio
import a_support


class AudioTests(unittest.TestCase):
    def test_wav_command_mock(self):
        with tempfile.TemporaryDirectory(prefix="한글 경로 ") as temp:
            source = Path(temp) / "입력 영상.mp4"
            source.write_bytes(b"mock")
            def fake_run(args, **kwargs):
                self.assertIn("pcm_s16le", args)
                self.assertEqual(args[args.index("-ar") + 1], "16000")
                self.assertEqual(args[args.index("-ac") + 1], "1")
                self.assertIn(source, args)
                Path(args[-1]).write_bytes(b"mock wave")
            with patch.object(audio, "executable", return_value="ffmpeg"), patch.object(audio, "run_command", side_effect=fake_run):
                result = audio.extract_wav(source, Path(temp) / "출력")
                self.assertEqual(result.read_bytes(), b"mock wave")
                with self.assertRaises(FileExistsError):
                    audio.extract_wav(source, result.parent)

    def test_bad_bitrate(self):
        with self.assertRaises(ValueError):
            audio.extract_mp3("missing.mp4", "unused", "999k")

    def test_missing_input(self):
        with self.assertRaises(FileNotFoundError):
            audio.extract_wav("missing.mp4", "unused")

    def test_failed_process_no_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "video.mp4"
            source.write_bytes(b"mock")
            with patch.object(audio, "executable", return_value="ffmpeg"), patch.object(audio, "run_command", side_effect=RuntimeError("no audio")):
                with self.assertRaises(RuntimeError):
                    audio.extract_wav(source, temp)
            self.assertFalse(source.with_suffix(".wav").exists())

    def test_subprocess_error_and_timeout(self):
        import subprocess
        with patch.object(a_support.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "bad input")):
            with self.assertRaisesRegex(RuntimeError, "bad input"):
                a_support.run_command(["fake"])
        with patch.object(a_support.subprocess, "run", side_effect=subprocess.TimeoutExpired([], 1)):
            with self.assertRaisesRegex(RuntimeError, "제한 시간"):
                a_support.run_command(["fake"], timeout=1)


class PublishTests(unittest.TestCase):
    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            source, target = Path(temp) / "new.mp3", Path(temp) / "saved.mp3"
            source.write_bytes(b"new")
            target.write_bytes(b"original")
            with self.assertRaises(FileExistsError):
                a_support.publish(source, target)
            self.assertEqual(target.read_bytes(), b"original")

    def test_partial_output_is_removed_on_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            source, target = Path(temp) / "new.mp3", Path(temp) / "saved.mp3"
            source.write_bytes(b"new")
            def fail_copy(reader, writer):
                writer.write(b"partial")
                raise OSError("disk error")
            with patch.object(a_support.shutil, "copyfileobj", side_effect=fail_copy):
                with self.assertRaises(OSError):
                    a_support.publish(source, target)
            self.assertFalse(target.exists())
            self.assertEqual(source.read_bytes(), b"new")


if __name__ == "__main__":
    unittest.main()
