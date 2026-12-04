"""RUN_GUI_TESTS=1: Tk 스레드/진행률 검사. RUN_GUI_E2E=1: 실제 6단계 검사."""
import json
import gc
import os
from pathlib import Path
import subprocess
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
from uuid import uuid4

from gui import LectureToolkit
from Part_C.srt_editor import load_srt_cues


@unittest.skipUnless(os.environ.get('RUN_GUI_TESTS') == '1', 'GUI 검사는 RUN_GUI_TESTS=1 필요')
class GuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.title('LectureToolkit 검증')
        self.root.geometry('980x780')
        self.app = LectureToolkit(self.root)
        self.addCleanup(self.close_window)
        self.errors = []
        self.dialog = patch('gui.messagebox.showerror', side_effect=lambda *a, **kw: self.errors.append(a))
        self.dialog.start()
        self.addCleanup(self.dialog.stop)

    def close_window(self):
        self.root.destroy()
        self.app = None
        self.root = None
        # Tk 객체를 다음 작업 스레드의 GC가 파괴하지 않도록 메인 스레드에서 정리.
        gc.collect()

    def wait_job(self, timeout=1200):
        deadline = time.monotonic() + timeout
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.app.busy, 'GUI 작업 제한 시간 초과')

    def test_progress_responsive_and_failure_reset(self):
        release = threading.Event()
        self.addCleanup(release.set)
        caller = threading.get_ident()
        worker_ids = []
        def work(*, progress):
            worker_ids.append(threading.get_ident())
            progress('음성 추출 50%')
            release.wait(5)
            progress('음성 추출 100%')
            return Path('test.wav')
        self.app._start('audio', work)
        deadline = time.monotonic() + 3
        while float(self.app.progress['value']) != 50 and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.01)
        self.assertTrue(self.app.busy)
        self.assertEqual(float(self.app.progress['value']), 50)
        self.assertNotEqual(worker_ids[0], caller)
        # 작업 도중에도 탭을 바꿀 수 있고 Tk 이벤트가 처리된다.
        self.app.tabs.select(2)
        self.root.update()
        self.assertEqual(self.app.tabs.index('current'), 2)
        release.set()
        self.wait_job()
        self.assertEqual(float(self.app.progress['value']), 100)
        self.assertEqual(self.app.fields['speech_wav'].get(), 'test.wav')
        def fail(*, progress):
            progress('음성 추출 99%')
            raise RuntimeError('test failure')
        self.app._start('audio', fail)
        self.wait_job()
        self.assertEqual(self.app.status.get(), '작업 실패')
        self.assertEqual(float(self.app.progress['value']), 0)
        self.assertEqual(len(self.errors), 1)

    @unittest.skipUnless(os.environ.get('RUN_GUI_E2E') == '1' and os.environ.get('LECTURE_TEST_URL'), '실제 전체 파이프라인은 RUN_GUI_E2E=1 및 LECTURE_TEST_URL 필요')
    def test_real_six_steps(self):
        output = Path('output') / ('GUI 전체 검증 ' + uuid4().hex[:8])
        self.app.output.set(str(output.resolve()))
        self.app.fields['url'].set(os.environ['LECTURE_TEST_URL'])
        self.app.fields['quality'].set('360')
        beats = []
        def heartbeat():
            beats.append(time.monotonic())
            self.root.after(50, heartbeat)
        self.root.after(50, heartbeat)
        results = {}
        # 실제 버튼 콜백과 자동 입력을 사용한다. 정보 조회 없이 바로 다운로드.
        for tab, button, key in [(0, 1, 'download'), (1, 2, 'wav'),
                                 (2, 3, 'speech'), (3, 4, 'translate'),
                                 (4, 5, 'edit'), (5, 6, 'insert')]:
            self.app.tabs.select(tab)
            if key == 'edit':
                self.app.fields['shift'].set('100')
            self.app.buttons[button].invoke()
            self.wait_job()
            self.assertFalse(self.errors, self.errors)
            self.assertEqual(float(self.app.progress['value']), 100)
            result = self.app.last_result
            self.assertTrue(result.is_file())
            results[key] = str(result)
            print(f'{key}: {result}', flush=True)
        self.app.fields['audio_format'].set('mp3')
        self.app.buttons[2].invoke()
        self.wait_job()
        self.assertFalse(self.errors, self.errors)
        results['mp3'] = str(self.app.last_result)
        original, translated, edited = [load_srt_cues(results[k]) for k in ('speech', 'translate', 'edit')]
        self.assertEqual(len(original), len(translated))
        self.assertEqual(len(original), len(edited))
        self.assertTrue(any(any('\uac00' <= char <= '\ud7a3' for char in ''.join(c.lines)) for c in translated))
        for a, b, c in zip(original, translated, edited):
            self.assertEqual((a.index, a.start_ms, a.end_ms), (b.index, b.start_ms, b.end_ms))
            self.assertEqual((c.start_ms, c.end_ms), (b.start_ms + 100, b.end_ms + 100))
            self.assertEqual(b.lines, c.lines)
        import wave
        with wave.open(results['wav']) as wav:
            self.assertEqual((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()), (16000, 1, 2))
        subprocess.run([os.environ.get('FFMPEG_PATH', 'ffmpeg'), '-v', 'error', '-i', results['insert'], '-f', 'null', '-'], check=True, capture_output=True)
        self.assertGreater(len(beats), 5)
        results['heartbeat_count'] = len(beats)
        results['max_heartbeat_gap_seconds'] = max(b - a for a, b in zip(beats, beats[1:]))
        (output / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
