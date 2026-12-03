from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


TIME_PATTERN = re.compile(
    r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})(.*)$"
)


@dataclass
class SubtitleCue:
    index: int
    start_ms: int
    end_ms: int
    lines: list[str]
    extra_header: str = ""


def _parse_ms(hours: str, minutes: str, seconds: str, millis: str) -> int:
    return (
        int(hours) * 3_600_000
        + int(minutes) * 60_000
        + int(seconds) * 1_000
        + int(millis)
    )


def _format_ms(ms: int) -> str:
    safe_ms = max(0, int(ms))
    hours = safe_ms // 3_600_000
    rem = safe_ms % 3_600_000
    minutes = rem // 60_000
    rem = rem % 60_000
    seconds = rem // 1_000
    millis = rem % 1_000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def load_srt_cues(input_path: str | Path) -> list[SubtitleCue]:
    path = Path(input_path)
    raw = path.read_text(encoding="utf-8-sig")
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    blocks = re.split(r"\n\s*\n", normalized)
    cues: list[SubtitleCue] = []

    for block in blocks:
        lines = block.split("\n")
        if len(lines) < 2:
            continue

        try:
            idx = int(lines[0].strip())
        except ValueError:
            idx = len(cues) + 1

        match = TIME_PATTERN.match(lines[1].strip())
        if not match:
            continue

        start_ms = _parse_ms(match.group(1), match.group(2), match.group(3), match.group(4))
        end_ms = _parse_ms(match.group(5), match.group(6), match.group(7), match.group(8))
        extra = match.group(9)
        body_lines = lines[2:] if len(lines) > 2 else [""]

        cues.append(
            SubtitleCue(
                index=idx,
                start_ms=start_ms,
                end_ms=end_ms,
                lines=body_lines,
                extra_header=extra,
            )
        )

    return cues


def format_srt_text(cues: list[SubtitleCue], renumber: bool = True) -> str:
    chunks: list[str] = []
    for pos, cue in enumerate(cues, start=1):
        cue_no = pos if renumber else cue.index
        start_str = _format_ms(cue.start_ms)
        end_str = _format_ms(cue.end_ms)
        header = f"{start_str} --> {end_str}{cue.extra_header}"
        body = "\n".join(cue.lines)
        chunks.append(f"{cue_no}\n{header}\n{body}")
    return "\n\n".join(chunks) + ("\n" if chunks else "")


def save_srt_file(
    cues: list[SubtitleCue],
    output_path: str | Path,
    renumber: bool = True,
) -> Path:
    """수정된 SRT 자막을 UTF-8로 저장하고 생성된 파일 경로를 반환합니다."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(format_srt_text(cues, renumber=renumber), encoding="utf-8")
    return out


def edit_srt_text(
    input_path: str | Path,
    output_path: str | Path,
    *,
    cue_index: int | None = None,
    new_text: str | None = None,
    find_str: str | None = None,
    replace_str: str = "",
    renumber: bool = True,
) -> Path:
    """SRT 자막 내용을 수정(특정 번호 교체 또는 문자열 치환)하고 저장 경로를 반환합니다."""
    cues = load_srt_cues(input_path)

    if find_str is not None and find_str != "":
        for cue in cues:
            cue.lines = [line.replace(find_str, replace_str) for line in cue.lines]

    if cue_index is not None:
        if new_text is None:
            raise ValueError("cue_index를 지정한 경우 new_text도 함께 전달해야 합니다.")
        matched = False
        split_lines = new_text.split("\\n") if "\\n" in new_text else (new_text.splitlines() or [""])
        for cue in cues:
            if cue.index == cue_index:
                cue.lines = split_lines
                matched = True
                break
        if not matched:
            raise ValueError(f"자막 번호 {cue_index}번을 찾을 수 없습니다.")

    return save_srt_file(cues, output_path, renumber=renumber)


def shift_srt_sync(
    input_path: str | Path,
    output_path: str | Path,
    offset_ms: int,
    *,
    renumber: bool = True,
) -> Path:
    """SRT 자막 싱크를 밀리초(offset_ms) 단위로 조절하고 저장 경로를 반환합니다."""
    cues = load_srt_cues(input_path)
    delta = int(offset_ms)

    for cue in cues:
        new_start = max(0, cue.start_ms + delta)
        new_end = max(new_start, cue.end_ms + delta)
        cue.start_ms = new_start
        cue.end_ms = new_end

    return save_srt_file(cues, output_path, renumber=renumber)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="SRT 자막 내용 수정, 싱크 조절 및 저장 도구 (UTF-8)"
    )
    parser.add_argument("input_srt", help="입력 SRT 파일 경로")
    parser.add_argument("-o", "--output", required=True, help="저장할 SRT 파일 경로")
    parser.add_argument(
        "--shift-ms",
        type=int,
        default=0,
        help="싱크 조절 시간(밀리초, 예: 1000 또는 -500)",
    )
    parser.add_argument(
        "--index",
        type=int,
        default=None,
        help="내용을 수정할 자막 번호",
    )
    parser.add_argument(
        "--text",
        type=str,
        default=None,
        help="--index 자막의 새 내용",
    )
    parser.add_argument(
        "--find",
        type=str,
        default=None,
        help="찾을 문자열",
    )
    parser.add_argument(
        "--replace",
        type=str,
        default="",
        help="바꿀 문자열",
    )
    parser.add_argument(
        "--keep-index",
        action="store_true",
        help="기존 자막 번호 유지",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.index is not None and args.text is None:
        parser.error("--index를 사용할 때는 --text도 함께 지정해야 합니다.")

    try:
        renumber = not args.keep_index
        current_input = Path(args.input_srt)
        temp_stage = Path(args.output).with_suffix(".tmp_srt_stage")

        has_text_edit = (args.find is not None) or (args.index is not None)
        has_sync_edit = args.shift_ms != 0

        if has_text_edit and has_sync_edit:
            edit_srt_text(
                current_input,
                temp_stage,
                cue_index=args.index,
                new_text=args.text,
                find_str=args.find,
                replace_str=args.replace,
                renumber=renumber,
            )
            saved = shift_srt_sync(
                temp_stage,
                args.output,
                args.shift_ms,
                renumber=renumber,
            )
            if temp_stage.exists():
                temp_stage.unlink()
        elif has_text_edit:
            saved = edit_srt_text(
                current_input,
                args.output,
                cue_index=args.index,
                new_text=args.text,
                find_str=args.find,
                replace_str=args.replace,
                renumber=renumber,
            )
        elif has_sync_edit:
            saved = shift_srt_sync(
                current_input,
                args.output,
                args.shift_ms,
                renumber=renumber,
            )
        else:
            saved = save_srt_file(
                load_srt_cues(current_input),
                args.output,
                renumber=renumber,
            )

        print(f"저장 완료: {saved}")
        return 0
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
