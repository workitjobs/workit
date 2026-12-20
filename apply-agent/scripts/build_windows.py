"""Build WorkIt Auto Apply for Windows, and its installer (P10 of ../docs/windows_desktop.md, KAN-929).

    uv run --no-project --python 3.12 python scripts\\build_windows.py   (from apply-agent\\, on 64-bit Windows)
    ... scripts\\build_windows.py --release   (a build for students: what publish-app-windows.yml runs)

It needs uv, Inno Setup 6 (winget install JRSoftware.InnoSetup; GitHub's Windows runners have it), the network, and
a C compiler for Nuitka: Visual Studio's Build Tools, or none, and Nuitka downloads its own MinGW once. It runs on
uv's Python 3.12. It takes the Mac build's steps from scripts/build_app.py wherever they are the same, so both apps
hold the same code:

1. A venv of its own, build/venv, from uv.lock (build_app.make_venv).
2. STUDENT = True in that copy, and no JavaScript comments in its page code (build_app.set_student, strip_js_comments).
3. The third-party notices and the inputs the app reads beside its program (build_app.stage_inputs).
4. Nuitka compiles scripts/app_entry.py as a standalone Windows program with no console window, no module of
   build.DEVELOPER and no docstrings, into build/out/WorkIt Auto Apply/.
5. The Mac build's checks (no developer module, no source, no docstring, no page code comment), and one of its own:
   the program, started for WorkIt's sign-in link as Windows starts it, hands the link on and exits.
6. Inno Setup makes build/out/WorkIt-Auto-Apply-Setup.exe from scripts/windows/installer.iss: a per-user install, with
   no administrator prompt, that claims the workit-auto-apply:// link and adds a Start menu entry.

`--release` builds from the current commit's own files (`git archive`), never the working tree, with complete notices
and no ccache, as on the Mac (build_app.py's docstring says why).

Not yet (docs/windows_desktop.md, P10): a code signature, so SmartScreen warns on the download until there is one, and
updates: a student installs a newer build over the old one, with the same installer.
"""

import argparse
import importlib.util
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_app", HERE / "build_app.py")
build_app = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_app)

