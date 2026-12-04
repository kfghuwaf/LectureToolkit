# Part_B - 음성 인식 및 자막 번역

## 사용 오픈소스
- whisper.cpp
- Argos Translate

## 주요 기능
- WAV 음성 파일 인식
- 원본 언어 SRT 자막 생성
- 한국어 SRT 자막 번역
- 기존 자막 번호 및 타임스탬프 유지
- 각 기능의 독립 실행 지원

## 설치 방법

whisper.cpp 실행 파일과 ggml-base.bin 모델을 설치합니다.

Python 라이브러리 설치:
`pip install -r requirements.txt`

번역 모델 설치:
`argospm update`
`argospm install translate-en_ko`

## 실행 방법

음성 인식:
`python speech_to_srt.py input.wav -l en`

자막 번역:
`python translate_srt.py original.srt -l en`

## GUI 통합용 함수
- speech_to_srt(input_file, output_file, language)
- translate_srt(input_file, output_file, source_lang)

## 참고 사항
영어에서 한국어로 번역하는 모델을 기본으로 사용합니다.

Windows 환경에서는 WHISPER_CLI 및 WHISPER_MODEL 환경 변수에 whisper.cpp 실행 파일과 모델 경로를 설정해야 합니다.

Windows Python 3.12 x64에서 whisper.cpp와 Argos 모델을 이용한 실제 GUI 연동을 검증했습니다.
최종 설치·실행·테스트 방법은 루트 [README.md](../README.md)와 [TEST_RESULTS.md](../TEST_RESULTS.md)를 참고하세요.
두 함수는 기존 위치 인자를 유지하며 선택적 `progress=문자열_콜백`을 지원합니다.
음성 인식은 `timeout=3600`을 기본으로 사용합니다. 기존 출력 파일은 덮어쓰지 않습니다.
