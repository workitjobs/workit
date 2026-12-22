"""Build WorkIt Auto Apply for Linux: a folder and a tarball of it (L11 of ../docs/linux_desktop.md, KAN-1097).

    python3 scripts/build_linux.py              (from apply-agent/, on x86_64 Ubuntu 22.04)
    python3 scripts/build_linux.py --release    (a build for students)

.github/workflows/build-app-linux.yml runs it and lists the system packages it needs: a C compiler, patchelf and the
headers PyGObject and pycairo compile against. Beside those it needs uv and the network. Build on Ubuntu 22.04: a
program runs on its own glibc and newer ones, never on an older one. Any python3 from 3.10 runs it, with the standard
library only. It takes the Mac build's steps from scripts/build_app.py wherever they are the same, so both apps hold
the same code:

1. A venv of its own, build/venv, from uv.lock (build_app.make_venv).
2. STUDENT = True in that copy, and no JavaScript comments in its page code, with the Worker extension's store copy
   unchanged (build_app.set_student, strip_comments).
3. The third-party notices and the inputs the app reads beside its program (build_app.stage_inputs).
4. Nuitka compiles scripts/app_entry.py as a standalone folder, with no module of build.DEVELOPER and no docstrings.
   GTK, WebKitGTK and every other system library stay out (SYSTEM_LIBRARIES): the student's own computer has them.
5. VERSION, the .desktop file and the icon, which the packages install, and README.txt and add-to-menu.sh, which add
   the app to one student's menu from the tarball alone.
6. The Mac build's checks, and Linux's own: no system library or typelib in the folder, every module it loads by name
   (LOADED_BY_NAME), no newer glibc than Ubuntu 22.04's, and a program that starts.
7. build/out/workit-auto-apply-<version>-linux-x86_64.tar.gz, its .sha256, and build.json, which names the commit, the
   Fill engine's pin (the app downloads the engine, and never holds it) and the digest.

`--release` builds from the current commit's own files (`git archive`), never the working tree, with complete notices
and no ccache, as on the Mac (build_app.py's docstring says why). `--version 0.1.1` makes that build under another
version, to test an update from one tarball to the next; build.json says it is no release.
"""

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

_spec = importlib.util.spec_from_file_location("build_app", Path(__file__).resolve().with_name("build_app.py"))
build_app = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_app)

# Where the build's Python and uv's cache go: what the app holds carries both paths (Python's build settings, and the
# folder PyGObject was compiled in), so neither may name the person who builds, as on the Mac (build_app.PYTHON_HOME).
SHARED = Path("/var/tmp/workit-auto-apply-build")
build_app.PYTHON_HOME = SHARED / "python"

ROOT, OUT, DATA, ENTRY = build_app.ROOT, build_app.OUT, build_app.DATA, build_app.ENTRY
NAME = "workit-auto-apply"  # the program, its folder, the .desktop file, the icon, and the window's app id
APP = OUT / NAME
REPORT = OUT / "report.xml"
GLIBC = (2, 35)  # Ubuntu 22.04's, the oldest the app runs on
DESKTOP = Path("assets", "linux", f"{NAME}.desktop")
ICON = Path("assets", "linux", f"{NAME}.png")  # app-icon.png's shape at 512 px, without the Mac grid's wide margin
README = Path("assets", "linux", "README.txt")
MENU_SCRIPT = Path("scripts", "linux", "add-to-menu.sh")
ENGINE = "autofiller_extension/fill-engine"  # from the repo's top folder

