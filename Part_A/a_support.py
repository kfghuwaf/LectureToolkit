"""Part_A 안에서만 사용하는 파일 및 외부 프로세스 도우미."""
import os
from pathlib import Path
import shutil
import subprocess


def input_file(value, suffix):
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"입력 파일이 없습니다: {path}")
    if path.suffix.lower() != suffix:
        raise ValueError(f"{suffix} 파일이 필요합니다: {path}")
    return path


def output_folder(value):
    path = Path(value).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def executable(value, env_name, default, help_text):
    name = str(value or os.environ.get(env_name) or default)
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(f"{name} 실행 파일을 찾을 수 없습니다. {help_text}")
    return found


def notify(progress, message):
    if progress:
        progress(str(message))


def run_command(args, *, progress=None, timeout=3600, cwd=None):
    """shell을 사용하지 않아 공백/한글 경로도 인자 하나로 전달한다."""
    notify(progress, "외부 프로그램 실행 중...")
    try:
        result = subprocess.run(
            [str(arg) for arg in args], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"작업 제한 시간({timeout}초)을 초과했습니다.") from exc
    if result.returncode:
        message = (result.stderr or result.stdout)[-4000:]
        raise RuntimeError(f"외부 프로그램 실패 ({result.returncode}):\n{message}")
    notify(progress, "외부 프로그램 처리 완료")
    return result


def publish(source, destination):
    """완성된 임시 파일만 복사하고 기존 파일은 덮어쓰지 않는다."""
    source, destination = Path(source), Path(destination)
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError(f"출력 파일이 생성되지 않았거나 비어 있습니다: {source.name}")
    # xb는 같은 이름의 파일이 있으면 덮어쓰지 않고 실패한다.
    with source.open("rb") as reader, destination.open("xb") as writer:
        try:
            shutil.copyfileobj(reader, writer)
        except BaseException:
            # 저장 도중 중단되면 불완전한 결과만 지운다.
            writer.close()
            destination.unlink(missing_ok=True)
            raise
    return destination.resolve()
