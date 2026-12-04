"""권한을 확보한 YouTube 영상 한 개를 yt-dlp로 다운로드한다."""
import argparse
from pathlib import Path
import re
import tempfile
from urllib.parse import urlparse, parse_qs

if __package__:
    from .a_support import executable, output_folder, publish, notify
else:
    from a_support import executable, output_folder, publish, notify


def validate_url(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
        raise ValueError("http(s) YouTube 영상 URL을 입력하세요.")
    if host == "youtu.be":
        video_id = parsed.path.strip("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        else:
            match = re.fullmatch(r"/(?:shorts|embed|live)/([\w-]+)/*", parsed.path)
            video_id = match.group(1) if match else ""
    else:
        video_id = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("유효한 YouTube 단일 영상 URL이 필요합니다. 채널/재생목록은 지원하지 않습니다.")
    return "https://www.youtube.com/watch?v=" + video_id


def _engine():
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError("yt-dlp 미설치: python -m pip install -r requirements.txt") from exc
    return yt_dlp


def get_video_info(url):
    url = validate_url(url)
    engine = _engine()
    try:
        with engine.YoutubeDL({"noplaylist": True, "quiet": True, "socket_timeout": 30}) as ydl:
            info = ydl.extract_info(url, download=False)
    except engine.utils.DownloadError as exc:
        raise RuntimeError(f"영상 정보 조회 실패: {exc}") from exc

    if not info:
        raise RuntimeError("영상 정보를 가져오지 못했습니다.")
    heights = sorted({item["height"] for item in info.get("formats", []) if item.get("height")})
    return {"title": info.get("title", "제목 없음"), "heights": heights, "id": info.get("id")}


def download_video(url, output_dir, quality="720", *, ffmpeg_path=None, progress=None):
    url = validate_url(url)
    quality = str(quality).lower().removesuffix("p")
    if quality != "best" and (not quality.isdigit() or not 144 <= int(quality) <= 4320):
        raise ValueError("quality는 best 또는 144~4320 사이의 높이입니다(예: 720).")
    ffmpeg = executable(ffmpeg_path, "FFMPEG_PATH", "ffmpeg", "FFmpeg 설치 후 PATH 또는 FFMPEG_PATH를 설정하세요.")
    engine = _engine()
    folder = output_folder(output_dir)
    ceiling = "" if quality == "best" else f"[height<={int(quality)}]"

    def hook(data):
        total = data.get("total_bytes") or data.get("total_bytes_estimate")
        if data.get("status") == "downloading":
            amount = data.get("downloaded_bytes", 0)
            notify(progress, f"다운로드 {amount / total:.0%}" if total else f"다운로드 {amount} bytes")
        elif data.get("status") == "finished":
            notify(progress, "스트림 다운로드 완료, MP4 병합 중...")

    # 다운로드가 끝난 파일만 최종 폴더에 저장한다.
    with tempfile.TemporaryDirectory(prefix="download_", dir=folder) as temp:
        options = {
            "format": f"bv[ext=mp4]{ceiling}+ba[ext=m4a]/b[ext=mp4]{ceiling}",
            "merge_output_format": "mp4", "noplaylist": True,
            "paths": {"home": temp}, "outtmpl": "%(title).100s [%(id)s].%(ext)s",
            "windowsfilenames": True, "quiet": True, "noprogress": True, "socket_timeout": 30,
            "retries": 3, "ffmpeg_location": str(Path(ffmpeg).parent),
            "progress_hooks": [hook],
        }
        try:
            with engine.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
        except engine.utils.DownloadError as exc:
            raise RuntimeError(f"다운로드 실패: {exc}. 권한/네트워크/yt-dlp 버전을 확인하세요.") from exc

        if not info:
            raise RuntimeError("다운로드 결과가 없습니다.")
        notify(progress, f"영상 제목: {info.get('title', '제목 없음')}")
        files = list(Path(temp).glob("*.mp4"))
        if len(files) != 1:
            raise RuntimeError("MP4 출력 파일을 하나로 확인할 수 없습니다.")
        result = publish(files[0], folder / files[0].name)
    notify(progress, "저장 완료")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--quality", default="720", help="최대 높이(720, 1080 등) 또는 best")
    parser.add_argument("--info", action="store_true", help="제목/지원 높이만 확인")
    parser.add_argument("--ffmpeg")
    args = parser.parse_args()
    try:
        if args.info:
            info = get_video_info(args.url)
            print(f"제목: {info['title']}\n지원 높이: {info['heights']}")
        else:
            print(download_video(args.url, args.output_dir, args.quality, ffmpeg_path=args.ffmpeg, progress=print))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"오류: {exc}\n")


if __name__ == "__main__":
    main()
