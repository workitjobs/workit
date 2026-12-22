"""Wrap a Linux tarball of WorkIt Auto Apply (KAN-1097) in a package (KAN-1098, KAN-1099). CI only: it downloads nfpm.

    python3 packaging/build_packages.py <tarball> --format deb --channel staging --out <folder>

1. Check the tarball's shape, and that its VERSION is the one its name says.
2. Fill a staging folder: the app, the package's own files, and the public key and repository of the channel.
3. Run nfpm, pinned by its sha256, on nfpm.yaml there.

The package is unsigned: make_repository.sh signs. Standard library only, Python 3.10 or later (Ubuntu 22.04's)."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
NAME = "workit-auto-apply"
FORMATS = ("deb", "rpm")
# Where each channel's installed apps look for updates. Never change production's: every installed package keeps it.
# Staging has its own site and its own key, so a staging package can't reach a student and a student's can't read it.
REPOSITORIES = {
    "production": "https://downloads.workitjobs.ai/linux",
    "staging": "https://downloads-staging.workitjobs.ai/linux",
}
NFPM = "2.49.2"
NFPM_SHA256 = "494554fc9105c0bcea5c5e8e6cb9b4ac155ff5b22f27501c9e9e8d8803ca1c15"
NEEDED = (NAME, "VERSION", f"share/applications/{NAME}.desktop", f"share/icons/hicolor/512x512/apps/{NAME}.png")


def unpack(tarball: Path, into: Path) -> str:
    """Unpack the app to `into`/app, checked, and return its version."""
    named = re.fullmatch(rf"{NAME}-(\d+(?:\.\d+)*)-linux-x86_64\.tar\.gz", tarball.name)
    if not named:
        sys.exit(f"{tarball.name} isn't named {NAME}-<version>-linux-x86_64.tar.gz.")
    with tarfile.open(tarball) as tar:
        outside = [name for name in tar.getnames() if name.split("/")[0] != NAME]
        if outside:
            sys.exit(f"The tarball holds more than the {NAME} folder: {outside[0]}")
        tar.extractall(into, filter="data")
    app = (into / NAME).rename(into / "app")
    if missing := [name for name in NEEDED if not (app / name).is_file()]:
        sys.exit(f"The tarball has no {', '.join(missing)}.")
    if not os.access(app / NAME, os.X_OK):
        sys.exit(f"The tarball's {NAME} isn't executable.")
    version = (app / "VERSION").read_text(encoding="utf-8").strip()
    if version != named[1]:
        sys.exit(f"The tarball is named {named[1]}, but its VERSION says {version}.")
    return version


def stage(tarball: Path, key: Path, repository: str, into: Path) -> str:
    """Fill `into` with everything nfpm.yaml names, and return the app's version."""
    if not key.is_file():
        sys.exit(f"{key} isn't there: WorkIt's package key isn't made yet (docs/secrets.md, Load the Linux package key).")
    text = key.read_text(encoding="utf-8")
    if "BEGIN PGP PUBLIC KEY BLOCK" not in text or "PRIVATE KEY" in text:
        sys.exit(f"{key} isn't an armored public key.")
    version = unpack(tarball, into)
    (into / "workit-archive-key.asc").write_text(text, encoding="utf-8")
    for source in (*(HERE / "deb").iterdir(), *(HERE / "rpm").iterdir()):
        text = source.read_text(encoding="utf-8")
        if source.suffix:  # the repository's file; the scripts hold shell variables of their own
            text = Template(text).substitute(REPOSITORY=repository)
        (into / source.name).write_text(text, encoding="utf-8")
    return version


def nfpm(into: Path) -> Path:
    archive = into / "nfpm.tar.gz"
    url = f"https://github.com/goreleaser/nfpm/releases/download/v{NFPM}/nfpm_{NFPM}_Linux_x86_64.tar.gz"
    with urllib.request.urlopen(url, timeout=120) as answer, archive.open("wb") as file:
        shutil.copyfileobj(answer, file)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != NFPM_SHA256:
        sys.exit(f"nfpm {NFPM}'s download doesn't match its sha256, so it isn't used.")
    with tarfile.open(archive) as tar:
        tar.extract("nfpm", into, filter="data")
    return into / "nfpm"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tarball", type=Path)
    parser.add_argument("--format", choices=FORMATS, required=True)
    parser.add_argument("--channel", choices=REPOSITORIES, required=True)
    parser.add_argument("--out", type=Path, required=True)
    # The version stays the same over many builds, and a package manager installs only a higher number: the build's UTC
    # time follows it, as the Mac's CFBundleVersion (docs/app-build.md).
    now = datetime.now(timezone.utc)  # noqa: UP017 - Ubuntu 22.04's Python 3.10 has no datetime.UTC
    parser.add_argument("--release", default=now.strftime("%Y%m%d%H%M"),
                        help="the package's release number (default: the time now, UTC)")
    parser.add_argument("--key", type=Path, help="another public key than the channel's, for a test")
    parser.add_argument("--repository", help="another repository than the channel's, for a test")
    args = parser.parse_args()
    if args.channel == "production" and (args.key or args.repository):
        parser.error("a production package takes only production's key and repository")
    if not re.fullmatch(r"\d+", args.release):
        parser.error("--release is a whole number")
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as tools:
        staged = Path(folder)
        version = stage(args.tarball, args.key or HERE / "keys" / f"{args.channel}.asc",
                        args.repository or REPOSITORIES[args.channel], staged)
        dated = str(int((staged / "app" / "VERSION").stat().st_mtime))  # one tarball and release, one package
        subprocess.run([nfpm(Path(tools)), "package", "--config", HERE / "nfpm.yaml", "--packager", args.format,
                        "--target", f"{args.out.resolve()}/"], cwd=staged, check=True,
                       env={**os.environ, "VERSION": version, "RELEASE": args.release, "SOURCE_DATE_EPOCH": dated})


if __name__ == "__main__":
    main()
