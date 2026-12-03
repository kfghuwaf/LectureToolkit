# LectureToolkit

강의 영상 다운로드 및 음성 인식·번역·자막 제작 도구입니다.

## 주요 기능

| 주요 기능 | 사용 오픈소스 | 설명 |
|---|---|---|
| 영상 다운로드 | yt-dlp | 온라인 강의 영상 다운로드 |
| 음성 추출 | FFmpeg | 영상에서 MP3 및 WAV 음성 추출 |
| 음성 인식 | whisper.cpp | 음성을 인식하여 SRT 자막 생성 |
| 자막 번역 | Argos Translate | 원본 자막을 한국어로 번역 |
| 자막 편집 | Subtitle Edit | 자막 내용 수정 및 싱크 조절 |
| 자막 삽입 | FFmpeg | 영상에 자막을 삽입하여 MP4 파일 생성 |

## 개발 환경

- OS: Windows 10/11 (64-bit)
- Language: Python 3.12 (64-bit)
- Version Control: Git
- Collaboration: GitHub

## 공동 개발

각 담당자는 작업 브랜치에서 개발하고 Pull Request를 생성합니다.
다른 팀원 1명 이상이 검토 및 승인한 후 main에 병합합니다.

초기 코드는 AI 지원을 받아 작성했으며, 통합 GUI는 추후 개발 예정입니다.

## 이용 목적 및 주의사항

다운로드 및 가공 권한 확보된 영상만 사용합니다.
