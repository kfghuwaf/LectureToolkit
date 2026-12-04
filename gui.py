"""Tkinter 기반 LectureToolkit 통합 GUI."""
from __future__ import annotations

import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import pipeline as p


class LectureToolkit(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=16)
        self.root = root
        self.pack(fill='both', expand=True)
        self.events = queue.Queue()
        self.busy = False
        self.buttons = []
        self.fields = {}
        self.settings = {name: tk.StringVar(value=os.environ.get(name, ''))
                         for name in ('FFMPEG_PATH', 'FFPROBE_PATH', 'WHISPER_CLI', 'WHISPER_MODEL', 'SUBTITLE_EDIT_PATH')}
        self.output = tk.StringVar(value=str(p.DEFAULT_OUTPUT))
        self.status = tk.StringVar(value='작업 대기 중')
        self.last_result = None
        self._build()
        root.protocol('WM_DELETE_WINDOW', self._close)
        self._poll_id = root.after(70, self._poll)

    def _var(self, name, default=''):
        v = tk.StringVar(value=default)
        self.fields[name] = v
        return v

    def _entry(self, frame, label, variable, kind=None):
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=4)
        ttk.Label(row, text=label, width=15).pack(side='left')
        ttk.Entry(row, textvariable=variable).pack(side='left', fill='x', expand=True)
        if kind:
            def choose():
                if kind == 'dir':
                    result = filedialog.askdirectory(parent=self.root)
                else:
                    result = filedialog.askopenfilename(parent=self.root,
                        filetypes=[(kind.upper() + ' 파일', '*.' + kind), ('모든 파일', '*.*')])
                if result:
                    variable.set(result)
            ttk.Button(row, text='찾아보기', command=choose).pack(side='left', padx=(6, 0))
        return row

    def _button(self, frame, label, action):
        button = ttk.Button(frame, text=label, command=action)
        button.pack(anchor='e', pady=9)
        self.buttons.append(button)
        return button

    def _choice(self, frame, label, var, values, readonly=True):
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=4)
        ttk.Label(row, text=label, width=15).pack(side='left')
        combo = ttk.Combobox(row, textvariable=var, values=values, width=22,
                             state='readonly' if readonly else 'normal')
        combo.pack(side='left')
        return combo

    def _tab(self, title, description):
        frame = ttk.Frame(self.tabs, padding=14)
        self.tabs.add(frame, text=title)
        ttk.Label(frame, text=description, wraplength=760).pack(anchor='w', pady=(0, 10))
        return frame

    def _build(self):
        header = ttk.Frame(self)
        header.pack(fill='x', pady=(0, 12))
        ttk.Label(header, text='LectureToolkit', font=('TkDefaultFont', 19, 'bold')).pack(side='left')
        ttk.Label(header, text='영상 · 음성 · 자막 통합 도구').pack(side='right')
        self._entry(self, '저장 폴더', self.output, 'dir')
        ttk.Label(self, text='작업마다 새 하위 폴더에 저장하며, 결과는 다음 탭에 자동 입력됩니다.').pack(anchor='w', pady=(1, 7))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True)

        f = self._tab('1 영상 다운로드', '다운로드 권한을 확보한 YouTube 단일 영상 URL을 사용하세요.')
        url = self._var('url')
        quality = self._var('quality', '720')
        self._entry(f, '영상 URL', url)
        self.quality_combo = self._choice(f, '최대 화질 (p)', quality, ('360', '480', '720', '1080', 'best'), False)
        self.info = tk.StringVar(value='영상 정보 조회 대기')
        ttk.Label(f, textvariable=self.info, wraplength=730).pack(anchor='w', pady=4)
        self._button(f, '영상 정보 조회', lambda: self._start('info', p.video_info, url.get()))
        self._button(f, 'MP4 다운로드', lambda: self._start('download', p.download, url.get(), self.output.get(), quality.get()))

        f = self._tab('2 음성 추출', 'MP3 또는 WAV로 저장합니다. 음성 인식에는 WAV(16 kHz, 모노)를 사용하세요.')
        video = self._var('audio_video')
        fmt = self._var('audio_format', 'wav')
        self._entry(f, 'MP4 영상', video, 'mp4')
        self._choice(f, '출력 형식', fmt, ('wav', 'mp3'))
        self._button(f, '음성 추출', lambda: self._start('audio', p.extract, self.fields['audio_video'].get(), self.output.get(), fmt.get()))

        f = self._tab('3 음성 인식', 'whisper.cpp로 영어 WAV를 영어 SRT로 변환합니다.')
        wav = self._var('speech_wav')
        self._entry(f, 'WAV 음성', wav, 'wav')
        self._button(f, '영어 자막 생성', lambda: self._start('speech', p.recognize, wav.get(), self.output.get()))

        f = self._tab('4 자막 번역', 'Argos Translate로 영어 SRT를 한국어로 번역합니다. 번역 모델을 먼저 설치하세요.')
        original = self._var('translate_srt')
        self._entry(f, '영어 SRT', original, 'srt')
        self._button(f, '한국어 번역', lambda: self._start('translate', p.translate, original.get(), self.output.get()))

        f = self._tab('5 자막 편집', 'Subtitle Edit(seconv)로 저장 및 싱크 조절합니다. 문장 수정·치환도 가능하며 모두 비우면 SRT 저장만 수행합니다.')
        srt = self._var('edit_srt')
        self._entry(f, 'SRT 자막', srt, 'srt')
        self._entry(f, '자막 번호', self._var('index'))
        self._entry(f, '새 내용', self._var('text'))
        self._entry(f, '검색 문자열', self._var('find'))
        self._entry(f, '치환 문자열', self._var('replacement'))
        self._entry(f, '싱크 이동 (ms)', self._var('shift', '0'))
        self.keep = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text='기존 자막 번호 유지', variable=self.keep).pack(anchor='w')
        self._button(f, '수정된 SRT 저장', self._edit)

        f = self._tab('6 자막 삽입', 'FFmpeg로 한국어 자막을 MP4 화면에 직접 합성합니다. 원본 영상은 변경하지 않습니다.')
        video = self._var('insert_video')
        subtitle = self._var('insert_srt')
        self._entry(f, 'MP4 영상', video, 'mp4')
        self._entry(f, 'SRT 자막', subtitle, 'srt')
        self._button(f, '자막 삽입 MP4 생성', lambda: self._start('insert', p.insert, video.get(), subtitle.get(), self.output.get()))

        f = self._tab('환경 설정', '이미 설정된 환경변수 또는 PATH를 사용합니다. 필요한 경우 실행 파일 및 모델 경로를 선택하세요. 변경은 현재 GUI 실행에만 적용됩니다.')
        for key, label in [('FFMPEG_PATH', 'ffmpeg.exe'), ('FFPROBE_PATH', 'ffprobe.exe (선택)'), ('WHISPER_CLI', 'whisper-cli.exe'), ('WHISPER_MODEL', 'Whisper 모델'), ('SUBTITLE_EDIT_PATH', 'seconv.exe')]:
            self._entry(f, label, self.settings[key], 'bin' if key == 'WHISPER_MODEL' else 'exe')
        self._button(f, '경로 적용 및 확인', self._apply_settings)
        ttk.Label(f, text='Python 패키지와 Argos 영어-한국어 모델은 README 설치 명령으로 준비하세요.', wraplength=730).pack(anchor='w')

        footer = ttk.Frame(self)
        footer.pack(fill='x', pady=(9, 4))
        ttk.Label(footer, textvariable=self.status).pack(side='left')
        self.progress = ttk.Progressbar(footer, mode='indeterminate', length=150)
        self.progress.pack(side='right')
        self.log = ScrolledText(self, height=7, wrap='word', state='disabled', font=('TkDefaultFont', 10))
        self.log.pack(fill='both', pady=(2, 6))
        actions = ttk.Frame(self)
        actions.pack(fill='x')
        ttk.Button(actions, text='로그 지우기', command=self._clear).pack(side='left')
        ttk.Button(actions, text='출력 폴더 열기', command=self._open_folder).pack(side='right')
        ttk.Button(actions, text='마지막 결과 열기', command=self._open_last).pack(side='right', padx=5)

    def _edit(self):
        try:
            get = lambda k: self.fields[k].get()
            index = int(get('index')) if get('index').strip() else None
            text = get('text') if get('text') else None
            shift = int(get('shift') or '0')
            self._start('edit', p.edit, get('edit_srt'), self.output.get(),
                        index=index, text=text, find=get('find') or None,
                        replacement=get('replacement'), shift=shift, keep_index=self.keep.get())
        except ValueError as exc:
            messagebox.showerror('입력 오류', str(exc), parent=self.root)

    def _apply_settings(self):
        if self.busy:
            return
        try:
            values = p.check_paths({key: var.get() for key, var in self.settings.items()})
            os.environ.update(values)
            self._append('경로 설정 완료. 빈 경로는 기존 환경변수/PATH를 사용합니다.')
        except Exception as exc:
            messagebox.showerror('경로 오류', str(exc), parent=self.root)

    def _start(self, task, func, *args, **kwargs):
        if self.busy:
            return
        self.busy = True
        for button in self.buttons:
            button.state(['disabled'])
        self.status.set('작업 중...')
        self.progress.configure(mode='determinate' if task == 'audio' else 'indeterminate', value=0)
        if task != 'audio':
            self.progress.start(12)
        self._append(f'[{task}] 시작')

        def worker():
            try:
                result = func(*args, **kwargs, progress=lambda msg: self.events.put(('log', str(msg))))
            except Exception as exc:
                self.events.put(('error', str(exc)))
            else:
                self.events.put(('done', task, result))
        # 작업 도중 창을 닫지 못하게 하므로 실행 중 결과가 유실되지 않는다.
        threading.Thread(target=worker, daemon=True).start()

    def _finish(self, success=False):
        self.busy = False
        self.progress.stop()
        self.progress.configure(mode='determinate', value=100 if success else 0)
        for button in self.buttons:
            button.state(['!disabled'])

    def _poll(self):
        # Tk 위젯은 메인 스레드에서만 갱신한다.
        try:
            for _ in range(100):
                event = self.events.get_nowait()
                if event[0] == 'log':
                    self._append(event[1])
                    match = re.fullmatch(r'음성 추출 (\d+)%', event[1])
                    if match:
                        self.progress.stop()
                        self.progress.configure(mode='determinate', value=min(99, int(match[1])))
                        self.status.set(event[1] if int(match[1]) < 100 else '결과 확인 중...')
                    elif event[1].startswith('음성 추출:') and '진행률 미정' in event[1]:
                        self.progress.configure(mode='indeterminate', value=0)
                        self.progress.start(12)
                        self.status.set('음성 추출 중 (진행률 미정)')
                elif event[0] == 'error':
                    self._finish()
                    self.status.set('작업 실패')
                    self._append('오류: ' + event[1])
                    messagebox.showerror('작업 실패', event[1], parent=self.root)
                elif event[0] == 'done':
                    _, task, result = event
                    self._finish(success=True)
                    self.status.set('작업 완료')
                    if task == 'info':
                        heights = [str(x) for x in result.get('heights', [])]
                        self.quality_combo.configure(values=tuple(heights + ['best']))
                        self.info.set(f"제목: {result.get('title', '')}\n지원 화질: {', '.join(heights) or '정보 없음'}")
                        self._append(self.info.get())
                    else:
                        self.last_result = Path(result)
                        self._append('저장 완료: ' + str(result))
                        for key, value in p.next_inputs(task, result).items():
                            self.fields[key].set(value)
                        if p.next_inputs(task, result):
                            self._append('다음 기능의 입력 경로를 자동 설정했습니다.')
        except queue.Empty:
            pass
        self._poll_id = self.root.after(70, self._poll)

    def destroy(self):
        # 창 종료 뒤 예약 콜백이 남아 Tcl 오류를 내지 않도록 정리한다.
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
            self._poll_id = None
        super().destroy()

    def _append(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', str(text) + '\n')
        self.log.see('end')
        self.log.configure(state='disabled')

    def _clear(self):
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        self.log.configure(state='disabled')

    def _open(self, path):
        try:
            if not path.exists():
                raise FileNotFoundError(str(path))
            if os.name == 'nt':
                os.startfile(str(path))
            else:
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(path)])
        except Exception as exc:
            messagebox.showerror('파일 열기 실패', str(exc), parent=self.root)

    def _open_last(self):
        if self.last_result:
            self._open(self.last_result)
        else:
            messagebox.showinfo('안내', '아직 생성된 결과 파일이 없습니다.', parent=self.root)

    def _open_folder(self):
        if not self.output.get().strip():
            return
        try:
            path = Path(self.output.get()).expanduser().resolve()
            path.mkdir(parents=True, exist_ok=True)
            self._open(path)
        except OSError as exc:
            messagebox.showerror('폴더 열기 실패', str(exc), parent=self.root)

    def _close(self):
        if self.busy:
            messagebox.showinfo('작업 중', '실행 중인 작업이 종료된 후 닫아 주세요.', parent=self.root)
            return
        self.root.destroy()


def run():
    root = tk.Tk()
    root.title('LectureToolkit')
    root.geometry('980x780')
    root.minsize(880, 700)
    style = ttk.Style(root)
    if 'vista' in style.theme_names():
        style.theme_use('vista')
    else:
        style.theme_use('clam')
    LectureToolkit(root)
    root.mainloop()
