import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import srt_editor as editor
import c_support

SAMPLE = '3\n00:00:02,000 --> 00:00:04,000\n안녕하세요\n\n7\n00:00:05,000 --> 00:00:07,000\n파이썬 강의\n'


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'input.srt'
        self.source.write_text(SAMPLE, encoding='utf-8-sig')
        self.output = self.root / 'output' / 'result.srt'

    @staticmethod
    def fake_engine(source, target, offset_ms, **kwargs):
        # Mock 테스트 전용: 외부 도구의 동작을 모사. 실제 엔진 검증은 별도 테스트.
        cues = editor.load_srt_cues(source)
        for cue in cues:
            cue.start_ms += offset_ms
            cue.end_ms += offset_ms
        target.write_text(editor.format_srt_text(cues), encoding='utf-8')
        return target

    def test_read_utf8_bom(self):
        cues = editor.load_srt_cues(self.source)
        self.assertEqual([c.index for c in cues], [3, 7])
        self.assertEqual(cues[0].lines, ['안녕하세요'])

    def test_text_edit_and_keep_index(self):
        with patch.object(editor, 'run_seconv', side_effect=self.fake_engine) as run:
            result = editor.edit_srt_text(self.source, self.output, cue_index=3,
                                          new_text='반갑습니다', renumber=False)
        run.assert_called_once()
        self.assertEqual(result, self.output.resolve())
        cues = editor.load_srt_cues(result)
        self.assertEqual([c.index for c in cues], [3, 7])
        self.assertEqual(cues[0].lines, ['반갑습니다'])
        self.assertEqual(cues[0].start_ms, 2000)
        self.assertEqual(self.source.read_text(encoding='utf-8-sig'), SAMPLE)

    def test_find_replace(self):
        with patch.object(editor, 'run_seconv', side_effect=self.fake_engine):
            editor.edit_srt_text(self.source, self.output, find_str='파이썬', replace_str='Python')
        self.assertEqual(editor.load_srt_cues(self.output)[1].lines, ['Python 강의'])

    def test_positive_and_negative_offset(self):
        for offset in (500, -500):
            target = self.root / f'{offset}.srt'
            with patch.object(editor, 'run_seconv', side_effect=self.fake_engine) as run:
                editor.shift_srt_sync(self.source, target, offset)
            self.assertEqual(run.call_args.args[2], offset)
            self.assertEqual(editor.load_srt_cues(target)[0].start_ms, 2000 + offset)

    def test_save_utf8(self):
        with patch.object(editor, 'run_seconv', side_effect=self.fake_engine):
            editor.save_srt_file(editor.load_srt_cues(self.source), self.output)
        self.assertFalse(self.output.read_bytes().startswith(b'\xef\xbb\xbf'))
        self.assertIn('안녕하세요', self.output.read_text(encoding='utf-8'))

    def test_reject_overwrite(self):
        with self.assertRaises(FileExistsError):
            editor.shift_srt_sync(self.source, self.source, 500)

    def test_reject_invalid_block(self):
        self.source.write_text(SAMPLE + '\n8\ninvalid\ntext\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            editor.load_srt_cues(self.source)

    def test_reject_negative_time(self):
        with self.assertRaises(ValueError):
            editor.shift_srt_sync(self.source, self.output, -3000)

    def test_engine_failure_does_not_publish(self):
        with patch.object(editor, 'run_seconv', side_effect=RuntimeError('failed')):
            with self.assertRaises(RuntimeError):
                editor.shift_srt_sync(self.source, self.output, 500)
        self.assertFalse(self.output.exists())

    def test_combined_cli(self):
        with patch.object(editor, 'run_seconv', side_effect=self.fake_engine):
            code = editor.main([str(self.source), '-o', str(self.output), '--index', '3',
                                '--text', '수정', '--shift-ms', '500', '--keep-index'])
        self.assertEqual(code, 0)
        cue = editor.load_srt_cues(self.output)[0]
        self.assertEqual((cue.index, cue.start_ms, cue.lines), (3, 2500, ['수정']))

    def test_engine_command(self):
        target = self.root / 'result.srt'
        target.write_text(SAMPLE, encoding='utf-8')
        with patch.object(c_support, 'find_seconv', return_value='seconv.exe'), \
             patch.object(c_support.subprocess, 'run') as run:
            run.return_value.returncode = 0
            c_support.run_seconv(self.source, target, -500)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[0], 'seconv.exe')
        self.assertIn('subrip', cmd)
        self.assertIn('--offset:-500', cmd)
        self.assertIn('--encoding:utf-8-no-bom', cmd)
        self.assertIn('--output-filename:result.srt', cmd)


if __name__ == '__main__':
    unittest.main()
