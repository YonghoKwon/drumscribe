"""Install the main branch's PC interface without Node or a GitHub login."""
from http.client import HTTPException
import json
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


def build_files(folder):
    manifest = json.loads((folder / ".vite/manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("index.html"), dict):
        raise ValueError("첫 화면의 빌드 정보가 없습니다.")
    files = set()
    for entry in manifest.values():
        if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
            raise ValueError("빌드 파일 정보가 올바르지 않습니다.")
        files.add(entry["file"])
        for key in ("css", "assets", "imports", "dynamicImports"):
            items = entry.get(key, [])
            if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
                raise ValueError("빌드 의존성 정보가 올바르지 않습니다.")
            if key in ("css", "assets"):
                files.update(items)
            elif not all(item in manifest for item in items):
                raise ValueError("빌드에 필요한 모듈 정보가 빠졌습니다.")
    return manifest["index.html"]["file"], files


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
        if ".vite/manifest.json" not in bundle.namelist():
            raise ValueError("화면 빌드 정보가 없습니다.")
        available = {item.filename for item in bundle.infolist() if not item.is_dir() and item.file_size}
        bundle.extractall(folder)

    page = (folder / "index.html").read_text(encoding="utf-8")
    paths = re.findall(r'(?:src|href)="/app/([^"]+)"', page)
    entry, files = build_files(folder)
    if not entry.endswith(".js") or entry not in paths or not files.union(paths) <= available:
        raise ValueError("화면에 필요한 파일이 빠졌거나 비어 있습니다.")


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
