import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from subtitle_insert import insert_subtitles, _find_ffmpeg


@unittest.skipUnless(os.environ.get('RUN_FFMPEG_INTEGRATION') == '1', '실제 FFmpeg 연동은 선택 실행')
class FFmpegIntegration(unittest.TestCase):
    def test_burn_in(self):
        ffmpeg = _find_ffmpeg()
        ffprobe = os.environ.get('FFPROBE_PATH') or shutil.which('ffprobe')
        if not ffprobe:
            sibling = Path(ffmpeg).with_name('ffprobe.exe' if os.name == 'nt' else 'ffprobe')
            ffprobe = str(sibling) if sibling.is_file() else None
        self.assertTrue(ffprobe, 'ffprobe가 필요합니다.')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / '검은 영상.mp4'
            subtitle = root / '한글 자막.srt'
            out = root / '결과 영상.mp4'
            subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                            '-f', 'lavfi', '-i', 'color=c=black:s=320x240:r=25:d=3',
                            '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3',
                            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(source)],
                           check=True, capture_output=True)
            subtitle.write_text('1\n00:00:01,000 --> 00:00:02,000\nHello 안녕하세요\n', encoding='utf-8')
            result = insert_subtitles(source, subtitle, out, ffmpeg=ffmpeg)
            self.assertEqual(result, out.resolve())
            info = json.loads(subprocess.check_output([str(ffprobe), '-v', 'error', '-show_streams',
                                                      '-of', 'json', str(out)]))
            self.assertEqual({s['codec_type'] for s in info['streams']}, {'video', 'audio'})
            def frame(at):
                return subprocess.check_output([ffmpeg, '-v', 'error', '-ss', at, '-i', str(out),
                                                '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'])
            before, during = frame('0.2'), frame('1.5')
            self.assertEqual(len(before), 320 * 240)
            self.assertEqual(len(during), 320 * 240)
            self.assertLess(max(before), 30)
            self.assertGreater(max(during), 80)
