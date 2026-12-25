"""The stages of WorkIt Auto Apply's build that are the same on every OS:
the build's own venv from uv.lock, STUDENT = True in its copy of Apply,
no JavaScript comments in its page code, the inputs the app reads beside its program, and the release's copy of the
commit's own files (`prepare` runs them in order), and the checks that refuse an app. Each OS's build script imports
them and keeps its own compile, signing and package: scripts/build_mac.py for the Mac, scripts/build_windows.py for
Windows. Standard library only, as each build script, and Python 3.9 too: macOS's own python3 runs build_mac.py.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

WINDOWS = sys.platform == "win32"
ROOT = Path(__file__).resolve().parents[1]  # apply-agent/
BUILD = ROOT / "build"
VENV = BUILD / "venv"
PYTHON = VENV / "Scripts" / "python.exe" if WINDOWS else VENV / "bin" / "python"
DATA = BUILD / "data"  # the inputs the app reads beside its program, staged for Nuitka
OUT = BUILD / "out"
REPORT = OUT / "report.xml"
SOURCE = BUILD / "source"  # a release's own copy of the commit's files
# Each build step reads these from its source folder: the checkout for a test build, SOURCE for a release.
ENTRY = Path("scripts", "app_entry.py")
# The app's icon: WorkIt's logo at 1024 px, laid out on Apple's macOS icon grid (an 824 px shape, a transparent margin),
# so it shows the size of other apps' icons. The build makes the .icns from it (`make_icon`).
ICON = Path("assets", "app-icon.png")
# Where uv puts the build's Python. The app carries this path (Python's build settings, sysconfig, and libpython's
# own name), so it names no one: in uv's default place, ~/.local/share/uv, every copy of the app held the user
# name of whoever built it. It is also the same path on every computer of one OS that builds. On Windows,
# %ProgramData% is the shared folder, as /Users/Shared is on the Mac: uv's default there is under C:\Users\<name>.
PYTHON_HOME = (Path(os.environ.get("ProgramData", r"C:\ProgramData")) if WINDOWS else Path("/Users/Shared")) / \
    "workit-auto-apply-build" / "python"
NAME = "WorkIt"  # D19, revised 2026-12-21 (KAN-1126): it was "WorkIt Auto Apply"; the identifiers stay
STUDENT_LINE = ("STUDENT = False\n", "STUDENT = True\n")
# The checkout's inputs home.CODE names, staged as the app reads them. The Worker extension's vendor/ is what
# `prepare` writes on one Mac (its .gitignore), never part of the app. The Test Person sample (sample/) is not one:
# a student's app has no Test Person (2026-11-24); its data comes from WorkIt (W11).
INPUTS = ("legal/EULA.txt", "policies.default.yaml", "worker-extension")
SKIP = shutil.ignore_patterns("vendor", ".gitignore", ".DS_Store")
NOTICES = "dist/THIRD-PARTY-NOTICES.txt"  # first_run.NOTICES
# Package files the app doesn't ship: the Swift source (the app ships the program built from it), the tools Claude
# drives a page with (apply.plain.mcp, which only `claude -p` starts: a developer part, W3), and Playwright's web UIs
# (its trace viewer, HTML report, recorder and dashboard, 3.6 MB), which Apply never opens: its driver starts Chrome
# and drives pages without them (checked 2026-11-21).
LEAVE_OUT = ("apply/plain/window_capture.swift", "apply/plain/mcp_tools.json", "playwright/driver/package/lib/vite",
             "apply/Apply.icns")  # the developer's Dock icon (dock_app): the app's own is ICON
# Text the checks look for in the program, read from the build's copy before the compile (`probes`), so a reworded
# docstring or comment can't make a check pass by finding nothing: a string constant that must be there
# (student.NO_MODEL), a docstring's first line that must be gone (student.NoClaude's) and a page code comment that must
# be gone (the first in dashboard_page.PAGE). Run on the build's Python: Apply's source is Python 3.12's.
PROBES = r"""
import ast, json, re, sys
package = sys.argv[1]
def body(module):
    return ast.parse(open(f"{package}/{module}.py", encoding="utf-8").read()).body
def value(module, name):
    return next(ast.literal_eval(n.value) for n in body(module) if isinstance(n, ast.Assign)
                and getattr(n.targets[0], "id", None) == name)