# Nuitka copies every library a program links beside it, and GTK's typelibs. The app must use the student's own: the
# WebKitGTK there loads the GLib of its own system, and Ubuntu 22.04's older one beside the program would come first.
# By the path in the app: every library that stands in the app's top folder but Python's own (libpython).
SYSTEM_LIBRARIES = ("lib[!p]*", "libp[!y]*")
TYPELIBS = "girepository"
# Namespaces PyGObject's overrides try to import, that Ubuntu 22.04's GLib (2.72) doesn't have: Nuitka 4.3.5 stops on
# one it can't find. The build gives it empty ones, and the app loads the student's own, or goes on without.
NEWER_NAMESPACES = ("GioUnix", "GLibUnix", "GioWin32")
EMPTY_GIR = """<?xml version="1.0"?>
<repository version="1.2" xmlns="http://www.gtk.org/introspection/core/1.0"
            xmlns:c="http://www.gtk.org/introspection/c/1.0">
  <namespace name="{name}" version="2.0" c:identifier-prefixes="G" c:symbol-prefixes="g"/>
</repository>
"""
# Modules the app imports inside a function or by name: a build without one starts, then fails at sign-in (the Secret
# Service through keyring) or at the window.
LOADED_BY_NAME = ("keyring.backends.SecretService", "secretstorage", "jeepney", "jeepney.io.blocking",
                  "webview.platforms.gtk", "gi.overrides.Gio", "gi.overrides.GLib", "gi.overrides.Gtk", "gi._gi_cairo",
                  "cairo")
SIGN_IN_LINK = "workit-auto-apply://signed-in?code=build-check"
SYSTEM_FOLDERS = ("/usr/lib", "/lib", "/usr/local/lib")


def preflight(release: bool) -> None:
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        sys.exit("Build WorkIt Auto Apply for Linux on x86_64 Linux. On a Mac: scripts/build_app.py.")
    glibc = tuple(int(part) for part in os.confstr("CS_GNU_LIBC_VERSION").split()[-1].split(".")[:2])
    if release and glibc > GLIBC:
        sys.exit(f"Build a release on Ubuntu 22.04: this system's glibc {glibc[0]}.{glibc[1]} is newer, and the app "
                 "would not start on the older one.")
    if missing := [tool for tool in ("uv", "cc", "patchelf", "pkg-config", "readelf", "g-ir-compiler") if not shutil.which(tool)]:
        sys.exit(f"Install these first: {', '.join(missing)} (.github/workflows/build-app-linux.yml has the list).")
    SHARED.mkdir(mode=0o755, exist_ok=True)
    if SHARED.is_symlink() or SHARED.stat().st_uid != os.getuid():  # every user can write in /var/tmp
        sys.exit(f"{SHARED} belongs to another user: the build would run what they put there.")
    os.environ["UV_CACHE_DIR"] = str(SHARED / "uv-cache")


def empty_typelibs() -> Path:
    """A folder with an empty typelib for each of NEWER_NAMESPACES, for the compile only."""
    folder = build_app.BUILD / "typelibs"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for name in NEWER_NAMESPACES:
        gir = folder / f"{name}-2.0.gir"
        gir.write_text(EMPTY_GIR.format(name=name), encoding="utf-8")
        build_app.run(["g-ir-compiler", gir, "-o", gir.with_suffix(".typelib")])
    return folder


def compile_app(source: Path, developer: list[str], release: bool) -> None:
    # No compiler flag and no PYTHON* variable from the shell (build_app.compile_app).
    env = {key: value for key, value in os.environ.items()
           if key not in build_app.COMPILER_ENV and not key.startswith("PYTHON")}
    env["GI_TYPELIB_PATH"] = str(empty_typelibs())
    shutil.rmtree(APP, ignore_errors=True)
    shutil.rmtree(OUT / f"{ENTRY.stem}.dist", ignore_errors=True)
    data = [f"--include-data-dir={DATA / name}={name}" if (DATA / name).is_dir()
            else f"--include-data-files={DATA / name}={name}" for name in (*build_app.INPUTS, build_app.NOTICES)]
    build_app.run([
        build_app.PYTHON, "-m", "nuitka", "--mode=standalone", f"--output-dir={OUT}", f"--output-filename={NAME}",
        "--include-distribution-metadata=apply", "--include-package-data=apply",
        *(f"--noinclude-data-files={path}" for path in build_app.LEAVE_OUT),
        "--playwright-include-browser=none",  # Workers run the student's Chrome
        *(f"--noinclude-dlls={pattern}" for pattern in SYSTEM_LIBRARIES),
        f"--noinclude-data-files={TYPELIBS}/*",
        # What PyGObject loads by name at run time. The student's typelibs can name a namespace that Ubuntu 22.04's
        # don't (GioUnix): with no flag, Nuitka refuses each one it didn't see here.
        "--include-package=gi.overrides", "--include-module=gi._gi_cairo",
        "--no-deployment-flag=gi-runtime-namespaces",
        "--python-flag=no_docstrings", "--python-flag=isolated", "--python-flag=safe_path",
        "--assume-yes-for-downloads", *(["--disable-cache=ccache"] if release else []), f"--report={REPORT}",
        *(f"--nofollow-import-to={module}" for module in developer), *data, source / ENTRY], cwd=source, env=env)
    (OUT / f"{ENTRY.stem}.dist").rename(APP)


