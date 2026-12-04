import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pipeline as p


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.output = self.root / '한글 결과'
        self.video = self.root / '영상.mp4'
        self.wav = self.root / '음성.wav'
        self.srt = self.root / '자막.srt'
        for path in (self.video, self.wav, self.srt):
            path.write_bytes(b'sample')

    def write(self, path):
        path = Path(path)
        path.write_bytes(b'result')
        return str(path)

    def test_info(self):
        with patch.object(p, '_api', return_value=lambda u: {'title': u, 'heights': [720]}):
            self.assertEqual(p.video_info('url')['heights'], [720])

    def test_download_calls_only_download(self):
        with patch.object(p, '_api', return_value=lambda url, folder, quality, **kw: self.write(folder / 'video.mp4')) as api:
            out = p.download('url', self.output)
            api.assert_called_once_with('Part_A.download', 'download_video')
            self.assertTrue(out.is_absolute())
            self.assertEqual(p.next_inputs('download', out)['insert_video'], str(out))

    def test_audio_formats(self):
        for fmt in ('wav', 'mp3'):
            with patch.object(p, '_api', return_value=lambda source, folder, **kw: self.write(folder / ('audio.' + fmt))):
                out = p.extract(self.video, self.output, fmt)
                self.assertEqual(out.suffix, '.' + fmt)
                self.assertEqual(bool(p.next_inputs('audio', out)), fmt == 'wav')

    def test_b_contract(self):
        calls = []
        def original(source, target, lang, **kw):
            calls.append((source, target, lang))
            return self.write(target)
        with patch.object(p, '_api', return_value=original):
            english = p.recognize(self.wav, self.output)
            korean = p.translate(english, self.output)
        self.assertEqual(calls[0][0], str(self.wav))
        self.assertEqual(calls[1][0], str(english))
        self.assertEqual([c[2] for c in calls], ['en', 'en'])
        self.assertEqual(korean.name, 'korean.srt')
        self.assertEqual(p.next_inputs('translate', korean)['edit_srt'], str(korean))

    def test_repeated_jobs(self):
        with patch.object(p, '_api', return_value=lambda source, target, lang, **kw: self.write(target)):
            first = p.translate(self.srt, self.output)
            second = p.translate(self.srt, self.output)
        self.assertNotEqual(first, second)
        self.assertTrue(first.exists() and second.exists())

    def test_edit_combined(self):
        recorded = []
        def edit(source, target, **kw):
            recorded.append(('edit', kw))
            return self.write(target)
        def shift(source, target, ms, **kw):
            self.assertTrue(Path(source).exists())
            recorded.append(('shift', ms, kw))
            return self.write(target)
        fake = SimpleNamespace(edit_srt_text=edit, shift_srt_sync=shift)
        with patch.object(p.importlib, 'import_module', return_value=fake):
            result = p.edit(self.srt, self.output, index=1, text='한글', shift=500)
        self.assertEqual(recorded[0][1]['cue_index'], 1)
        self.assertFalse(recorded[0][1]['renumber'])
        self.assertEqual(recorded[1][1], 500)
        self.assertEqual(p.next_inputs('edit', result), {'insert_srt': str(result)})
        self.assertEqual(list(result.parent.iterdir()), [result])

    def test_edit_variants(self):
        fake = SimpleNamespace(
            load_srt_cues=lambda path: ['cue'],
            save_srt_file=lambda cues, target, **kw: self.write(target),
            shift_srt_sync=lambda source, target, ms, **kw: self.write(target),
            edit_srt_text=lambda source, target, **kw: self.write(target))
        with patch.object(p.importlib, 'import_module', return_value=fake):
            for options in ({}, {'shift': -500}, {'find': 'a', 'replacement': 'b'}):
                self.assertTrue(p.edit(self.srt, self.output, **options).is_file())

    def test_insert(self):
        with patch.object(p, '_api', return_value=lambda video, srt, output_dir, **kw: self.write(output_dir / 'video.mp4')):
            self.assertTrue(p.insert(self.video, self.srt, self.output).is_file())

    def test_bad_inputs_and_settings(self):
        with self.assertRaises(FileNotFoundError):
            p.recognize(self.root / 'missing.wav', self.output)
        with self.assertRaises(ValueError):
            p.extract(self.srt, self.output)
        with self.assertRaises(ValueError):
            p.edit(self.srt, self.output, index=1)
        self.assertEqual(p.check_paths({'WHISPER_MODEL': str(self.wav), 'FFMPEG_PATH': ''}), {'WHISPER_MODEL': str(self.wav)})

    def test_bad_output(self):
        with patch.object(p, '_api', return_value=lambda *a, **k: str(self.srt)):
            with self.assertRaises(RuntimeError):
                p.translate(self.srt, self.output)


@unittest.skipUnless(os.environ.get('RUN_GUI_FFMPEG') == '1', '실제 FFmpeg 연동 제외')
class FFmpegPipelineTest(unittest.TestCase):
    def test_audio_and_video(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / '테스트 영상.mp4'
            srt = root / '테스트 자막.srt'
            srt.write_text('1\n00:00:00,200 --> 00:00:01,800\nHello\n', encoding='utf-8')
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=320x240:d=2', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(video)], check=True)
            wav = p.extract(video, root / 'out', 'wav')
            mp3 = p.extract(video, root / 'out', 'mp3')
            result = p.insert(video, srt, root / 'out')
            self.assertTrue(wav.is_file() and mp3.is_file() and result.is_file())
            import wave
            with wave.open(str(wav)) as f:
                self.assertEqual((f.getframerate(), f.getnchannels(), f.getsampwidth()), (16000, 1, 2))
            probe = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', str(result)], text=True)
            self.assertIn('h264', probe)
            self.assertIn('aac', probe)
