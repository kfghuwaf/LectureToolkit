
import subprocess
import argparse
import os
from pathlib import Path


def speech_to_srt(input_file, output_file="original.srt",
                  language="auto"):

    whisper = os.environ.get(
        "WHISPER_CLI",
        str(Path.home() / "tools/whisper.cpp/build/bin/whisper-cli")
    )

    model = os.environ.get(
        "WHISPER_MODEL",
        str(Path.home() / "tools/whisper.cpp/models/ggml-base.bin")
    )

    if not Path(input_file).is_file():
        raise FileNotFoundError("음성 파일이 없습니다.")

    output = Path(output_file)

    if output.suffix != ".srt":
        raise ValueError("출력 파일은 .srt 형식이어야 합니다.")

    command = [
        whisper,
        "-m", model,
        "-f", str(input_file),
        "-l", language,
        "-osrt",
        "-of", str(output.with_suffix(""))
    ]

    subprocess.run(command, check=True)

    if not output.is_file():
        raise RuntimeError("자막 생성 실패")

    print("원본 자막 생성 완료:", output)
    return str(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("-o", default="original.srt")
    parser.add_argument("-l", default="auto")
    args = parser.parse_args()

    speech_to_srt(args.input, args.o, args.l)
