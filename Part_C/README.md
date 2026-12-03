# Part_C - 자막 편집 및 싱크 조절

Subtitle Edit를 이용하여 SRT 자막을 편집하고 싱크를 조절한다.

## 주요 기능

- SRT 자막 내용 수정
- 자막 문자열 일괄 치환
- 자막 싱크 조절
- 수정된 SRT 자막 저장 (UTF-8)

## 사용 오픈소스

- [Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit)

## 설치

Python 3.12 및 Subtitle Edit CLI(seconv)를 설치한다.

[Subtitle Edit 다운로드](https://github.com/SubtitleEdit/subtitleedit/releases/tag/v5.5.0-beta19)에서 `SeConv-Windows-x64.zip`을 다운로드하고 압축을 푼다.

Part_C 폴더에서 PowerShell을 실행한다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Subtitle Edit 실행 파일의 경로를 설정한다.

```powershell
$env:SUBTITLE_EDIT_PATH = (Read-Host "seconv.exe 전체 경로").Trim('"')
& $env:SUBTITLE_EDIT_PATH --version
```

## 실행 방법

자막 내용 수정

```powershell
.\.venv\Scripts\python.exe srt_editor.py "자막.srt" --index 1 --text "수정된 자막" -o output/edited.srt
```

문자열 일괄 치환

```powershell
.\.venv\Scripts\python.exe srt_editor.py "자막.srt" --find "파이썬" --replace "Python" -o output/replaced.srt
```

자막 싱크 조절

```powershell
.\.venv\Scripts\python.exe srt_editor.py "자막.srt" --shift-ms 500 -o output/shifted.srt
```

UTF-8 SRT 저장

```powershell
.\.venv\Scripts\python.exe srt_editor.py "자막.srt" -o output/final.srt
```

## 함수 사용 및 코드 구조

- `srt_editor.py`는 자막 내용 수정, 싱크 조절 및 저장 기능을 제공한다.
- `c_support.py`는 경로 확인 및 Subtitle Edit 실행을 담당한다.

GUI에서는 다음처럼 함수를 불러온다. 아래는 저장소 루트 기준 예시이다.

```python
from Part_C.srt_editor import edit_srt_text, shift_srt_sync
from Part_C.srt_editor import load_srt_cues, save_srt_file

edited = edit_srt_text("자막.srt", "output/edited.srt",
                       cue_index=1, new_text="수정된 자막",
                       progress=print)

shifted = shift_srt_sync(edited, "output/shifted.srt", 500,
                         progress=print)

final = save_srt_file(load_srt_cues(shifted), "output/final.srt")
```

생성 함수는 절대 경로 `Path`를 반환한다. `progress`는 문자열을 받는 콜백이며 호출한 스레드에서 실행된다. GUI에서는 작업 스레드로 실행한다.

자막 내용 수정은 Python으로 처리하고, 싱크 조절 및 SRT 변환은 Subtitle Edit를 이용한다.

CLI의 저장 폴더 기본값은 `output`이고 `--output-dir`로 변경한다. 기존 파일은 덮어쓰지 않는다.

싱크 조절은 밀리초 단위이며 양수는 자막을 늦추고 음수는 앞당긴다. 시작 시간이 0초 이전이 되는 경우 오류로 처리한다. `--keep-index`를 사용하면 기존 자막 번호를 유지한다.

## 테스트

코드 정상 작동 확인

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

실제 기능 테스트

```powershell
$env:RUN_INTEGRATION = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

기본 실행은 단위/Mock 테스트이며 실제 연동 테스트는 건너뛴다. `RUN_INTEGRATION=1`은 실제 Subtitle Edit 연동을 검사한다.

Subtitle Edit 경로는 `SUBTITLE_EDIT_PATH` 환경변수 또는 CLI의 `--seconv`로 지정할 수 있다.