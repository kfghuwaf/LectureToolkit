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
            def fake_run(args, *unused):
                self.assertIn("pcm_s16le", args)
                self.assertEqual(args[args.index("-ar") + 1], "16000")
                self.assertEqual(args[args.index("-ac") + 1], "1")
                self.assertIn(source, args)
                Path(args[-1]).write_bytes(b"mock wave")
            with patch.object(audio, "executable", return_value="ffmpeg"), patch.object(audio, '_duration', return_value=2), patch.object(audio, "_run_ffmpeg", side_effect=fake_run):
                events = []
                result = audio.extract_wav(source, Path(temp) / "출력", progress=events.append)
                self.assertEqual(result.read_bytes(), b"mock wave")
                self.assertEqual(events[-1], '음성 추출 100%')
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
            events = []
            with patch.object(audio, "executable", return_value="ffmpeg"), patch.object(audio, '_duration', return_value=2), patch.object(audio, "_run_ffmpeg", side_effect=RuntimeError("no audio")):
                with self.assertRaises(RuntimeError):
                    audio.extract_wav(source, temp, progress=events.append)
            self.assertFalse(source.with_suffix(".wav").exists())
            self.assertFalse(any('100%' in event for event in events))

    def test_real_stream_progress_before_exit(self):
        # 작은 Python 자식 프로세스로 실제 파이프/읽기 스레드를 검사한다.
        events = []
        script = "import time; print('out_time_us=500000', flush=True); time.sleep(.1); print('out_time_us=2500000', flush=True); print('out_time_us=N/A', flush=True)"
        audio._run_ffmpeg([sys.executable, '-c', script], 2, events.append, 5)
        self.assertEqual(events, ['음성 추출 0%', '음성 추출 25%', '음성 추출 99%'])

    def test_failure_after_end_is_not_completion(self):
        events = []
        script = "import sys; print('out_time_us=2000000'); print('progress=end'); print('failed encoding', file=sys.stderr); sys.exit(2)"
        with self.assertRaisesRegex(RuntimeError, 'failed encoding'):
            audio._run_ffmpeg([sys.executable, '-c', script], 2, events.append, 5)
        self.assertNotIn('음성 추출 100%', events)

    def test_silent_process_timeout(self):
        with self.assertRaisesRegex(RuntimeError, '제한 시간'):
            audio._run_ffmpeg([sys.executable, '-c', 'import time; time.sleep(30)'], 2, None, .2)

    def test_unknown_duration(self):
        import subprocess
        for value in ('N/A', 'nan', '0', '-1', 'inf'):
            with self.subTest(value=value), patch.object(audio, 'executable', return_value='ffprobe'), patch.object(audio.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, value, '')):
                events = []
                self.assertIsNone(audio._duration(Path('test.mp4'), 'ffmpeg', events.append, 2))
                self.assertIn('진행률 미정', events[0])

    def test_probe_duration_and_missing_probe(self):
        import subprocess
        with patch.object(audio, 'executable', return_value='ffprobe'), patch.object(audio.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '12.5', '')):
            self.assertEqual(audio._duration(Path('한글 영상.mp4'), 'ffmpeg', None, 2), 12.5)
        with patch.object(audio, 'executable', side_effect=FileNotFoundError):
            self.assertIsNone(audio._duration(Path('test.mp4'), 'ffmpeg', None, 2))

    def test_publish_failure_does_not_report_100(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'video.mp4'
            source.write_bytes(b'mock')
            events = []
            with patch.object(audio, 'executable', return_value='ffmpeg'), patch.object(audio, '_duration', return_value=2), patch.object(audio, '_run_ffmpeg'), patch.object(audio, 'publish', side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    audio.extract_mp3(source, temp, progress=events.append)
            self.assertNotIn('음성 추출 100%', events)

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
