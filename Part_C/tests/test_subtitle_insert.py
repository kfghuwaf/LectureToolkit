import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import subtitle_insert as module


class InsertTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.video = self.root / '영상 파일.mp4'
        self.srt = self.root / '한글 자막.srt'
        self.out = self.root / '결과 영상.mp4'
        self.video.write_bytes(b'mock video')
        self.srt.write_text('1\n00:00:01,000 --> 00:00:02,000\n안녕하세요\n', encoding='utf-8-sig')

    def fake_run(self, cmd, **kwargs):
        work = kwargs['cwd']
        self.assertIn('안녕하세요', (work / 'subtitle.srt').read_text(encoding='utf-8'))
        self.assertFalse((work / 'subtitle.srt').read_bytes().startswith(b'\xef\xbb\xbf'))
        self.assertIn(str(self.video.resolve()), cmd)
        self.assertIn('0:a:0?', cmd)
        self.assertIn('subtitles=filename=subtitle.srt', cmd[cmd.index('-vf') + 1])
        Path(cmd[-1]).write_bytes(b'mock result')
        return type('Result', (), {'returncode': 0})()

    @patch.object(module, '_find_ffmpeg', return_value='ffmpeg.exe')
    def test_success_and_progress(self, find):
        messages = []
        with patch.object(module.subprocess, 'run', side_effect=self.fake_run):
            result = module.insert_subtitles(self.video, self.srt, self.out, progress=messages.append)
        self.assertEqual(result, self.out.resolve())
        self.assertEqual(result.read_bytes(), b'mock result')
        self.assertEqual(self.video.read_bytes(), b'mock video')
        self.assertEqual(len(messages), 2)
        self.assertFalse(list(self.root.glob('lecturetoolkit_ffmpeg_*')))

    def test_missing_video(self):
        with self.assertRaises(FileNotFoundError):
            module.insert_subtitles(self.root / 'missing.mp4', self.srt, self.out)

    def test_invalid_srt(self):
        self.srt.write_text('invalid', encoding='utf-8')
        with self.assertRaises(ValueError):
            module.insert_subtitles(self.video, self.srt, self.out)

    def test_overwrite(self):
        self.out.write_bytes(b'old')
        with self.assertRaises(FileExistsError):
            module.insert_subtitles(self.video, self.srt, self.out)
        self.assertEqual(self.out.read_bytes(), b'old')

    def test_missing_ffmpeg(self):
        with self.assertRaises(FileNotFoundError):
            module.insert_subtitles(self.video, self.srt, self.out, ffmpeg=self.root / 'missing.exe')

    @patch.object(module, '_find_ffmpeg', return_value='ffmpeg.exe')
    def test_engine_failure(self, find):
        with patch.object(module.subprocess, 'run') as run:
            run.return_value.returncode = 1
            run.return_value.stderr = 'error'
            with self.assertRaises(RuntimeError):
                module.insert_subtitles(self.video, self.srt, self.out)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob('lecturetoolkit_ffmpeg_*')))

    @patch.object(module, '_find_ffmpeg', return_value='ffmpeg.exe')
    def test_default_output(self, find):
        with patch.object(module, 'DEFAULT_OUTPUT', self.root / 'output'), \
             patch.object(module.subprocess, 'run', side_effect=self.fake_run):
            result = module.insert_subtitles(self.video, self.srt)
        self.assertEqual(result, self.root / 'output' / '영상 파일.subtitled.mp4')
