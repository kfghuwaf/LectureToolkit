"""Part_C의 경로 확인 및 Subtitle Edit CLI 실행 도우미."""
import os
import shutil
import subprocess
from pathlib import Path


def srt_input(value):
    path = Path(value).expanduser().resolve()
    if path.suffix.lower() != '.srt':
        raise ValueError('입력 파일은 .srt 형식이어야 합니다.')
    if not path.is_file():
        raise FileNotFoundError(f'입력 파일이 없습니다: {path}')
    return path


def srt_output(value):
    path = Path(value).expanduser().resolve()
    if path.suffix.lower() != '.srt':
        raise ValueError('출력 파일은 .srt 형식이어야 합니다.')
    if path.exists():
        raise FileExistsError(f'기존 파일은 덮어쓰지 않습니다: {path}')
    return path


def find_seconv(executable=None):
    value = executable or os.environ.get('SUBTITLE_EDIT_PATH') or 'seconv'
    found = shutil.which(str(value))
    if found:
        return str(Path(found).resolve())
    path = Path(value).expanduser()
    if path.is_file():
        return str(path.resolve())
    raise FileNotFoundError('Subtitle Edit 5의 seconv 실행 파일을 찾을 수 없습니다. '
                            'SUBTITLE_EDIT_PATH 또는 --seconv를 설정하세요.')


def run_seconv(source, target, offset_ms=0, *, executable=None, progress=None):
    """실제 Subtitle Edit 5 엔진으로 SubRip 변환과 시간 이동을 실행한다."""
    source, target = Path(source).resolve(), Path(target).resolve()
    command = [find_seconv(executable), str(source), 'subrip',
               '--encoding:utf-8-no-bom', f'--output-folder:{target.parent}',
               f'--output-filename:{target.name}', f'--offset:{offset_ms}']
    if progress:
        progress('Subtitle Edit 처리 중...')
    result = subprocess.run(command, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', check=False,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode != 0:
        raise RuntimeError(f'Subtitle Edit 실행 실패 ({result.returncode}): '
                           f'{result.stderr or result.stdout}')
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError('Subtitle Edit가 SRT 결과 파일을 생성하지 않았습니다.')
    if progress:
        progress('Subtitle Edit 처리 완료')
    return target
