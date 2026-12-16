"""The stages of WorkIt Auto Apply's build that are the same on every OS (W8 of
../docs/desktop_application_auto_apply.md): the build's own venv from uv.lock, STUDENT = True in its copy of Apply,
no JavaScript comments in its page code, the inputs the app reads beside its program, and the release's copy of the
commit's own files. Each OS's build script imports them and keeps its own compile, signing and package:
scripts/build_mac.py for the Mac. Standard library only, as each build script.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # apply-agent/
BUILD = ROOT / "build"
VENV = BUILD / "venv"
PYTHON = VENV / "bin" / "python"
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
# name of whoever built it. It is also the same path on every Mac that builds.
PYTHON_HOME = Path("/Users/Shared/workit-auto-apply-build/python")
NAME = "WorkIt"  # D19, revised 2026-12-21 (KAN-1126): it was "WorkIt Auto Apply"; the identifiers stay
STUDENT_LINE = ("STUDENT = False\n", "STUDENT = True\n")
# The checkout's inputs home.CODE names, staged as the app reads them. The Worker extension's vendor/ is what
# `prepare` writes on one Mac (its .gitignore), never part of the app. The Test Person sample (sample/) is not one:
# a student's app has no Test Person (2026-11-24); its data comes from WorkIt (W11).
INPUTS = ("legal/EULA.txt", "policies.default.yaml", "worker-extension")
SKIP = shutil.ignore_patterns("vendor", ".gitignore", ".DS_Store")
NOTICES = "dist/THIRD-PARTY-NOTICES.txt"  # first_run.NOTICES
# Text the checks look for in the program, read from the build's copy before the compile (`probes`), so a reworded
# docstring or comment can't make a check pass by finding nothing: a string constant that must be there
# (student.NO_MODEL), a docstring's first line that must be gone (student.NoClaude's) and a page code comment that must
# be gone (the first in dashboard_page.PAGE). Run on the build's Python: Apply's source is Python 3.12's.
PROBES = r"""
import ast, json, re, sys
package = sys.argv[1]
def body(module):
    return ast.parse(open(f"{package}/{module}.py").read()).body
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


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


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
    subprocess.run(["/usr/bin/tar", "-x", "-C", str(SOURCE)], input=archive, check=True)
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
    (tree / "worker-extension").symlink_to(source / "worker-extension")
    stamp = subprocess.run([PYTHON, "-c", "from apply.plain import extension; print(extension.store_stamp()['files'])"],
                           cwd=tree, env={**os.environ, "PYTHONPATH": str(tree / "src")}, check=True,
                           capture_output=True, text=True, encoding="utf-8").stdout.strip()
    shutil.rmtree(tree)
    return stamp


def strip_comments(package: Path, source: Path) -> None:
    """No JavaScript comments in the copy's page code, with the Worker extension's store copy unchanged: a plain
    Worker refuses guards or fixed functions whose sha256 isn't the store copy's."""
    before = store_files(package, source)
    node = package.parent / "playwright" / "driver" / "node"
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
