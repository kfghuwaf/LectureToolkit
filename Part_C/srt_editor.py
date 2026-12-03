"""SRT 문장 수정, 싱크 조절, UTF-8 저장. Subtitle Edit 5 CLI 연동."""
from __future__ import annotations
import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .c_support import srt_input, srt_output, run_seconv
else:
    from c_support import srt_input, srt_output, run_seconv

TIME_PATTERN = re.compile(
    r'^(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*'
    r'(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})(.*)$'
)


@dataclass
class SubtitleCue:
    index: int
    start_ms: int
    end_ms: int
    lines: list[str]
    extra_header: str = ''


def _parse_ms(hours, minutes, seconds, millis):
    h, m, s, ms = map(int, (hours, minutes, seconds, millis))
    if m >= 60 or s >= 60:
        raise ValueError('잘못된 시간 형식입니다.')
    return h * 3600000 + m * 60000 + s * 1000 + ms


def _format_ms(ms):
    if ms < 0:
        raise ValueError('음수 시간은 저장할 수 없습니다.')
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f'{h:02d}:{m:02d}:{s:02d},{milli:03d}'


def load_srt_cues(input_path):
    raw = srt_input(input_path).read_text(encoding='utf-8-sig').strip()
    if not raw:
        raise ValueError('빈 SRT 파일입니다.')
    cues, seen = [], set()
    for pos, block in enumerate(re.split(r'\n[ \t]*\n+', raw), 1):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError(f'{pos}번째 자막 블록 형식이 잘못되었습니다.')
        index = int(lines[0])
        match = TIME_PATTERN.fullmatch(lines[1].strip())
        if not match or index in seen or index < 1:
            raise ValueError(f'{pos}번째 자막 번호 또는 시간 형식이 잘못되었습니다.')
        start = _parse_ms(*match.group(1, 2, 3, 4))
        end = _parse_ms(*match.group(5, 6, 7, 8))
        if end <= start:
            raise ValueError(f'{index}번 자막 종료 시간이 시작 시간보다 늦어야 합니다.')
        seen.add(index)
        cues.append(SubtitleCue(index, start, end, lines[2:], match.group(9)))
    return cues


def format_srt_text(cues, renumber=True):
    chunks = []
    for pos, cue in enumerate(cues, 1):
        no = pos if renumber else cue.index
        body = '\n'.join(cue.lines)
        if not body.strip() or any(not line.strip() for line in cue.lines):
            raise ValueError(f'{no}번 자막 내용은 비어 있을 수 없습니다.')
        if cue.end_ms <= cue.start_ms:
            raise ValueError(f'{no}번 자막 시간이 잘못되었습니다.')
        chunks.append(f'{no}\n{_format_ms(cue.start_ms)} --> '
                      f'{_format_ms(cue.end_ms)}{cue.extra_header}\n{body}')
    if not chunks:
        raise ValueError('저장할 자막이 없습니다.')
    return '\n\n'.join(chunks) + '\n'


