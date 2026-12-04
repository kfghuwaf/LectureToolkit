
import subprocess
import argparse
import os
import shutil
from pathlib import Path


def speech_to_srt(input_file, output_file="original.srt",
                  language="auto", *, progress=None, timeout=3600):

    whisper = os.environ.get(
        "WHISPER_CLI",
        shutil.which('whisper-cli') or str(Path.home() / "tools/whisper.cpp/build/bin/whisper-cli")
    )

    model = os.environ.get(
        "WHISPER_MODEL",
        str(Path.home() / "tools/whisper.cpp/models/ggml-base.bin")
    )

    if not Path(input_file).is_file():
        raise FileNotFoundError("음성 파일이 없습니다.")
    if not shutil.which(whisper):
        raise FileNotFoundError('whisper-cli를 찾을 수 없습니다. WHISPER_CLI를 설정하세요.')
    if not Path(model).is_file():
        raise FileNotFoundError('Whisper 모델이 없습니다. WHISPER_MODEL을 설정하세요.')

    output = Path(output_file)

    if output.suffix.lower() != ".srt":
        raise ValueError("출력 파일은 .srt 형식이어야 합니다.")
    if output.exists():
        raise FileExistsError(f'기존 파일은 덮어쓰지 않습니다: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)

    command = [
        whisper,
        "-m", model,
        "-f", str(input_file),
        "-l", language,
        "-osrt",
        "-of", str(output.with_suffix(""))
    ]

    report = progress if progress is not None else print
    report('whisper.cpp 음성 인식 중...')
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=timeout,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise RuntimeError(f'whisper.cpp 실패 ({result.returncode}):\n'
                               + (result.stderr or result.stdout)[-4000:])
    except subprocess.TimeoutExpired as exc:
        output.unlink(missing_ok=True)
        raise RuntimeError(f'음성 인식 제한 시간({timeout}초)을 초과했습니다.') from exc
    except RuntimeError:
        output.unlink(missing_ok=True)
        raise

    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("자막 생성 실패")

    report(f'원본 자막 생성 완료: {output}')
    return str(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("-o", default="original.srt")
    parser.add_argument("-l", default="auto")
    args = parser.parse_args()

    speech_to_srt(args.input, args.o, args.l)