def add_desktop_files(source: Path, version: str) -> None:
    """What a package installs beside the program: the version on disk, which the open window compares with its own
    before each Start (KAN-1102), and the menu entry, which claims WorkIt's sign-in link, with its icon."""
    (APP / "VERSION").write_text(version + "\n", encoding="utf-8")
    for file, folder in ((DESKTOP, "applications"), (ICON, "icons/hicolor/512x512/apps")):
        (APP / "share" / folder).mkdir(parents=True)
        shutil.copy2(source / file, APP / "share" / folder / file.name)
    for file in (README, MENU_SCRIPT):
        shutil.copy2(source / file, APP / file.name)


def system_parts(report: Path, app: Path) -> list[str]:
    """What the app holds that is the system's: a library Nuitka took from a system folder, any in the app's top
    folder but Python's own, or a typelib."""
    from_system = {dll.get("dest_path", "") for dll in ET.parse(report).getroot().iter("included_dll")
                   if dll.get("ignored") != "yes" and dll.get("source_path", "").startswith(SYSTEM_FOLDERS)}
    beside = {p.name for p in app.glob("lib*.so*") if not p.name.startswith("libpython")}
    return sorted(from_system | beside | {str(p.relative_to(app)) for p in app.rglob("*.typelib")})


def newest_glibc(symbols: str) -> tuple[int, ...]:
    """The newest glibc that `readelf --version-info`'s output asks for."""
    return max((tuple(map(int, v.split("."))) for v in re.findall(r"\bGLIBC_(\d+(?:\.\d+)+)", symbols)), default=(0,))


def elf_files(app: Path) -> list[Path]:
    def elf(path: Path) -> bool:
        with path.open("rb") as file:
            return file.read(4) == b"\x7fELF"

    return [p for p in sorted(app.rglob("*")) if p.is_file() and not p.is_symlink() and elf(p)]


def check_program(app: Path, tarball: Path) -> None:
    """Start the built program through a link in another folder, as /usr/bin's starts it: it holds every module it
    loads by name, reads its files from its own folder, hands WorkIt's sign-in link on (sign_in_link.deliver), and its
    version is VERSION's and the tarball's. The app compares its version with VERSION before each Start (KAN-1102), so
    another text there would stop them all."""
    with tempfile.TemporaryDirectory() as folder:
        link = Path(folder) / NAME
        link.symlink_to(app / NAME)
        env = {**os.environ, "HOME": folder, "APPLY_HOME": f"{folder}/data"}
        done, handed = (subprocess.run([link, *arguments], cwd=folder, capture_output=True, text=True, encoding="utf-8",
                                       timeout=120, check=False, env=env)
                        for arguments in (("--build-check", *LOADED_BY_NAME), (SIGN_IN_LINK,)))
        inbox = Path(folder, "data", "sign-in-link")  # sign_in_link.INBOX
        got = inbox.read_text(encoding="utf-8") if inbox.is_file() else ""
    if done.returncode != 0:
        sys.exit(f"The program doesn't start, or lacks a module (exit {done.returncode}): {done.stderr.strip()[-2000:]}")
    if handed.returncode != 0 or got != SIGN_IN_LINK:
        sys.exit(f"The program didn't take WorkIt's sign-in link (exit {handed.returncode}): {handed.stderr.strip()[-2000:]}")
    said = json.loads(done.stdout.splitlines()[-1])
    if Path(said["code"]) != app:
        sys.exit(f"The program reads its files from {said['code']}, not from its own folder {app}.")
    on_disk = (app / "VERSION").read_text(encoding="utf-8").strip()
    if said["version"] != on_disk or tarball.name != f"{NAME}-{on_disk}-linux-x86_64.tar.gz":
        sys.exit(f"The versions differ: the program's is {said['version']}, VERSION's {on_disk}, and the tarball is "
                 f"{tarball.name}.")


