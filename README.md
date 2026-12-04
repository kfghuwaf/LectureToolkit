# LectureToolkit

강의 영상 다운로드 및 음성 인식·번역·자막 제작 도구입니다.

통합 GUI에서 아래 기능을 실행할 수 있으며, 이전 단계의 결과 파일이 다음 단계에 자동으로 입력됩니다. 각 기능은 기존 파일을 선택해 독립적으로 사용할 수도 있습니다.

## 주요 기능

| 주요 기능 | 사용 오픈소스 | 설명 |
|---|---|---|
| 영상 다운로드 | [yt-dlp](https://github.com/yt-dlp/yt-dlp) | YouTube 영상 정보 조회 및 MP4 다운로드 |
| 음성 추출 | [FFmpeg](https://ffmpeg.org/) | MP3·WAV 추출 및 실시간 진행률 표시 |
| 음성 인식 | [whisper.cpp](https://github.com/ggml-org/whisper.cpp) | 영어 음성을 인식하여 SRT 자막 생성 |
| 자막 번역 | [Argos Translate](https://github.com/argosopentech/argos-translate) | 영어 자막을 한국어로 번역 |
| 자막 편집 | [Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit) | 자막 내용 수정·문자열 치환·싱크 조절 |
| 자막 삽입 | FFmpeg | 영상에 자막을 합성하여 새 MP4 생성 |

## 개발 환경

- OS: Windows 10/11 (64-bit)
- Language: Python 3.12 (64-bit)
- GUI: Tkinter
- Version Control / Collaboration: Git / GitHub

## 설치 및 실행

처음 사용하는 Windows PC에서는 아래 순서로 준비합니다. **PowerShell은 설치와 GUI 실행에만 사용하며, 영상·음성·자막 작업은 GUI에서 진행합니다.**

### 1. 프로젝트와 Python 준비

1. 이 GitHub 저장소에서 **main 브랜치 → Code → Download ZIP**을 누르고 압축을 풉니다.
2. [Python 3.12 설치 페이지](https://www.python.org/downloads/release/python-31210/) 하단의 **Windows installer (64-bit)**를 받아 실행합니다.
3. 설치 화면에서 **Add python.exe to PATH**를 체크하고 **Install Now**로 설치합니다.

이후 안내에서 **프로젝트 폴더**는 압축을 푼 폴더 중 `main.py`와 `requirements.txt`가 들어 있는 폴더를 뜻합니다.

### 2. 외부 프로그램과 모델 준비

아래 파일을 다운로드하여 보관합니다. ZIP 파일은 압축을 풀고, 실행 파일과 함께 들어 있는 DLL 파일도 그대로 둡니다.

| 준비 항목 | 다운로드 및 준비 방법 |
|---|---|
| [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) | **release builds → ffmpeg-release-essentials.zip** 다운로드. 압축을 푼 폴더의 `bin` 안에 `ffmpeg.exe`, `ffprobe.exe`가 있습니다. |
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp/releases) | 릴리스의 **Assets**에서 **Windows x64 CPU용 ZIP**을 받아 압축을 풉니다. 내부의 `whisper-cli.exe` 위치를 확인합니다. |
| [음성 인식 모델](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-base.bin) | 페이지의 다운로드 버튼으로 `ggml-base.bin` 파일을 저장합니다. 압축 해제는 필요 없습니다. |
| [Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit/releases/tag/v5.5.0-beta19) | **Assets → SeConv-Windows-x64.zip**을 받아 압축을 풉니다. 내부의 `seconv.exe`를 사용합니다. |

### 3. 실행에 필요한 패키지 설치

파일 탐색기에서 **프로젝트 폴더**를 열고, 상단 주소창에 `powershell`을 입력한 뒤 Enter를 누릅니다. 열린 창에 아래 명령을 **한 줄씩 입력하고, 각 명령이 끝난 뒤 다음 줄을 실행**합니다. 다운로드를 위해 인터넷 연결이 필요합니다.

```powershell
winget install --id DenoLand.Deno -e
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\argospm.exe update
.\.venv\Scripts\argospm.exe install translate-en_ko
```

이 명령들은 차례로 YouTube 다운로드용 **Deno**, 프로젝트 실행 환경, Python 패키지, 영어→한국어 번역 모델을 준비합니다. 설치가 끝나면 PowerShell 창을 닫습니다.

### 4. GUI 실행 및 경로 설정

프로젝트 폴더의 주소창에 다시 `powershell`을 입력하여 새 창을 열고 다음 명령을 실행합니다. **다음에 프로그램을 사용할 때도 이 명령으로 실행합니다.**

```powershell
.\.venv\Scripts\python.exe main.py
```

GUI의 **환경 설정** 탭에서 각 항목의 **찾아보기**를 눌러 2단계에서 준비한 파일을 선택합니다.

| GUI 항목 | 선택할 파일 |
|---|---|
| ffmpeg.exe | FFmpeg 폴더의 `bin/ffmpeg.exe` |
| ffprobe.exe (선택) | FFmpeg 폴더의 `bin/ffprobe.exe` |
| whisper-cli.exe | whisper.cpp 폴더 안의 `whisper-cli.exe` |
| Whisper 모델 | 다운로드한 `ggml-base.bin` |
| seconv.exe | Subtitle Edit 폴더 안의 `seconv.exe` |

**경로 적용 및 확인**을 누르면 사용할 준비가 끝납니다. 번역 모델은 자동으로 불러옵니다. 현재 버전은 경로 설정을 저장하지 않으므로, **GUI를 새로 실행할 때마다 위 파일을 선택하고 적용해야 합니다.**

## 사용 방법

저장 폴더를 정한 후 필요한 탭에서 실행합니다.

1. **영상 다운로드**: YouTube URL과 화질을 입력하여 MP4를 다운로드합니다.
2. **음성 추출**: MP3 또는 WAV를 선택합니다. 다음 음성 인식 단계에는 **WAV**를 사용합니다.
3. **음성 인식**: WAV에서 영어 SRT 자막을 생성합니다.
4. **자막 번역**: 영어 SRT를 한국어로 번역합니다.
5. **자막 편집**: 자막 내용이나 싱크를 수정하여 저장합니다. 싱크 이동은 ms 단위로, 양수는 늦춤·음수는 앞당김입니다.
6. **자막 삽입**: MP4와 최종 SRT로 자막이 합성된 영상을 생성합니다.

결과는 기본적으로 `output/` 아래 작업별 폴더에 저장됩니다. 다음 단계의 입력은 자동으로 채워지며, **찾아보기**로 다른 파일을 선택할 수도 있습니다.

## 참고 사항

- 다운로드 및 가공 권한을 확보한 영상만 사용합니다.
- GUI의 음성 인식·번역은 영어→한국어 기준이며, 생성된 자막은 검토와 교정이 필요합니다.
- 영상에 합성한 자막은 별도로 끌 수 없습니다.
- 단위·통합 테스트와 실제 GUI 전체 과정의 검증 결과는 [테스트 기록](TEST_RESULTS.md)에 정리했습니다.

초기 코드 작성과 GUI 통합에 AI 도구의 지원을 활용했습니다.
