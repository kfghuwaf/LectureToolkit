"""LectureToolkit 기존 기능 호출 및 결과 경로 관리."""
from __future__ import annotations

import importlib
import tempfile
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ROOT / 'output'


def _api(module, function):
    return getattr(importlib.import_module(module), function)


def _input(value, suffix):
    if not str(value).strip():
        raise ValueError('입력 파일을 선택하세요.')
    p = Path(value).expanduser().resolve()
    if not p.is_file():
        raise FileNotFoundError(f'입력 파일이 없습니다: {p}')
    if p.suffix.lower() != suffix:
        raise ValueError(f'{suffix} 파일을 선택하세요.')
    return p


def _job(output_dir, label):
    if not str(output_dir).strip():
        raise ValueError('저장 폴더를 선택하세요.')
    root = Path(output_dir).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / f'{label}_{uuid4().hex[:12]}'
    path.mkdir()
    return path


def _result(value, folder, suffix):
    p = Path(value).expanduser().resolve()
    if not p.is_relative_to(folder.resolve()) or p.suffix.lower() != suffix:
        raise RuntimeError(f'예상하지 않은 출력 경로: {p}')
    if not p.is_file() or p.stat().st_size == 0:
        raise RuntimeError(f'결과 파일이 없거나 비어 있습니다: {p}')
    return p


def _notify(progress, text):
    if progress is not None:
        progress(str(text))


def video_info(url, *, progress=None):
    _notify(progress, '영상 정보 조회 중...')
    return _api('Part_A.download', 'get_video_info')(url.strip())


def download(url, output_dir=DEFAULT_OUTPUT, quality='720', *, progress=None):
    folder = _job(output_dir, 'download')
    result = _api('Part_A.download', 'download_video')(
        url.strip(), folder, quality, progress=progress)
    return _result(result, folder, '.mp4')


def extract(video, output_dir=DEFAULT_OUTPUT, fmt='wav', *, progress=None):
    source = _input(video, '.mp4')
    if fmt not in ('mp3', 'wav'):
        raise ValueError('MP3 또는 WAV를 선택하세요.')
    folder = _job(output_dir, 'audio')
    func = _api('Part_A.audio', f'extract_{fmt}')
    return _result(func(source, folder, progress=progress), folder, '.' + fmt)


def recognize(wav, output_dir=DEFAULT_OUTPUT, *, progress=None):
    source = _input(wav, '.wav')
    folder = _job(output_dir, 'speech')
    target = folder / 'original.srt'
    result = _api('Part_B.speech_to_srt', 'speech_to_srt')(
        str(source), str(target), 'en', progress=progress)
    return _result(result, folder, '.srt')


def translate(srt, output_dir=DEFAULT_OUTPUT, *, progress=None):
    source = _input(srt, '.srt')
    folder = _job(output_dir, 'translation')
    _notify(progress, 'Argos Translate 영어 → 한국어 번역 중...')
    result = _api('Part_B.translate_srt', 'translate_srt')(
        str(source), str(folder / 'korean.srt'), 'en', progress=progress)
    return _result(result, folder, '.srt')


def edit(srt, output_dir=DEFAULT_OUTPUT, *, index=None, text=None,
         find=None, replacement='', shift=0, keep_index=True, progress=None):
    source = _input(srt, '.srt')
    if (index is None) != (text is None):
        raise ValueError('자막 번호와 새 내용을 함께 지정하세요.')
    if index is not None and (int(index) < 1 or not text.strip()):
        raise ValueError('자막 번호는 양수, 내용은 비어 있지 않아야 합니다.')
    if find == '':
        raise ValueError('검색 문자열을 입력하세요.')
    shift = int(shift)
    folder = _job(output_dir, 'edit')
    target = folder / 'edited.srt'
    editor = importlib.import_module('Part_C.srt_editor')
    options = dict(renumber=not keep_index, progress=progress)
    change_text = index is not None or find is not None
    if change_text and shift:
        # 공개 API만 사용하며 중간 파일은 작업 완료 후 삭제한다.
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            intermediate = editor.edit_srt_text(
                source, Path(tmp) / 'text.srt', cue_index=index, new_text=text,
                find_str=find, replace_str=replacement, **options)
            result = editor.shift_srt_sync(intermediate, target, shift, **options)
    elif change_text:
        result = editor.edit_srt_text(source, target, cue_index=index,
                    new_text=text, find_str=find, replace_str=replacement, **options)
    elif shift:
        result = editor.shift_srt_sync(source, target, shift, **options)
    else:
        result = editor.save_srt_file(editor.load_srt_cues(source), target, **options)
    return _result(result, folder, '.srt')


def insert(video, srt, output_dir=DEFAULT_OUTPUT, *, progress=None):
    video = _input(video, '.mp4')
    srt = _input(srt, '.srt')
    folder = _job(output_dir, 'video')
    result = _api('Part_C.subtitle_insert', 'insert_subtitles')(
        video, srt, output_dir=folder, progress=progress)
    return _result(result, folder, '.mp4')


# 이전 단계의 출력이 연결되는 다음 입력 필드 이름.
def next_inputs(task, result):
    value = str(result)
    if task == 'download':
        return {'audio_video': value, 'insert_video': value}
    if task == 'audio' and Path(value).suffix.lower() == '.wav':
        return {'speech_wav': value}
    if task == 'speech':
        return {'translate_srt': value}
    if task == 'translate':
        return {'edit_srt': value, 'insert_srt': value}
    if task == 'edit':
        return {'insert_srt': value}
    return {}


def check_paths(settings):
    """GUI의 설정값 검증. 비어 있는 도구 경로는 기존 환경/PATH를 사용."""
    changes = {}
    for key, value in settings.items():
        value = value.strip().strip('"')
        if not value:
            continue
        p = Path(value).expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f'{key}: 파일을 찾을 수 없습니다: {p}')
        changes[key] = str(p)
    return changes
