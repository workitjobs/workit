"""Pin a published Linux release in the packages that download it (KAN-1100, KAN-1101, docs/linux_desktop.md):

    python3 packaging/pin_release.py workit-auto-apply-<version>-linux-x86_64.tar.gz

It writes the version and the tarball's SHA-256 into aur/PKGBUILD, aur/.SRCINFO and nix/release.json. It uploads nothing.
Run it on the very file that was published: the checksum is what every student's computer checks the download against.
"""

import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = re.compile(r"workit-auto-apply-([0-9][0-9A-Za-z.+_]*)-linux-x86_64\.tar\.gz")  # pacman allows no "-" in a version
VERSION, SHA256 = r"[0-9][0-9A-Za-z.+_]*", r"[0-9a-f]{64}"


def read(tarball: Path) -> tuple[str, str]:
    """The release's version and SHA-256. Its name and the VERSION file in it must agree: the app compares itself
    with that file to know it was updated (KAN-1102)."""
    named = NAME.fullmatch(tarball.name)
    if not named:
        raise SystemExit(f"{tarball.name} is not named workit-auto-apply-<version>-linux-x86_64.tar.gz")
    with tarfile.open(tarball) as tar:
        try:
            held = tar.extractfile("workit-auto-apply/VERSION").read().decode().strip()
        except (KeyError, AttributeError):
            raise SystemExit(f"{tarball.name} holds no workit-auto-apply/VERSION") from None
    if held != named[1]:
        raise SystemExit(f"{tarball.name} holds version {held}")
    return held, hashlib.sha256(tarball.read_bytes()).hexdigest()


def put(text: str, pattern: str, value: str) -> str:
    """`text` with the one place `pattern` finds between its two groups set to `value`."""
    text, found = re.subn(pattern, lambda m: m[1] + value + m[2], text, flags=re.MULTILINE)
    if found != 1:
        raise SystemExit(f"expected one {pattern}, found {found}")
    return text


def pin_aur(folder: Path, version: str, sha256: str) -> None:
    pkgbuild, srcinfo = folder / "PKGBUILD", folder / ".SRCINFO"
    build, info = pkgbuild.read_text(encoding="utf-8"), srcinfo.read_text(encoding="utf-8")
    # A published file never changes: pacman offers no update for the same version, so its students keep the old one.
    if f"\npkgver={version}\n" in build and sha256 not in build:
        raise SystemExit(f"{version} is already pinned with another checksum: give the new build a new version")
    build = put(build, rf"^(pkgver=){VERSION}()$", version)
    build = put(build, rf"^(sha256sums=\('){SHA256}('\))$", sha256)
    info = put(info, rf"^(\tpkgver = ){VERSION}()$", version)
    info = put(info, rf"^(\tsource = .*/workit-auto-apply-){VERSION}(-linux-x86_64\.tar\.gz)$", version)
    info = put(info, rf"^(\tsha256sums = ){SHA256}()$", sha256)
    pkgbuild.write_text(build, encoding="utf-8", newline="\n")
    srcinfo.write_text(info, encoding="utf-8", newline="\n")


def pin_nix(folder: Path, version: str, sha256: str) -> None:
    text = json.dumps({"version": version, "sha256": sha256}, indent=2) + "\n"
    (folder / "release.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    release = read(Path(sys.argv[1]))
    pin_aur(HERE / "aur", *release)
    pin_nix(HERE / "nix", *release)
    print(f"Pinned {release[0]} ({release[1]})")