def check(developer: list[str], probes: dict[str, str], tarball: Path) -> None:
    """The Mac build's checks (build_app.check) on the Linux folder, then Linux's own."""
    compiled = {module.get("name") for module in ET.parse(REPORT).getroot().iter("module")}
    if found := sorted(compiled & set(developer)):
        sys.exit(f"The app compiled in developer modules: {', '.join(found)}. Import them only where "
                 "build.STUDENT never runs (apply-agent/CLAUDE.md).")
    if found := sorted(str(p.relative_to(APP)) for p in APP.rglob("*") if p.suffix in (".py", ".pyc")):
        sys.exit(f"The app holds Python source or bytecode, which reads back as code: {', '.join(found[:10])}")
    if found := [path for path in build_app.LEAVE_OUT if (APP / path).exists()]:
        sys.exit(f"The app holds files it must leave out: {', '.join(found)}")
    if missing := [path for path in (*build_app.INPUTS, build_app.NOTICES, "playwright/driver/node")
                   if not (APP / path).exists()]:
        sys.exit(f"The app lacks files it reads: {', '.join(missing)}")
    program = (APP / NAME).read_bytes()
    if probes["constant"].encode() not in program:
        sys.exit("The docstring check can't read the program's constants: it found no known string in it.")
    if probes["docstring"].encode() in program:
        sys.exit("The app still holds docstrings: Nuitka's no_docstrings flag didn't take.")
    if probes["comment"].encode() in program:
        sys.exit("The app still holds its page code's comments: scripts/strip_js_comments.py didn't take.")
    # The files this build makes: the program and Python's library, and PyGObject and pycairo, which have no wheel
    # and compile here. Others carry their own builders' paths.
    home = (str(Path.home()) + "/").encode()
    ours = [APP / NAME, *APP.glob("libpython*"), *(p for package in ("gi", "cairo") for p in (APP / package).rglob("*.so"))]
    if found := [str(p.relative_to(APP)) for p in ours if home in p.read_bytes()]:
        sys.exit(f"The app names this computer's home folder ({home.decode()}), and with it who built it: "
                 f"{', '.join(found)}")
    if found := system_parts(REPORT, APP):
        sys.exit(f"The app holds libraries that must come from the student's system: {', '.join(found)}. "
                 "Fix SYSTEM_LIBRARIES in scripts/build_linux.py.")
    for path in elf_files(APP):
        needs = newest_glibc(subprocess.run(["readelf", "--version-info", "--wide", path], check=True,
                                            capture_output=True, text=True, encoding="utf-8").stdout)
        if needs > GLIBC:
            sys.exit(f"{path.relative_to(APP)} needs glibc {'.'.join(map(str, needs))}, newer than Ubuntu 22.04's.")
    check_program(APP, tarball)
    # The relay a plain Worker's Chrome starts, run with no Chrome above it: the program must load and answer so.
    flag = build_app.venv_python("from apply.plain import host; print(host.APP_FLAG)")
    done = subprocess.run([APP / NAME, flag], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", timeout=120, check=False)
    if "no plain Worker's Chrome started it" not in done.stderr:
        sys.exit(f"The program doesn't start (exit {done.returncode}): {done.stderr.strip()[-2000:]}")
    print(f"Checked: no developer module, no Python source or bytecode, no docstrings, no page code comments, no home "
          f"folder, no system library, glibc {'.'.join(map(str, GLIBC))} or older ({len(compiled)} modules).", flush=True)


def make_tarball(app: Path, tarball: Path, made: int) -> str:
    """`app` as one top folder in a .tar.gz, owned by root, each file dated `made`; returns the tarball's sha256."""
    def plain(info: tarfile.TarInfo) -> tarfile.TarInfo:
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mtime = made
        info.mode = 0o755 if info.isdir() or info.mode & 0o100 else 0o644
        return info

    with tarball.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=made) as packed, \
            tarfile.open(fileobj=packed, mode="w", format=tarfile.PAX_FORMAT) as tar:
        tar.add(app, arcname=app.name, filter=plain)  # tarfile adds a folder's files in name order
    return hashlib.sha256(tarball.read_bytes()).hexdigest()


