"""실제 외부 엔진 테스트. RUN_INTEGRATION=1일 때만 실행."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audio
import download


@unittest.skipUnless(os.environ.get("RUN_INTEGRATION") == "1", "실제 연동은 RUN_INTEGRATION=1 필요")
class IntegrationTests(unittest.TestCase):
    def test_real_ffmpeg_mp3_wav(self):
        ffmpeg = os.environ.get("FFMPEG_PATH", "ffmpeg")
        with tempfile.TemporaryDirectory(prefix="한글 영상 ") as temp:
            video = Path(temp) / "시험 영상.mp4"
            subprocess.run([ffmpeg, "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x120:r=10",
                            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "2",
                            "-c:v", "mpeg4", "-c:a", "aac", str(video)], check=True)
            mp3 = audio.extract_mp3(video, temp, "128k")
            wav = audio.extract_wav(video, temp)
            with wave.open(str(wav)) as handle:
                self.assertEqual((handle.getframerate(), handle.getnchannels(), handle.getsampwidth()), (16000, 1, 2))
                self.assertGreater(handle.getnframes(), 16000)
            subprocess.run([ffmpeg, "-v", "error", "-i", str(mp3), "-f", "null", "-"], check=True, capture_output=True)
            self.assertGreater(mp3.stat().st_size, 1000)

    def test_real_ytdlp_api(self):
        import yt_dlp
        with yt_dlp.YoutubeDL({"quiet": True}) as engine:
            selector = engine.build_format_selector("bv[ext=mp4][height<=720]+ba[ext=m4a]/b[ext=mp4][height<=720]")
            self.assertTrue(callable(selector))

    @unittest.skipUnless(os.environ.get("LECTURE_TEST_URL"), "권한을 확보한 LECTURE_TEST_URL 미제공: 실제 YouTube 다운로드 미실행")
    def test_real_youtube_download(self):
        with tempfile.TemporaryDirectory() as temp:
            info = download.get_video_info(os.environ["LECTURE_TEST_URL"])
            self.assertTrue(info["title"])
            result = download.download_video(os.environ["LECTURE_TEST_URL"], temp, "360")
            subprocess.run([os.environ.get("FFMPEG_PATH", "ffmpeg"), "-v", "error", "-i", str(result), "-t", "1", "-f", "null", "-"], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