ROOT, BUILD, OUT, DATA, SOURCE = build_app.ROOT, build_app.BUILD, build_app.OUT, build_app.DATA, build_app.SOURCE
VENV = build_app.VENV
PYTHON = VENV / "Scripts" / "python.exe"
build_app.PYTHON = PYTHON  # build_app's helpers run the build's Python by this name; a Windows venv keeps it here
# uv's Python for the build, inside build/: Windows has no shared folder every user can write, as the Mac's
# /Users/Shared. A release builds on a GitHub runner, whose path names no person.
build_app.PYTHON_HOME = BUILD / "python"
REPORT = OUT / "report.xml"
ENTRY = build_app.ENTRY
NAME = build_app.NAME
PROGRAM = f"{NAME}.exe"
APP = OUT / NAME  # the standalone folder the installer copies
INSTALLER_SCRIPT = Path("scripts", "windows", "installer.iss")
SETUP = f"{NAME.replace(' ', '-')}-Setup"  # WorkIt-Auto-Apply-Setup.exe, the website's link
ICON = Path("assets", "app-icon.ico")  # app-icon.png's shape without the Mac grid's margin, at Windows' sizes
# The Mac's own files the Windows app has no use for, beside build_app.LEAVE_OUT: its developer Dock icon is there.
LEAVE_OUT = build_app.LEAVE_OUT
INNO = (Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe")
SIGN_IN_LINK = "workit-auto-apply://signed-in?code=build-check"


def run(command: list, **kwargs) -> None:
    build_app.run([str(part) for part in command], **kwargs)


def preflight() -> Path:
    """ISCC.exe, once the computer can build: 64-bit Windows, uv and Inno Setup."""
    if sys.platform != "win32" or platform.machine().upper() not in ("AMD64", "X86_64"):
        sys.exit("Build WorkIt Auto Apply for Windows on 64-bit Windows (x64). On a Mac: scripts/build_app.py.")
    if not shutil.which("uv"):
        sys.exit("Install uv first: https://docs.astral.sh/uv/")
    if found := shutil.which("ISCC") or next((str(p) for p in INNO if p.is_file()), None):
        return Path(found)
    sys.exit("Install Inno Setup 6 first: winget install JRSoftware.InnoSetup")


def committed(commit: str) -> Path:
    """The commit's own files of this folder, in SOURCE (build_app.committed's job, with Python's tarfile: Windows'
    tar is not at /usr/bin/tar)."""
    shutil.rmtree(SOURCE, ignore_errors=True)
    SOURCE.mkdir(parents=True)
    prefix = build_app.git("rev-parse", "--show-prefix")
    top = build_app.git("rev-parse", "--show-toplevel")
    archive = subprocess.run(["git", "-C", top, "archive", "--format=tar", f"{commit}:{prefix}"], check=True,
                             capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(SOURCE, filter="data")
    return SOURCE


def strip_comments(package: Path, source: Path) -> None:
    """build_app.strip_comments, with Windows' node.exe: no JavaScript comments in the copy's page code, and the
    Worker extension's store copy unchanged."""
    before = build_app.store_files(package, source)
    node = package.parent / "playwright" / "driver" / "node.exe"
    run([PYTHON, "-I", source / "scripts" / "strip_js_comments.py", package, node])
    if build_app.store_files(package, source) != before:
        sys.exit("Stripping comments changed the Worker extension's store files: see build_app.strip_comments.")


def compile_app(source: Path, developer: list[str], version: str, release: bool) -> None:
    # No PYTHON* variable: PYTHONPATH would come before the venv (build_app.compile_app).
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
    shutil.rmtree(APP, ignore_errors=True)
    shutil.rmtree(OUT / f"{ENTRY.stem}.dist", ignore_errors=True)
    data = [f"--include-data-dir={DATA / name}={name}" if (DATA / name).is_dir()
            else f"--include-data-files={DATA / name}={name}" for name in (*build_app.INPUTS, build_app.NOTICES)]
    run([PYTHON, "-m", "nuitka", "--mode=standalone", f"--output-dir={OUT}", f"--output-filename={PROGRAM}",
         # A window app: no console opens beside it, nor beside the relay Chrome starts for each Worker.
         "--windows-console-mode=disable", f"--windows-icon-from-ico={source / ICON}",
         "--company-name=WorkIt", f"--product-name={NAME}", f"--file-description={NAME}",
         f"--file-version={version}", f"--product-version={version}",
         "--include-distribution-metadata=apply", "--include-package-data=apply",
         *(f"--noinclude-data-files={path}" for path in LEAVE_OUT),
         "--playwright-include-browser=none",  # Workers run the student's Chrome
         "--python-flag=no_docstrings", "--python-flag=isolated", "--python-flag=safe_path",
         "--assume-yes-for-downloads", *(["--disable-cache=ccache"] if release else []), f"--report={REPORT}",
         *(f"--nofollow-import-to={module}" for module in developer), *data, source / ENTRY], cwd=source, env=env)
    (OUT / f"{ENTRY.stem}.dist").rename(APP)


def check(developer: list[str], probes: dict[str, str]) -> None:
    """The Mac build's checks on the Windows program, then the sign-in link's hand-off."""
    compiled = {module.get("name") for module in ET.parse(REPORT).getroot().iter("module")}
    if found := sorted(compiled & set(developer)):
        sys.exit(f"The app compiled in developer modules: {', '.join(found)}. Import them only where "
                 "build.STUDENT never runs (apply-agent/CLAUDE.md).")
    if found := sorted(str(p.relative_to(APP)) for p in APP.rglob("*") if p.suffix in (".py", ".pyc")):
        sys.exit(f"The app holds Python source or bytecode, which reads back as code: {', '.join(found[:10])}")
    if found := [path for path in LEAVE_OUT if (APP / path).exists()]:
        sys.exit(f"The app holds files it must leave out: {', '.join(found)}")
    program = (APP / PROGRAM).read_bytes()
    if probes["constant"].encode() not in program:
        sys.exit("The docstring check can't read the program's constants: it found no known string in it.")
    if probes["docstring"].encode() in program:
        sys.exit("The app still holds docstrings: Nuitka's no_docstrings flag didn't take.")
    if probes["comment"].encode() in program:
        sys.exit("The app still holds its page code's comments: scripts/strip_js_comments.py didn't take.")
    # Windows starts the program with the link when the student's browser opens it (the installer's registry key):
    # the program must start, hand the link to the data folder's inbox and exit, with no window.
    with tempfile.TemporaryDirectory() as home:
        done = subprocess.run([APP / PROGRAM, SIGN_IN_LINK], env={**os.environ, "APPLY_HOME": home},
                              capture_output=True, timeout=120, check=False)
        inbox = Path(home) / "sign-in-link"
        if done.returncode != 0 or not inbox.is_file() or inbox.read_text(encoding="utf-8") != SIGN_IN_LINK:
            sys.exit(f"The program didn't take WorkIt's sign-in link (exit {done.returncode}): "
                     f"{(done.stderr or done.stdout).decode(errors='replace').strip()[-2000:]}")
    print("Checked: no developer module, no Python source or bytecode, no docstrings, no page code comments, and "
          "the program takes the sign-in link.", flush=True)


def make_installer(iscc: Path, source: Path, version: str, build: str, commit: str) -> Path:
    """build/out/WorkIt-Auto-Apply-Setup.exe from the app's folder."""
    setup = OUT / f"{SETUP}.exe"
    setup.unlink(missing_ok=True)
    run([iscc, "/Q", f"/DAppVersion={version}", f"/DBuildNumber={build}", f"/DCommit={commit}",
         f"/DAppFolder={APP}", f"/DOutputFolder={OUT}", f"/DOutputName={SETUP}",
         f"/DIconFile={source / ICON}", f"/DLicenseFile={DATA / 'legal' / 'EULA.txt'}",
         source / INSTALLER_SCRIPT])
    if not setup.is_file():
        sys.exit(f"Inno Setup made no {setup.name}.")
    return setup


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--release", action="store_true",
                        help="a build for students: the commit's files, complete notices, no ccache")
    args = parser.parse_args()
    iscc = preflight()
    commit = build_app.git("rev-parse", "HEAD")
    changed = bool(build_app.git("status", "--porcelain", "--untracked-files=all", "--", "."))
    if args.release:
        if build_app.git("status", "--porcelain", "--", "scripts"):
            sys.exit("Commit scripts/ first: a release runs the committed build, and its commit is written into it.")
        source = committed(commit)
    else:
        source, commit = ROOT, commit + ("+changes" if changed else "")
    package = build_app.make_venv(source)
    build_app.set_student(package)
    probes = json.loads(build_app.venv_python(build_app.PROBES, package))
    strip_comments(package, source)
    developer = sorted(build_app.venv_python("import apply.build as b; print(*b.DEVELOPER)").split())
    version = build_app.venv_python("import importlib.metadata as m; print(m.version('apply'))")
    build_app.stage_inputs(source, strict=args.release)
    compile_app(source, developer, version, release=args.release)
    check(developer, probes)
    # Only grows, as the Mac's CFBundleVersion: the build time, so builds of one version are told apart.
    build = datetime.now(UTC).strftime("%Y%m%d%H%M")
    setup = make_installer(iscc, source, version, build, commit)
    (OUT / "build.json").write_text(json.dumps({"version": version, "build": build, "commit": commit,
                                                "release": args.release}), encoding="utf-8")
    size = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file()) / 1e6
    print(f"Built {APP} ({size:.0f} MB) and {setup.name} ({setup.stat().st_size / 1e6:.0f} MB), unsigned. "
          f"Install it with: {setup}")


if __name__ == "__main__":
    main()
