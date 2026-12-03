# Part_A - 영상 다운로드 및 음성 추출

yt-dlp를 이용하여 YouTube 영상을 다운로드하고, FFmpeg를 이용하여 영상에서 음성을 추출한다.

## 주요 기능

- 영상 정보 조회 및 화질 선택
- MP4 영상 다운로드
- MP3 음성 추출
- WAV 음성 추출 (16kHz, 모노)

## 사용 오픈소스

- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [FFmpeg](https://github.com/FFmpeg/FFmpeg)

## 설치

Python 3.12, FFmpeg(ffmpeg·ffprobe), Deno 설치 후 PATH에 등록한다.

Part_A 폴더에서 PowerShell을 실행한다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 실행 방법

영상 정보 조회

```powershell
.\.venv\Scripts\python.exe download.py "영상 URL" --info
```

영상 다운로드

```powershell
.\.venv\Scripts\python.exe download.py "영상 URL" --quality 720
```

MP3 추출

```powershell
.\.venv\Scripts\python.exe audio.py "영상.mp4" --format mp3
```

WAV 추출

```powershell
.\.venv\Scripts\python.exe audio.py "영상.mp4" --format wav
```


## 함수 사용 및 코드 구조

- `audio.py`의 `_extract()`가 MP3·WAV의 공통 추출 과정을 처리한다.
- `download.py`는 영상 정보 조회와 다운로드를 제공한다.
- `a_support.py`는 경로 확인, 외부 프로그램 실행, 결과 저장을 담당한다.

GUI에서는 다음처럼 함수를 불러온다. 아래는 저장소 루트 기준 예시이다.

```python
from Part_A.download import download_video
from Part_A.audio import extract_mp3, extract_wav

wav_path = extract_wav("영상.mp4", "output", progress=print)
```

생성 함수는 절대 경로 `Path`를 반환한다. `progress`는 문자열을 받는 콜백이며 호출한 스레드에서 실행된다. GUI에서는 작업 스레드로 실행하고 콜백 메시지를 주 스레드로 전달한다.

CLI의 저장 폴더 기본값은 `output`이고 `--output-dir`로 변경한다. 음성 파일 이름은 입력 영상 이름을 사용한다. 기존 파일은 덮어쓰지 않는다. WAV는 16kHz·모노·16-bit PCM이다.

다운로드·가공 권한을 확보한 영상으로 실행한다. `--quality 720`은 720p 이하의 지원 화질을 선택한다. 현재 CLI는 다운로드 전에 영상 정보를 별도로 조회한다.

## 테스트

코드 정상적으로 작동 확인

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

실제 기능 테스트

```powershell
$env:RUN_INTEGRATION = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

기본 실행은 단위/Mock 테스트이며 실제 연동 테스트는 건너뛴다. `RUN_INTEGRATION=1`은 실제 FFmpeg 추출과 yt-dlp API를 검사한다. 실제 YouTube 다운로드도 검사하려면 권한을 확보한 URL을 지정한다.

```powershell
$env:LECTURE_TEST_URL = "권한을 확보한 실제 영상 URL"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

실제 YouTube 다운로드는 URL 미지정 시 건너뛴다. FFmpeg 경로는 `FFMPEG_PATH` 환경변수 또는 CLI의 `--ffmpeg`로 지정할 수 있다.
