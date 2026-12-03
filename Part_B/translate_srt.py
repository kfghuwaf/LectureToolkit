
import argparse
import re
from pathlib import Path
import argostranslate.translate


def translate_srt(input_file, output_file="korean.srt",
                  source_lang="en"):

    content = Path(input_file).read_text(
        encoding="utf-8-sig"
    )

    blocks = re.split(r"\n\s*\n", content.strip())
    results = []

    for block in blocks:
        lines = block.splitlines()

        if len(lines) < 3 or "-->" not in lines[1]:
            raise ValueError("잘못된 SRT 형식입니다.")

        # 기존 자막 번호 유지
        number = lines[0]

        # 기존 타임스탬프 유지
        timestamp = lines[1]

        # 원본 자막 내용
        text = "\n".join(lines[2:])

        # 한국어 번역
        if source_lang == "ko":
            translated = text
        else:
            translated = argostranslate.translate.translate(
                text, source_lang, "ko"
            )

        results.append(
            f"{number}\n{timestamp}\n{translated}"
        )

        print("자막", number, "번역 완료")

    Path(output_file).write_text(
        "\n\n".join(results) + "\n",
        encoding="utf-8"
    )

    print("한국어 자막 생성 완료:", output_file)
    return str(output_file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("-o", default="korean.srt")
    parser.add_argument("-l", default="en")
    args = parser.parse_args()

    translate_srt(args.input, args.o, args.l)
