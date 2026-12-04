"""FFmpeg로 MP3 또는 Whisper용 PCM WAV를 생성한다."""
import argparse
from pathlib import Path
import tempfile

if __package__:
    from .a_support import executable, input_file, output_folder, publish, run_command
else:
    from a_support import executable, input_file, output_folder, publish, run_command

BITRATES = ("64k", "96k", "128k", "160k", "192k", "256k", "320k")


def _extract(video_path, output_dir, extension, options, ffmpeg_path, progress, timeout):
    source = input_file(video_path, ".mp4")
    folder = output_folder(output_dir)
    target = folder / (source.stem + extension)
    if target.exists():
        raise FileExistsError(f"출력이 이미 있습니다: {target}")
    ffmpeg = executable(ffmpeg_path, "FFMPEG_PATH", "ffmpeg", "FFmpeg를 설치하고 PATH 또는 FFMPEG_PATH를 설정하세요. README.md 참고.")
    with tempfile.TemporaryDirectory(prefix="audio_", dir=folder) as temp:
        staged = Path(temp) / ("audio" + extension)
        command = [
            ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-n",
            "-i", source, "-map", "0:a:0", "-vn", *options, staged,
        ]
        run_command(command, progress=progress, timeout=timeout)
        return publish(staged, target)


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
