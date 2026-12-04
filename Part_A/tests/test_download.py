import sys
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import download

URL = "https://www.youtube.com/watch?v=abcdefghijk"


class DownloadTests(unittest.TestCase):
    def test_cli_download_does_not_query_info_first(self):
        with patch.object(sys, 'argv', ['download.py', URL]), patch.object(download, 'get_video_info') as info, patch.object(download, 'download_video', return_value='result.mp4') as get:
            download.main()
        info.assert_not_called()
        get.assert_called_once()

    def test_url_validation(self):
        self.assertEqual(download.validate_url("https://youtu.be/abcdefghijk?list=ignored"), URL)
        self.assertEqual(download.validate_url("https://www.youtube.com/shorts/abcdefghijk"), URL)
        for value in ["file:///x", "https://youtube.com.evil/watch?v=abcdefghijk", "https://youtube.com/playlist?list=x", "https://youtu.be/short", "https://user:pw@youtube.com/watch?v=abcdefghijk"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                download.validate_url(value)

    def test_invalid_quality(self):
        with self.assertRaises(ValueError):
            download.download_video(URL, "unused", "0")

    def test_download_mock_and_no_overwrite(self):
        class FakeYDL:
            def __init__(self, options):
                self.options = options
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def extract_info(self, url, download):
                self.assert_url = url
                Path(self.options["paths"]["home"], "한글 강의.mp4").write_bytes(b"mock mp4")
                self.options["progress_hooks"][0]({"status": "downloading", "downloaded_bytes": 5, "total_bytes": 10})
                return {"title": "한글 강의"}
        engine = SimpleNamespace(YoutubeDL=FakeYDL, utils=SimpleNamespace(DownloadError=RuntimeError))
        with tempfile.TemporaryDirectory(prefix="한글 경로 ") as folder, patch.object(download, "_engine", return_value=engine), patch.object(download, "executable", return_value="ffmpeg.exe"):
            events = []
            result = download.download_video(URL, folder, 720, progress=events.append)
            self.assertEqual(result.read_bytes(), b"mock mp4")
            self.assertTrue(any("50%" in event for event in events))
            with self.assertRaises(FileExistsError):
                download.download_video(URL, folder, 720)

    def test_info_mock(self):
        from unittest.mock import MagicMock
        engine = MagicMock()
        engine.utils.DownloadError = RuntimeError
        engine.YoutubeDL.return_value.__enter__.return_value.extract_info.return_value = {
            "title": "Lecture", "id": "abcdefghijk", "formats": [{"height": 720}, {"height": 1080}, {"height": 720}]}
        with patch.object(download, "_engine", return_value=engine):
            self.assertEqual(download.get_video_info(URL)["heights"], [720, 1080])

    def test_missing_ffmpeg(self):
        with patch.object(download, "executable", side_effect=FileNotFoundError("FFmpeg")):
            with self.assertRaises(FileNotFoundError):
                download.download_video(URL, "unused")


if __name__ == "__main__":
    unittest.main()
