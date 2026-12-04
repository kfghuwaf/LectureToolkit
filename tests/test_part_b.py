import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from Part_B import speech_to_srt as speech, translate_srt as translate


class PartBTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='한글 경로 ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_whisper_command_and_callback(self):
        source = self.root / '입력 음성.wav'
        model = self.root / '모델.bin'
        output = self.root / '출력 자막.srt'
        source.write_bytes(b'wav')
        model.write_bytes(b'model')
        def run(command, **kwargs):
            self.assertEqual(command[command.index('-f') + 1], str(source))
            output.write_text('1\n00:00:00,000 --> 00:00:01,000\nHello\n', encoding='utf-8')
            return subprocess.CompletedProcess(command, 0, '', '')
        events = []
        with patch.dict(speech.os.environ, {'WHISPER_CLI': 'whisper-cli', 'WHISPER_MODEL': str(model)}), patch.object(speech.shutil, 'which', return_value='whisper-cli'), patch.object(speech.subprocess, 'run', side_effect=run):
            self.assertEqual(speech.speech_to_srt(source, output, 'en', progress=events.append), str(output))
        self.assertIn('완료', events[-1])

    def test_whisper_error_reaches_gui_and_cleans_partial(self):
        source, model, output = [self.root / name for name in ('in.wav', 'model.bin', 'out.srt')]
        source.touch()
        model.touch()
        def fail(*args, **kwargs):
            output.write_text('partial')
            return subprocess.CompletedProcess([], 1, '', 'model load failed')
        with patch.dict(speech.os.environ, {'WHISPER_MODEL': str(model)}), patch.object(speech.shutil, 'which', return_value='whisper-cli'), patch.object(speech.subprocess, 'run', side_effect=fail):
            with self.assertRaisesRegex(RuntimeError, 'model load failed'):
                speech.speech_to_srt(source, output)
        self.assertFalse(output.exists())

    def test_translation_preserves_numbers_and_times(self):
        source, output = self.root / 'en.srt', self.root / 'ko.srt'
        source.write_text('7\n00:00:01,200 --> 00:00:03,400\nHello\nworld\n', encoding='utf-8-sig')
        engine = SimpleNamespace(translate=lambda text: '안녕하세요\n세계')
        en = SimpleNamespace(code='en', get_translation=lambda target: engine)
        ko = SimpleNamespace(code='ko')
        api = SimpleNamespace(get_installed_languages=lambda: [en, ko])
        package = SimpleNamespace(translate=api)
        events = []
        with patch.dict('sys.modules', {'argostranslate': package, 'argostranslate.translate': api}):
            translate.translate_srt(source, output, 'en', progress=events.append)
        self.assertEqual(output.read_text(encoding='utf-8'), '7\n00:00:01,200 --> 00:00:03,400\n안녕하세요\n세계\n')
        self.assertIn('자막 7 번역 완료', events)
        with self.assertRaises(FileExistsError):
            translate.translate_srt(source, output)

    def test_missing_translation_model(self):
        api = SimpleNamespace(get_installed_languages=lambda: [])
        with patch.dict('sys.modules', {'argostranslate': SimpleNamespace(translate=api), 'argostranslate.translate': api}):
            with self.assertRaisesRegex(RuntimeError, '모델이 없습니다'):
                translate.translate_srt(self.root / 'input.srt', self.root / 'output.srt')

    def test_invalid_srt(self):
        source = self.root / 'invalid.srt'
        source.write_text('not an srt')
        with self.assertRaises(ValueError):
            translate.translate_srt(source, self.root / 'output.srt', 'ko')
