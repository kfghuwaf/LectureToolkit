"""FFmpeg를 이용해 SRT 자막을 MP4 영상에 직접 합성한다."""
from __future__ import annotations
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .srt_editor import load_srt_cues
else:
    from srt_editor import load_srt_cues

DEFAULT_OUTPUT = Path(__file__).resolve().parent / 'output'


def _find_ffmpeg(executable=None):
    value = executable or os.environ.get('FFMPEG_PATH') or 'ffmpeg'
    found = shutil.which(str(value))
    if found:
        return str(Path(found).resolve())
    path = Path(value).expanduser()
    if path.is_file():
        return str(path.resolve())
    raise FileNotFoundError('FFmpeg를 찾을 수 없습니다. PATH, FFMPEG_PATH 또는 --ffmpeg를 확인하세요.')


def insert_subtitles(video_path, srt_path, output_path=None, *,
                     output_dir=None, ffmpeg=None, progress=None):
    """SRT를 영상에 합성하고 생성된 MP4의 절대 경로 Path를 반환한다."""
    video = Path(video_path).expanduser().resolve()
    subtitle = Path(srt_path).expanduser().resolve()
    if video.suffix.lower() != '.mp4':
        raise ValueError('입력 영상은 MP4 형식이어야 합니다.')
    if not video.is_file():
        raise FileNotFoundError(f'입력 영상이 없습니다: {video}')
    # 기존 SRT 검증 함수를 재사용한다. Subtitle Edit 실행은 필요 없다.
    load_srt_cues(subtitle)
    if output_path is not None and output_dir is not None:
        raise ValueError('출력 파일과 출력 폴더는 동시에 지정할 수 없습니다.')
    if output_path is None:
        directory = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT
        output_path = directory / f'{video.stem}.subtitled.mp4'
    out = Path(output_path).expanduser().resolve()
    if out.suffix.lower() != '.mp4':
        raise ValueError('출력 파일은 MP4 형식이어야 합니다.')
    if out.exists():
        raise FileExistsError(f'기존 파일은 덮어쓰지 않습니다: {out}')
    executable = _find_ffmpeg(ffmpeg)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='lecturetoolkit_ffmpeg_', dir=out.parent) as tmp:
        work = Path(tmp)
        # 필터에는 단순 상대 경로만 전달해 Windows 드라이브 문자와 특수문자 문제를 피한다.
        (work / 'subtitle.srt').write_text(subtitle.read_text(encoding='utf-8-sig'), encoding='utf-8')
        vf = 'subtitles=filename=subtitle.srt:charenc=UTF-8'
        if os.name == 'nt':
            vf += ":force_style='FontName=Malgun Gothic'"
        vf += ',pad=ceil(iw/2)*2:ceil(ih/2)*2'
        staged = work / 'result.mp4'
        cmd = [executable, '-hide_banner', '-loglevel', 'error', '-nostdin', '-n',
               '-i', str(video), '-map', '0:v:0', '-map', '0:a:0?', '-vf', vf,
               '-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-pix_fmt', 'yuv420p',
               '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(staged)]
        if progress:
            progress('FFmpeg 자막 삽입 중...')
        result = subprocess.run(cmd, cwd=work, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', check=False,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode != 0:
            raise RuntimeError(f'FFmpeg 실행 실패 ({result.returncode}): {result.stderr or result.stdout}')
        if not staged.is_file() or staged.stat().st_size == 0:
            raise RuntimeError('FFmpeg가 MP4 결과 파일을 생성하지 않았습니다.')
        # 성공한 결과만 공개하고 기존 파일은 경쟁 상황에서도 덮어쓰지 않는다.
        with staged.open('rb') as source:
            with out.open('xb') as target:
                try:
                    shutil.copyfileobj(source, target)
                except BaseException:
                    target.close()
                    out.unlink(missing_ok=True)
                    raise
    if progress:
        progress(f'자막 삽입 완료: {out}')
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description='FFmpeg MP4 자막 삽입')
    parser.add_argument('video', help='입력 MP4 파일')
    parser.add_argument('subtitle', help='입력 UTF-8 SRT 파일')
    output = parser.add_mutually_exclusive_group()
    output.add_argument('-o', '--output', help='출력 MP4 파일')
    output.add_argument('--output-dir', help='출력 폴더')
    parser.add_argument('--ffmpeg', help='FFmpeg 실행 파일 경로')
    args = parser.parse_args(argv)
    try:
        insert_subtitles(args.video, args.subtitle, args.output,
                         output_dir=args.output_dir, ffmpeg=args.ffmpeg, progress=print)
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'오류: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
