import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from srt_editor import load_srt_cues, edit_srt_text, shift_srt_sync, save_srt_file


@unittest.skipUnless(os.environ.get('RUN_INTEGRATION') == '1', '실제 Subtitle Edit 연동은 선택 실행')
class SubtitleEditIntegration(unittest.TestCase):
    def test_edit_shift_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'input.srt'
            source.write_text('1\n00:00:02,000 --> 00:00:04,000\n안녕하세요\n', encoding='utf-8')
            edited = edit_srt_text(source, root / 'edited.srt', cue_index=1, new_text='반갑습니다')
            shifted = shift_srt_sync(edited, root / 'shifted.srt', 500)
            final = save_srt_file(load_srt_cues(shifted), root / 'final.srt')
            cue = load_srt_cues(final)[0]
            self.assertEqual((cue.start_ms, cue.end_ms, cue.lines), (2500, 4500, ['반갑습니다']))
            self.assertFalse(final.read_bytes().startswith(b'\xef\xbb\xbf'))
