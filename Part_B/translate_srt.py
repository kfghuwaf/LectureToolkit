
import argparse
import re
from pathlib import Path


def translate_srt(input_file, output_file="korean.srt",
                  source_lang="en", *, progress=None):

    output = Path(output_file)
    if output.suffix.lower() != '.srt':
        raise ValueError('출력 파일은 .srt 형식이어야 합니다.')
    if output.exists():
        raise FileExistsError(f'기존 파일은 덮어쓰지 않습니다: {output}')
    report = progress if progress is not None else print
    if source_lang != 'ko':
        import argostranslate.translate
        languages = argostranslate.translate.get_installed_languages()
        source = next((lang for lang in languages if lang.code == source_lang), None)
        target = next((lang for lang in languages if lang.code == 'ko'), None)
        translation = source.get_translation(target) if source and target else None
        if translation is None:
            raise RuntimeError(f'Argos {source_lang}→ko 모델이 없습니다. '
                               f'argospm install translate-{source_lang}_ko 를 실행하세요.')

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
            translated = translation.translate(text)

        results.append(
            f"{number}\n{timestamp}\n{translated}"
        )

        report(f'자막 {number} 번역 완료')

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8', newline='\n') as handle:
        handle.write("\n\n".join(results) + "\n")

    report(f'한국어 자막 생성 완료: {output_file}')
    return str(output_file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("-o", default="korean.srt")
    parser.add_argument("-l", default="en")
    args = parser.parse_args()

    translate_srt(args.input, args.o, args.l)
