import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pytest

from scripts import get_app

MANIFEST = json.dumps({
    "index.html": {"file": "assets/main.js", "isEntry": True, "css": ["assets/main.css"],
                   "assets": ["assets/font.woff2"], "dynamicImports": ["detail"]},
    "detail": {"file": "assets/detail.js"},
})


@pytest.fixture
def package(tmp_path, monkeypatch):
    archive = tmp_path / "app.zip"
    monkeypatch.setattr(get_app, "URL", archive.as_uri())
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("index.html", '<script src="/app/assets/main.js"></script>')
        bundle.writestr(".vite/manifest.json", MANIFEST)
        bundle.writestr("assets/main.js", "first")
        bundle.writestr("assets/main.css", "body{}")
        bundle.writestr("assets/font.woff2", "font")
        bundle.writestr("assets/detail.js", "detail")
    get_app.install(tmp_path)
    return archive


@pytest.mark.parametrize("missing", ["assets/font.woff2", "assets/main.css", "assets/detail.js"])
def test_incomplete_build_keeps_previous(package, tmp_path, missing):
    with ZipFile(package) as bundle:
        files = {name: bundle.read(name) for name in bundle.namelist() if name != missing}
    with ZipFile(package, "w") as bundle:
        for name, contents in files.items():
            bundle.writestr(name, contents)
    with pytest.raises(ValueError):
        get_app.install(tmp_path)
    assert (tmp_path / "dist" / missing).is_file()


def test_update(package, tmp_path):
    script = tmp_path / "dist/assets/main.js"
    assert script.read_text() == "first"
    script.write_text("old")
    get_app.install(tmp_path)
    assert script.read_text() == "first"
    assert not (tmp_path / "dist.previous").exists()


@pytest.mark.parametrize("failure", ["broken", "missing", "escape", "locked"])
def test_keep_previous(package, tmp_path, monkeypatch, failure):
    script = tmp_path / "dist/assets/main.js"
    script.write_text("old")
    if failure == "broken":
        package.write_bytes(b"broken")
    elif failure == "missing":
        with ZipFile(package, "w") as bundle:
            bundle.writestr(".vite/manifest.json", MANIFEST)
            bundle.writestr("index.html", '<script src="/app/assets/missing.js"></script>')
    elif failure == "escape":
        with ZipFile(package, "a") as bundle:
            bundle.writestr("../outside", "no")
    else:
        rename = Path.rename

        def locked(path, target):
            if path.name == "ready":
                raise PermissionError("locked")
            return rename(path, target)

        monkeypatch.setattr(Path, "rename", locked)
    with pytest.raises((BadZipFile, ValueError, PermissionError)):
        get_app.install(tmp_path)
    assert script.read_text() == "old"
    assert not (tmp_path / "dist.previous").exists()


def test_cleanup_warning(package, tmp_path, monkeypatch, capsys):
    remove = get_app.shutil.rmtree

    def locked(path, *args, **kwargs):
        if Path(path).name == "dist.previous":
            raise PermissionError("locked")
        return remove(path, *args, **kwargs)

    monkeypatch.setattr(get_app.shutil, "rmtree", locked)
    get_app.install(tmp_path)
    assert "dist.previous" in capsys.readouterr().err
    assert (tmp_path / "dist/assets/main.js").read_text() == "first"