doc = next(ast.get_docstring(n) for n in body("student") if isinstance(n, ast.ClassDef) and n.name == "NoClaude")
comment = re.search(r"^[ \t]*//[ \t]*(\S[^\n]{19,})$", value("dashboard_page", "PAGE"), re.MULTILINE).group(1)
print(json.dumps({"constant": value("student", "NO_MODEL"), "docstring": doc.splitlines()[0], "comment": comment}))
"""


def run(command: list[str], **kwargs) -> None:
    print("+", " ".join(str(part) for part in command), flush=True)
    subprocess.run(command, check=True, **kwargs)


def venv_python(code: str, *args: object) -> str:
    """What `code` prints, run on the build's own Python with `args`."""
    return subprocess.run([PYTHON, "-I", "-c", code, *map(str, args)], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


def build_number(given):
    """The build number: --build (YYYYMMDDHHMM, UTC), or the UTC time now. It only grows, so an update is offered
    only for a newer build (Sparkle's CFBundleVersion, Velopack's version). ../.github/workflows/publish-app.yml gives
    the Mac's build and the Windows one the same, so one release has one number on both."""
    number = given or datetime.now(timezone.utc).strftime("%Y%m%d%H%M")  # noqa: UP017 (UTC is 3.11's: macOS has 3.9)
    if not re.fullmatch(r"\d{12}", number):
        sys.exit(f"--build is the UTC time as YYYYMMDDHHMM, 12 digits: {number!r} isn't.")
    return number


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def prepare(release: bool, script: str):
    """The stages before each OS's compile, in order: the source (the checkout; for a release, the commit's own files,
    refused while `script` or this file has uncommitted changes), the venv with STUDENT = True and its copy of Apply
    stripped of page code comments, and what the build reads from it. Returns (source, commit, probes, developer,
    version): the commit gets "+changes" on a test build of a changed working tree."""
    commit = git("rev-parse", "HEAD")
    changed = bool(git("status", "--porcelain", "--untracked-files=all", "--", "."))
    if release:
        # Only the inputs come from the commit: the build script runs from the working tree. An uncommitted change to
        # it would decide what the release holds while the app names a commit that can't build that app again.
        if git("status", "--porcelain", "--", f"scripts/{script}", "scripts/build_common.py"):
            sys.exit(f"Commit scripts/{script} and scripts/build_common.py first: a release runs the committed build, "
                     "and its commit is written into the app.")
        source = committed(commit)
        if changed:
            print(f"Building the release from commit {commit[:12]}: this folder's uncommitted changes are not in it.")
    else:
        source, commit = ROOT, commit + ("+changes" if changed else "")
    package = make_venv(source)
    set_student(package)
    probes = json.loads(venv_python(PROBES, package))
    strip_comments(package, source)
    developer = sorted(venv_python("import apply.build as b; print(*b.DEVELOPER)").split())
    version = venv_python("import importlib.metadata as m; print(m.version('apply'))")
    return source, commit, probes, developer, version


def committed(commit: str) -> Path:
    """The commit's own files of this folder, in SOURCE: nothing from the working tree, tracked or not, gets in."""
    shutil.rmtree(SOURCE, ignore_errors=True)
    SOURCE.mkdir(parents=True)
    prefix = git("rev-parse", "--show-prefix")  # "apply-agent/" in the WorkIt repo; "" once Apply has its own (W0)
    # From the repo's top folder: run in a subfolder, git archive keeps only paths under it, inside the subtree too,
    # which left nothing.
    top = git("rev-parse", "--show-toplevel")
    archive = subprocess.run(["git", "-C", top, "archive", "--format=tar", f"{commit}:{prefix}"], check=True,
                             capture_output=True).stdout
    # Python's own tar, the same on every OS. "data" refuses a path outside SOURCE; no symlink is tracked here. Only
    # where Python has it (3.9.17, 3.12): macOS's own python3 is 3.9.6, and the argument stopped its release builds.
    with tarfile.open(fileobj=BytesIO(archive)) as tar:
        tar.extractall(SOURCE, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    return SOURCE


def make_venv(source: Path) -> Path:
    """build/venv from `source`'s uv.lock, with Apply installed from `source`; returns the copy's apply/ folder."""
    run(["uv", "sync", "--frozen", "--no-dev", "--group", "build", "--no-editable", "--reinstall-package", "apply",
         "--managed-python", "--python", "3.12"], cwd=source,
        env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(VENV), "UV_PYTHON_INSTALL_DIR": str(PYTHON_HOME)})
    return Path(venv_python("import apply, pathlib; print(pathlib.Path(apply.__file__).parent)"))


def set_student(package: Path) -> None:
    flag = package / "build.py"
    text = flag.read_text(encoding="utf-8")
    if text.count(STUDENT_LINE[0]) != 1:
        sys.exit(f"{flag} has no single line {STUDENT_LINE[0].strip()!r}: apply.build changed, so fix this script.")
    flag.write_text(text.replace(*STUDENT_LINE), encoding="utf-8")


def store_files(package: Path, source: Path) -> str:
    """The set id of the Worker extension's built-in files (the guards, fixed.js, injected.js) as `package` makes
    them. Apply finds the extension beside its checkout (home.CODE), so it runs here from a tree shaped like one."""
    tree = BUILD / "store-check"
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(package, tree / "src" / "apply")
    # A copy, not a symlink: Windows makes a symlink only with admin rights or Developer Mode.
    shutil.copytree(source / "worker-extension", tree / "worker-extension")
    stamp = subprocess.run([PYTHON, "-c", "from apply.plain import extension; print(extension.store_stamp()['files'])"],
                           cwd=tree, env={**os.environ, "PYTHONPATH": str(tree / "src")}, check=True,
                           capture_output=True, text=True, encoding="utf-8").stdout.strip()
    shutil.rmtree(tree)
    return stamp


def strip_comments(package: Path, source: Path) -> None:
    """No JavaScript comments in the copy's page code, with the Worker extension's store copy unchanged: a plain
    Worker refuses guards or fixed functions whose sha256 isn't the store copy's."""
    before = store_files(package, source)
    node = package.parent / "playwright" / "driver" / ("node.exe" if WINDOWS else "node")
    run([PYTHON, "-I", source / "scripts" / "strip_js_comments.py", package, node])
    if store_files(package, source) != before:
        sys.exit("Stripping comments changed the Worker extension's store files: a module that plain/fixed.py, "
                 "plain/guards.py or plain/extension.py takes page code from is missing from STORE_CODE in "
                 "scripts/strip_js_comments.py.")


def stage_inputs(source: Path, strict: bool) -> None:
    shutil.rmtree(DATA, ignore_errors=True)
    for name in INPUTS:
        dest = DATA / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if (source / name).is_dir():
            shutil.copytree(source / name, dest, ignore=SKIP)
        else:
            shutil.copy2(source / name, dest)
    # On the build's own Python, which the notices name: their venv took the first Python 3.12 uv found (Anaconda's
    # 3.12.2 on one Mac, while the app ships 3.12.14). UV_PYTHON reaches the script's own uv calls only: set on a
    # `uv run`, it would also change the Python of the checkout's .venv.
    run([PYTHON, "-I", source / "scripts" / "third_party_notices.py", "--out", DATA / NOTICES,
         *(["--strict"] if strict else [])], cwd=source, env={**os.environ, "UV_PYTHON": str(PYTHON)})


def check_app(bundle: Path, folder: Path, program: Path, ours: list[Path], developer: list[str],
              probes: dict[str, str]) -> int:
    """Refuse an app that carries a developer part, Python source or bytecode, a file of LEAVE_OUT, a docstring, a
    page code comment or the builder's home folder; returns the count of compiled modules. `bundle` is the whole app,
    `folder` the one that holds its program and Nuitka's files, and `ours` the files this build makes, the only ones
    checked for the home folder: third-party ones carry their own builders' paths (/Users/admin in Node, /Users/runner
    in cffi), which a teammate's home folder can match."""
    compiled = {module.get("name") for module in ET.parse(REPORT).getroot().iter("module")}
    if found := sorted(compiled & set(developer)):
        sys.exit(f"The app compiled in developer modules: {', '.join(found)}. Import them only where "
                 "build.STUDENT never runs (apply-agent/CLAUDE.md).")
    if found := sorted(str(p.relative_to(bundle)) for p in bundle.rglob("*") if p.suffix in (".py", ".pyc")):
        sys.exit(f"The app holds Python source or bytecode, which reads back as code: {', '.join(found[:10])}")
    if found := [path for path in LEAVE_OUT if (folder / path).exists()]:
        sys.exit(f"The app holds files it must leave out: {', '.join(found)}")
    text = program.read_bytes()
    if probes["constant"].encode() not in text:
        sys.exit("The docstring check can't read the program's constants: it found no known string in it.")
    if probes["docstring"].encode() in text:
        sys.exit("The app still holds docstrings: Nuitka's no_docstrings flag didn't take.")
    if probes["comment"].encode() in text:
        sys.exit("The app still holds its page code's comments: scripts/strip_js_comments.py didn't take.")
    home = (str(Path.home()) + os.sep).encode()
    if found := [p.name for p in ours if home in p.read_bytes()]:
        sys.exit(f"The app names this computer's home folder ({home.decode()}), and with it who built it: "
                 f"{', '.join(found)}")
    return len(compiled)