def version_number(text: str) -> str:
    """`text`, when it is numbers and dots: a package's version and the tarball's name allow no "-"."""
    if not re.fullmatch(r"\d+(\.\d+)*", text):
        raise ValueError(f"The app's version must be numbers and dots, not {text!r}")
    return text


def set_version(pyproject: Path, version: str) -> None:
    text, changed = re.subn(r'(?m)^version = ".*"$', f'version = "{version}"', pyproject.read_text(encoding="utf-8"))
    if changed != 1:
        sys.exit(f"{pyproject} has no single version line.")
    pyproject.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--release", action="store_true",
                        help="a build for students: the commit's files, complete notices, no ccache")
    parser.add_argument("--version", type=version_number, help="with --release: the same build under another version, to "
                        "test an update (no release)")
    args = parser.parse_args()
    if args.version and not args.release:
        parser.error("--version goes with --release: it changes the exported commit, never the working tree")
    preflight(args.release)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in (*OUT.glob(f"{NAME}-*.tar.gz*"), OUT / "build.json"):  # a failed build leaves no earlier download
        old.unlink(missing_ok=True)
    commit = build_app.git("rev-parse", "HEAD")
    changed = bool(build_app.git("status", "--porcelain", "--untracked-files=all", "--", "."))
    if args.release:
        if build_app.git("status", "--porcelain", "--", "scripts"):
            sys.exit("Commit scripts/ first: a release runs the committed build, and build.json names its commit.")
        source = build_app.committed(commit)
        if args.version:
            set_version(source / "pyproject.toml", args.version)
    else:
        source, commit = ROOT, commit + ("+changes" if changed else "")
    package = build_app.make_venv(source)
    build_app.set_student(package)
    probes = json.loads(build_app.venv_python(build_app.PROBES, package))
    build_app.strip_comments(package, source)
    developer = sorted(build_app.venv_python("import apply.build as b; print(*b.DEVELOPER)").split())
    version = build_app.venv_python("import importlib.metadata as m; print(m.version('apply'))")
    version_number(version)
    build_app.stage_inputs(source, strict=args.release)
    compile_app(source, developer, release=args.release)
    add_desktop_files(source, version)
    tarball = OUT / f"{NAME}-{version}-linux-x86_64.tar.gz"
    check(developer, probes, tarball)
    digest = make_tarball(APP, tarball, int(build_app.git("show", "-s", "--format=%ct", "HEAD")))
    tarball.with_name(tarball.name + ".sha256").write_text(f"{digest}  {tarball.name}\n", encoding="utf-8")
    pin = build_app.git("rev-parse", f"HEAD:{ENGINE}")
    (OUT / "build.json").write_text(json.dumps({
        "version": version, "build": datetime.now(timezone.utc).strftime("%Y%m%d%H%M"),  # noqa: UP017 (3.10 has no UTC)
        "commit": commit, "release": args.release and not args.version, "engine_pin": pin, "tarball": tarball.name, "sha256": digest,
    }, indent=2) + "\n", encoding="utf-8")
    size = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file()) / 1e6
    print(f"Built {APP} ({size:.0f} MB) and {tarball.name} ({tarball.stat().st_size / 1e6:.0f} MB), unsigned.\n"
          f"sha256 {digest}")


if __name__ == "__main__":
    main()
