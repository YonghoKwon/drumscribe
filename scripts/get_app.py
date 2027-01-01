"""Install the main branch's PC interface without Node or a GitHub login."""
from http.client import HTTPException
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://yonghokwon.github.io/drumscribe/app.zip"
LIMIT = 64 * 1024 * 1024


def unpack(archive, folder):
    with ZipFile(archive) as bundle:
        if sum(item.file_size for item in bundle.infolist()) > LIMIT:
            raise ValueError("화면 파일이 너무 큽니다.")
        names = set()
        for item in bundle.infolist():
            name = item.filename
            if (not re.fullmatch(r"[A-Za-z0-9_./-]+", name)
                    or any(part in ("", ".", "..") or part.endswith(".")
                           for part in name.removesuffix("/").split("/"))
                    or name.lower() in names):
                raise ValueError("화면 파일 이름이 올바르지 않습니다.")
            names.add(name.lower())
        if ".vite/manifest.json" not in names:
            raise ValueError("화면 빌드 정보가 없습니다.")
        bundle.extractall(folder)

    page = (folder / "index.html").read_text(encoding="utf-8")
    paths = re.findall(r'(?:src|href)="/app/([^"]+)"', page)
    if not any(path.endswith(".js") for path in paths) or any(
        path.lower() not in names or not (folder / path).is_file()
        or not (folder / path).stat().st_size for path in paths
    ):
        raise ValueError("첫 화면에 필요한 파일이 빠졌습니다.")


def install(root=ROOT):
    dist = root / "dist"
    backup = root / "dist.previous"
    if (backup.exists() or backup.is_symlink() or dist.is_symlink() or dist.is_junction()
            or (dist.exists() and not (dist / ".vite/manifest.json").is_file())):
        raise ValueError("기존 dist 또는 dist.previous 폴더를 확인하세요. 덮어쓰지 않았습니다.")

    with TemporaryDirectory(dir=root) as tmp:
        archive = Path(tmp) / "app.zip"
        ready = Path(tmp) / "ready"
        with urlopen(URL, timeout=60) as response, archive.open("wb") as output:
            while chunk := response.read(128 * 1024):
                if output.tell() + len(chunk) > LIMIT:
                    raise ValueError("다운로드가 너무 큽니다.")
                output.write(chunk)
        unpack(archive, ready)

        previous = dist.exists()
        if previous:
            dist.rename(backup)
        try:
            ready.rename(dist)
        except OSError:
            if previous:
                backup.rename(dist)
            raise
        if previous:
            try:
                shutil.rmtree(backup)
            except OSError as error:
                print(f"이전 화면 정리 실패. 다음 설치 전에 {backup} 폴더를 확인하세요. {error}", file=sys.stderr)


if __name__ == "__main__":
    try:
        install()
    except (OSError, HTTPException, BadZipFile, ValueError, RuntimeError) as error:
        raise SystemExit(f"화면 설치 실패: {error}") from None
    print("화면 설치 완료. 서버를 다시 시작하고 /app/을 여세요.")