def _save_with_engine(cues, output_path, renumber=True, *, offset_ms=0,
                      seconv=None, progress=None):
    out = srt_output(output_path)
    if any(c.start_ms + offset_ms < 0 for c in cues):
        raise ValueError('싱크 조절 결과가 0초 이전입니다. 이동량을 줄이세요.')
    # 별도 임시 폴더를 사용해 원본/기존 결과물을 보호한다.
    with TemporaryDirectory(prefix='lecturetoolkit_c_') as tmp:
        base = Path(tmp)
        source = base / 'input.srt'
        target = base / 'engine' / 'result.srt'
        target.parent.mkdir()
        # 문장 편집은 Python, 실제 시간 이동과 SRT 내보내기는 Subtitle Edit 담당.
        source.write_text(format_srt_text(cues, renumber), encoding='utf-8-sig')
        run_seconv(source, target, offset_ms, executable=seconv, progress=progress)
        result = load_srt_cues(target)
        if len(result) != len(cues):
            raise RuntimeError('Subtitle Edit 처리 후 자막 개수가 달라졌습니다.')
        for pos, (before, after) in enumerate(zip(cues, result), 1):
            if (after.start_ms, after.end_ms) != (before.start_ms + offset_ms,
                                                  before.end_ms + offset_ms):
                raise RuntimeError(f'{pos}번째 자막의 시간 이동 결과가 일치하지 않습니다.')
            if after.lines != before.lines:
                raise RuntimeError(f'{pos}번째 자막의 내용이 엔진 처리 중 변경되었습니다.')
            # 엔진이 번호를 다시 매겨도 기존 번호 유지 옵션을 보장한다.
            after.index = pos if renumber else before.index
        out.parent.mkdir(parents=True, exist_ok=True)
        # x 모드: 검사 이후 다른 작업이 파일을 만들어도 덮어쓰지 않는다.
        content = format_srt_text(result, renumber=False)
        with out.open('x', encoding='utf-8', newline='\n') as f:
            f.write(content)
    return out


def save_srt_file(cues, output_path, renumber=True, *, seconv=None, progress=None):
    return _save_with_engine(cues, output_path, renumber, seconv=seconv, progress=progress)


def _edit_cues(cues, cue_index=None, new_text=None, find_str=None, replace_str=''):
    if (cue_index is None) != (new_text is None):
        raise ValueError('자막 번호와 새 내용은 함께 지정해야 합니다.')
    if find_str == '':
        raise ValueError('검색 문자열은 비어 있을 수 없습니다.')
    if find_str is not None:
        for cue in cues:
            cue.lines = [line.replace(find_str, replace_str) for line in cue.lines]
    if cue_index is not None:
        for cue in cues:
            if cue.index == cue_index:
                cue.lines = new_text.replace('\\n', '\n').splitlines()
                break
        else:
            raise ValueError(f'자막 번호 {cue_index}번을 찾을 수 없습니다.')
    return cues


def edit_srt_text(input_path, output_path, *, cue_index=None, new_text=None,
                  find_str=None, replace_str='', renumber=True, seconv=None, progress=None):
    cues = _edit_cues(load_srt_cues(input_path), cue_index, new_text, find_str, replace_str)
    return save_srt_file(cues, output_path, renumber, seconv=seconv, progress=progress)


def shift_srt_sync(input_path, output_path, offset_ms, *, renumber=True,
                   seconv=None, progress=None):
    return _save_with_engine(load_srt_cues(input_path), output_path, renumber,
                             offset_ms=int(offset_ms), seconv=seconv, progress=progress)


def build_parser():
    parser = argparse.ArgumentParser(description='Subtitle Edit 기반 SRT 편집 도구')
    parser.add_argument('input_srt')
    parser.add_argument('-o', '--output', help='출력 SRT 경로')
    parser.add_argument('--output-dir', default='output', help='기본 출력 폴더')
    parser.add_argument('--shift-ms', type=int, default=0)
    parser.add_argument('--index', type=int)
    parser.add_argument('--text')
    parser.add_argument('--find')
    parser.add_argument('--replace', default='')
    parser.add_argument('--keep-index', action='store_true')
    parser.add_argument('--seconv', help='Subtitle Edit 5 seconv 실행 파일 경로')
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.index is None) != (args.text is None):
        parser.error('--index와 --text는 함께 지정해야 합니다.')
    try:
        source = srt_input(args.input_srt)
        out = args.output or Path(args.output_dir) / f'{source.stem}.edited.srt'
        cues = _edit_cues(load_srt_cues(source), args.index, args.text,
                          args.find, args.replace)
        saved = _save_with_engine(cues, out, not args.keep_index,
                                  offset_ms=args.shift_ms, seconv=args.seconv,
                                  progress=print)
        print(f'저장 완료: {saved}')
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'오류: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
