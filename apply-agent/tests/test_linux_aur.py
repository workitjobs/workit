"""The AUR package (packaging/aur, KAN-1100) on a stand-in of the Linux tarball: bash reads and runs the PKGBUILD's own
package(), with no makepkg, which CI's Ubuntu lacks."""

import hashlib
import importlib.util
import io
import json
import shutil
import stat
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
spec = importlib.util.spec_from_file_location("pin_release", PACKAGING / "pin_release.py")
pin_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pin_release)

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="a Linux package: bash and GNU cp")

FILES = {"workit-auto-apply": b"#!/bin/sh\n", "VERSION": b"0.2.0\n", "legal/EULA.txt": b"license",
         "dist/THIRD-PARTY-NOTICES.txt": b"notices",
         "share/applications/workit-auto-apply.desktop": b"[Desktop Entry]\n",
         "share/icons/hicolor/512x512/apps/workit-auto-apply.png": b"png"}


def stand_in(folder: Path, version: str = "0.2.0", held: str | None = None) -> Path:
    """A tarball as KAN-1097 makes it, its files writable by the builder's group."""
    path = folder / f"workit-auto-apply-{version}-linux-x86_64.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        for name, data in (FILES | {"VERSION": f"{held or version}\n".encode()}).items():
            info = tarfile.TarInfo(f"workit-auto-apply/{name}")
            info.size, info.mode = len(data), 0o775 if name == "workit-auto-apply" else 0o664
            tar.addfile(info, io.BytesIO(data))
    return path


@pytest.fixture
def aur(tmp_path) -> Path:
    return Path(shutil.copytree(PACKAGING / "aur", tmp_path / "aur"))


def bash(folder: Path, script: str) -> str:
    return subprocess.run(["bash", "-euc", f"source ./PKGBUILD\n{script}"], cwd=folder, check=True, text=True,
                          capture_output=True, encoding="utf-8").stdout


def srcinfo(folder: Path) -> list[str]:
    lines = (folder / ".SRCINFO").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip()]


def pkgbuild(folder: Path) -> list[str]:
    """What `makepkg --printsrcinfo` prints for these fields."""
    return bash(folder, '''
        echo "pkgbase = $pkgname"
        for field in pkgdesc pkgver pkgrel url arch license depends optdepends provides conflicts options source sha256sums; do
          declare -n values=$field
          for value in "${values[@]}"; do echo "$field = $value"; done
        done
        echo "pkgname = $pkgname"''').splitlines()


def test_a_release_is_pinned_in_both_files_and_they_agree(tmp_path, aur):
    # Fault: the AUR shows .SRCINFO's version and dependencies, and builds the PKGBUILD's.
    assert srcinfo(PACKAGING / "aur") == pkgbuild(PACKAGING / "aur")
    tarball = stand_in(tmp_path)
    pin_release.pin_aur(aur, *pin_release.read(tarball))
    assert srcinfo(aur) == pkgbuild(aur)
    assert f"source = https://downloads.workitjobs.ai/linux/{tarball.name}" in srcinfo(aur)
    assert f"sha256sums = {hashlib.sha256(tarball.read_bytes()).hexdigest()}" in srcinfo(aur)


def test_a_release_that_would_not_update_is_refused(tmp_path, aur):
    # Faults: a second build of one version, which no pacman offers; a VERSION the app would compare itself with.
    pin_release.pin_aur(aur, "0.2.0", "a" * 64)
    pin_release.pin_aur(aur, "0.2.0", "a" * 64)
    with pytest.raises(SystemExit, match="another checksum"):
        pin_release.pin_aur(aur, "0.2.0", "b" * 64)
    with pytest.raises(SystemExit, match=r"holds version 0\.1\.0"):
        pin_release.read(stand_in(tmp_path, held="0.1.0"))


def test_the_flake_gets_the_same_release(tmp_path):
    # Fault: a key package.nix doesn't read (nix isn't in CI), or a pin left on another release than the AUR's.
    pinned = json.loads((PACKAGING / "nix" / "release.json").read_text(encoding="utf-8"))
    recipe = (PACKAGING / "nix" / "package.nix").read_text(encoding="utf-8")
    assert "release.version" in recipe
    assert "inherit (release) sha256;" in recipe
    lines = srcinfo(PACKAGING / "aur")
    assert f"pkgver = {pinned['version']}" in lines
    assert f"sha256sums = {pinned['sha256']}" in lines
    pin_release.pin_nix(tmp_path, "0.2.0", "a" * 64)
    assert json.loads((tmp_path / "release.json").read_text(encoding="utf-8")) == {"version": "0.2.0", "sha256": "a" * 64}


def test_the_package_puts_each_file_where_the_desktop_looks(tmp_path, aur):
    # Faults: a missing link, desktop file or icon; a program that a student's own account can change.
    with tarfile.open(stand_in(tmp_path)) as tar:
        tar.extractall(tmp_path / "src", filter="fully_trusted")
    bash(aur, f"srcdir='{tmp_path / 'src'}' pkgdir='{tmp_path / 'pkg'}'\npackage")
    root = tmp_path / "pkg"
    assert (root / "usr/bin/workit-auto-apply").readlink() == Path("/opt/workit-auto-apply/workit-auto-apply")
    program = root / "opt/workit-auto-apply/workit-auto-apply"
    assert program.stat().st_mode & stat.S_IXOTH
    assert (root / "usr/share/applications/workit-auto-apply.desktop").is_file()
    assert (root / "usr/share/icons/hicolor/512x512/apps/workit-auto-apply.png").is_file()
    assert {p.name for p in (root / "usr/share/licenses/workit-auto-apply-bin").iterdir()} == {
        "EULA.txt", "THIRD-PARTY-NOTICES.txt"}
    assert not [p for p in (root / "opt").rglob("*") if p.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH)]
