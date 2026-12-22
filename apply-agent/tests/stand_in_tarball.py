"""A stand-in for KAN-1097's Linux tarball, with its shape and none of its weight, for the package tests.

    python3 tests/stand_in_tarball.py <version> <folder>"""

import io
import sys
import tarfile
from pathlib import Path

NAME = "workit-auto-apply"
DESKTOP = f"""[Desktop Entry]
Type=Application
Name=WorkIt Auto Apply
Exec={NAME} %u
Icon={NAME}
Terminal=false
Categories=Office;
MimeType=x-scheme-handler/{NAME};
StartupWMClass={NAME}
"""


def make(version: str, folder: Path, leave_out: str = "", says: str = "") -> Path:
    """The tarball of `version` in `folder`; `leave_out` a file, or have VERSION say another version."""
    files = {
        NAME: (0o755, f"#!/bin/sh\necho {version}\n"),
        "VERSION": (0o644, (says or version) + "\n"),
        f"share/applications/{NAME}.desktop": (0o644, DESKTOP),
        f"share/icons/hicolor/512x512/apps/{NAME}.png": (0o644, "a picture"),
        f"lib/only-in-{version}.so": (0o644, "a file the next release doesn't have"),
        "a folder/[odd] name": (0o644, "a name a glob would read as a pattern"),
    }
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{NAME}-{version}-linux-x86_64.tar.gz"
    with tarfile.open(path, "w:gz") as tar:
        for name, (mode, text) in files.items():
            if name == leave_out:
                continue
            info = tarfile.TarInfo(f"{NAME}/{name}")
            info.size, info.mode, info.mtime = len(text.encode()), mode, 1_790_000_000
            tar.addfile(info, io.BytesIO(text.encode()))
    return path


if __name__ == "__main__":
    print(make(sys.argv[1], Path(sys.argv[2])))
