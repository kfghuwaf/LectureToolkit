"""FFmpeg로 MP3 또는 Whisper용 PCM WAV를 생성한다."""
import argparse
from collections import deque
import math
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time

if __package__:
    from .a_support import executable, input_file, output_folder, publish, notify
else:
    from a_support import executable, input_file, output_folder, publish, notify

BITRATES = ("64k", "96k", "128k", "160k", "192k", "256k", "320k")


def _duration(source, ffmpeg, progress, timeout):
    """같은 FFmpeg 배포본의 ffprobe를 우선 재사용한다."""
    sibling = Path(ffmpeg).with_name('ffprobe.exe' if os.name == 'nt' else 'ffprobe')
    try:
        probe = executable(os.environ.get('FFPROBE_PATH') or
                           (str(sibling) if sibling.is_file() else None),
                           'FFPROBE_PATH', 'ffprobe', 'ffprobe 경로를 확인하세요.')
        result = subprocess.run(
            [probe, '-v', 'error', '-show_entries', 'format=duration',
             '-of', 'default=noprint_wrappers=1:nokey=1', str(source)],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=timeout, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        duration = float(result.stdout.strip())
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError('유효하지 않은 영상 길이')
        return duration
    except (OSError, ValueError, subprocess.SubprocessError):
        # 기존처럼 ffmpeg만 있어도 추출 가능하며, 임의의 백분율은 표시하지 않는다.
        notify(progress, '음성 추출: 전체 길이 확인 불가 (ffprobe 확인), 진행률 미정')
        return None


def _run_ffmpeg(command, duration, progress, timeout):
    """파이프를 계속 읽어 교착을 막고, 출력이 멈춰도 제한 시간을 적용한다."""
    lines = queue.Queue()
    tail = deque(maxlen=40)
    deadline = time.monotonic() + timeout if timeout is not None else None
    process = subprocess.Popen(
        [str(arg) for arg in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding='utf-8', errors='replace', bufsize=1,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

    def read_lines():
        try:
            for line in process.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    reader = threading.Thread(target=read_lines, daemon=True)
    reader.start()
    previous = 0
    try:
        if duration is not None:
            notify(progress, '음성 추출 0%')
        while True:
            remaining = max(0, deadline - time.monotonic()) if deadline else None
            line = lines.get(timeout=remaining)
            if line is None:
                break
            tail.append(line)
            if duration is not None and line.startswith('out_time_us='):
                try:
                    seconds = int(line.partition('=')[2]) / 1_000_000
                except ValueError:
                    continue
                percent = min(99, max(previous, int(seconds / duration * 100)))
                if percent > previous:
                    notify(progress, f'음성 추출 {percent}%')
                    previous = percent
        remaining = max(0, deadline - time.monotonic()) if deadline else None
        code = process.wait(timeout=remaining)
        if code:
            raise RuntimeError(f'FFmpeg 실패 ({code}):\n' + ''.join(tail)[-4000:])
    except (queue.Empty, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f'작업 제한 시간({timeout}초)을 초과했습니다.') from exc
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()
        reader.join()
        process.stdout.close()


def _extract(video_path, output_dir, extension, options, ffmpeg_path, progress, timeout):
    source = input_file(video_path, ".mp4")
    folder = output_folder(output_dir)
    target = folder / (source.stem + extension)
    if target.exists():
        raise FileExistsError(f"출력이 이미 있습니다: {target}")
    ffmpeg = executable(ffmpeg_path, "FFMPEG_PATH", "ffmpeg", "FFmpeg를 설치하고 PATH 또는 FFMPEG_PATH를 설정하세요. README.md 참고.")
    duration = _duration(source, ffmpeg, progress, min(timeout, 30) if timeout is not None else 30)
    with tempfile.TemporaryDirectory(prefix="audio_", dir=folder) as temp:
        staged = Path(temp) / ("audio" + extension)
        command = [
            ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
            "-nostats", "-progress", "pipe:1", "-stats_period", "0.2",
            "-i", source, "-map", "0:a:0", "-vn", *options, staged,
        ]
        _run_ffmpeg(command, duration, progress, timeout)
        result = publish(staged, target)
    notify(progress, '음성 추출 100%')
    return result


def extract_mp3(video_path, output_dir, bitrate="192k", *, ffmpeg_path=None, progress=None, timeout=3600):
    if bitrate not in BITRATES:
        raise ValueError(f"지원 비트레이트: {', '.join(BITRATES)}")
    return _extract(video_path, output_dir, ".mp3", ["-c:a", "libmp3lame", "-b:a", bitrate], ffmpeg_path, progress, timeout)


def extract_wav(video_path, output_dir, *, ffmpeg_path=None, progress=None, timeout=3600):
    return _extract(video_path, output_dir, ".wav", ["-c:a", "pcm_s16le", "-ar", "16000", "-ac", "1"], ffmpeg_path, progress, timeout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="로컬 MP4 경로")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--format", choices=["mp3", "wav"], default="wav")
    parser.add_argument("--bitrate", choices=BITRATES, default="192k")
    parser.add_argument("--ffmpeg", default=None)
    args = parser.parse_args()
    try:
        options = dict(ffmpeg_path=args.ffmpeg, progress=print)
        if args.format == "mp3":
            result = extract_mp3(args.video, args.output_dir, args.bitrate, **options)
        else:
            result = extract_wav(args.video, args.output_dir, **options)
        print(result)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"오류: {exc}\n")


if __name__ == "__main__":
    main()
