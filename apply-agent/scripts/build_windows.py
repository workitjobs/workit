"""Build WorkIt Auto Apply, the Student build of Apply, as a Windows program (KAN-859, P10 of
../docs/windows_desktop.md).

    python scripts/build_windows.py [--jobs N]   (from apply-agent\\, on 64-bit Windows)

It needs Visual Studio's C++ build tools (MSVC: Nuitka finds them), uv, and the network. Any Python runs it: it uses
the standard library only, and builds with a Python of its own. It writes build\\out\\WorkIt Auto Apply\\, a folder that
holds WorkIt Auto Apply.exe and what it runs with. In order:

1. to 3. The stages every OS's build shares (scripts/build_common.py): a venv of its own from uv.lock, STUDENT = True
   and no JavaScript comments in its copy of Apply, the third-party notices and the other inputs.
4. Nuitka compiles scripts/app_entry.py into one program with no console window, with no module of build.DEVELOPER and
   no docstrings. The same program is the window and, started by Chrome, each plain Worker's host: a program with no
   console still reads and writes the pipes it was started with (measured 2026-12-16, windows_desktop.md P10).
5. The checks every OS's build makes (build_common.check_app).
6. Velopack's `vpk pack` (P10 step 3) makes build\\out\\releases\\: WorkItAutoApply-win-Setup.exe, the installer a
   student downloads, which installs with no question into %LocalAppData%\\WorkItAutoApply, adds the Start menu and
   Desktop shortcuts and opens the app; the app's .nupkg, which updates download; and releases.win.json, the feed
   (updates.WINDOWS_FEED). It needs the .NET SDK and vpk at the velopack library's version:
   `dotnet tool install -g vpk --version <that version>`. Each build's version is pyproject's with the build's UTC
   time (0.1.0-b202612211530), so it grows with every build, as the Mac's CFBundleVersion does.

It makes test builds only, from the working tree: a release and the publish are P10's later steps.
"""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from build_common import (
    DATA,
    ENTRY,
    INPUTS,
    LEAVE_OUT,
    NAME,
    NOTICES,
    OUT,
    PROBES,
    PYTHON,
    REPORT,
    ROOT,
    check_app,
    git,
    make_venv,
    run,
    set_student,
    stage_inputs,
    strip_comments,
    venv_python,
)

APP = OUT / NAME  # the app's folder, Nuitka's standalone folder renamed
PROGRAM = APP / f"{NAME}.exe"
# What the build was made from, beside the program: Windows has no Info.plist (build_mac.COMMIT_KEY), so a report
# names its code from here, and the publish refuses a test build by it.
BUILD_INFO = "build-info.json"
COMPANY = "WorkIt"
# ICON (build_common) as an .ico, at the 10 sizes Windows draws (16 to 256 px), made once and committed: made at each
# build, it needed Pillow in the build's venv, and pypdf imports Pillow when it is there, so Nuitka shipped it with no
# notice (2026-12-16). Make it again after a change to ICON: docs/app-build.md, "The Windows icon".
ICO = Path("assets", "app-icon.ico")
# Velopack's name for the app. Never "WorkIt Auto Apply": Velopack installs into %LocalAppData%\<PACK_ID> and its
# uninstall deletes that folder whole, and %LocalAppData%\WorkIt Auto Apply is the data folder (home.APP_FOLDER).
PACK_ID = "WorkItAutoApply"
RELEASES = OUT / "releases"  # vpk's output, kept between builds: vpk makes a delta package from the last one


def preflight() -> None:
    if sys.platform != "win32" or platform.machine() != "AMD64":
        sys.exit("Build WorkIt Auto Apply for Windows on 64-bit Windows (x64).")
    if not shutil.which("uv"):
        sys.exit("Install uv first: https://docs.astral.sh/uv/")
    if not vpk():
        sys.exit("Install the .NET SDK (winget install Microsoft.DotNet.SDK.8), then vpk: "
                 "dotnet tool install -g vpk --version <velopack's version in uv.lock>")


def vpk() -> str | None:
    """vpk's path: on the PATH, or where `dotnet tool install -g` puts it before a new shell adds that to the PATH."""
    tool = Path.home() / ".dotnet" / "tools" / "vpk.exe"
    return shutil.which("vpk") or (str(tool) if tool.is_file() else None)


def pack(version: str, velopack: str, built: datetime) -> str:
    """vpk pack the app into RELEASES; returns the release's version. vpk is refused unless it is the velopack
    library's own version: Velopack's docs ask for the two the same, since the app's library reads what vpk wrote."""
    help_text = subprocess.run([vpk(), "-h"], capture_output=True, check=False, text=True, encoding="utf-8").stdout
    tool = re.search(r"Velopack CLI (\S+?),", help_text)
    if not tool or tool[1] != velopack:
        sys.exit(f"vpk is {tool[1] if tool else 'of an unknown version'}, and the app's velopack is {velopack}: "
                 f"dotnet tool update -g vpk --version {velopack}")
    release = f"{version.split('+')[0]}-b{built:%Y%m%d%H%M}"
    run([vpk(), "pack", "--packId", PACK_ID, "--packVersion", release, "--packDir", APP, "--mainExe", PROGRAM.name,
         "--runtime", "win-x64", "--packTitle", NAME, "--packAuthors", COMPANY, "--icon", ROOT / ICO, "--outputDir", RELEASES,
         "--noPortable",  # Setup only: a portable copy has no hooks, so no sign-in link and no uninstall
         "--skip-updates"])  # no check for a newer vpk: the build runs the pinned one
    return release


def file_version(version: str) -> str:
    """pyproject's version as Windows writes a program's: four numbers ("0.1.0" is "0.1.0.0")."""
    numbers = version.split("+")[0].split(".")
    if not all(n.isdigit() for n in numbers) or len(numbers) > 4:
        sys.exit(f"Windows needs a version of numbers only, at most four: {version!r} isn't one (pyproject.toml).")
    return ".".join(numbers + ["0"] * (4 - len(numbers)))


def compile_app(source: Path, developer: list[str], version: str, commit: str, jobs: int | None) -> None:
    # No PYTHON* variable: PYTHONPATH comes before the venv, so a teammate's could make Nuitka compile the checkout's
    # Apply (STUDENT False, comments in) or another copy of a library.
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
    dist = OUT / f"{ENTRY.stem}.dist"
    shutil.rmtree(APP, ignore_errors=True)
    shutil.rmtree(dist, ignore_errors=True)
    data = [f"--include-data-dir={DATA / name}={name}" if (DATA / name).is_dir()
            else f"--include-data-files={DATA / name}={name}" for name in (*INPUTS, NOTICES)]
    numbers = file_version(version)
    run([PYTHON, "-m", "nuitka", "--mode=standalone", f"--output-dir={OUT}", f"--output-filename={PROGRAM.name}",
         # A window app: no console opens beside it, and Chrome's pipes still reach it as a Worker's host.
         "--windows-console-mode=disable", f"--windows-icon-from-ico={source / ICO}",
         # What Explorer shows in the program's Properties, Details.
         f"--company-name={COMPANY}", f"--product-name={NAME}", f"--file-description={NAME}",
         f"--file-version={numbers}", f"--product-version={numbers}",
         # The engine download names the app's version from Apply's metadata (W7): without it no build fits.
         "--include-distribution-metadata=apply", "--include-package-data=apply",
         *(f"--noinclude-data-files={path}" for path in LEAVE_OUT),
         "--playwright-include-browser=none",  # Workers run the student's Chrome
         # velopack.pyd imports logging from its Rust code, which Nuitka can't see: without it, every start of the
         # app stopped with "Failed to initialize python logging" (measured 2026-12-16).
         "--include-module=logging",
         # No docstrings: each one explains Apply in plain words. Isolated: no PYTHON* variable or user site folder
         # changes what the app runs.
         "--python-flag=no_docstrings", "--python-flag=isolated", "--python-flag=safe_path",
         # Dependency Walker, which Nuitka reads each DLL's imports with. ponytail: a test build lets Nuitka fetch it
         # with no check; a release (a later step) must bring it with a pinned hash, as the Mac's refuses ccache.
         "--assume-yes-for-downloads", f"--report={REPORT}", *([f"--jobs={jobs}"] if jobs else []),
         *(f"--nofollow-import-to={module}" for module in developer), *data, source / ENTRY],
        cwd=source, env=env)
    dist.rename(APP)
    (APP / BUILD_INFO).write_text(json.dumps({"commit": commit, "release": False}), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--jobs", type=int, help="parallel C compile jobs (default: one per CPU); 6 fits 16 GB")
    args = parser.parse_args()
    preflight()
    commit = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=all", "--", "."):
        commit += "+changes"
    source = ROOT
    package = make_venv(source)
    set_student(package)
    probes = json.loads(venv_python(PROBES, package))
    strip_comments(package, source)
    developer = sorted(venv_python("import apply.build as b; print(*b.DEVELOPER)").split())
    version = venv_python("import importlib.metadata as m; print(m.version('apply'))")
    velopack = venv_python("import importlib.metadata as m; print(m.version('velopack'))")
    built = datetime.now(timezone.utc)  # noqa: UP017 (as build_mac's)
    stage_inputs(source, strict=False)
    compile_app(source, developer, version, commit, args.jobs)
    count = check_app(APP, APP, PROGRAM, [PROGRAM], developer, probes)
    print(f"Checked: no developer module, no Python source or bytecode, no docstrings, no page code comments, "
          f"no home folder ({count} modules).")
    size = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file()) / 1e6
    print(f"Built {APP} ({size:.0f} MB), unsigned. Open it with: & '{PROGRAM}'")
    release = pack(version, velopack, built)
    setup = RELEASES / f"{PACK_ID}-win-Setup.exe"
    print(f"Packed {release}: {setup} ({setup.stat().st_size / 1e6:.0f} MB) installs it; {RELEASES} holds the feed.")


if __name__ == "__main__":
    main()
