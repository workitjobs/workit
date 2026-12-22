"""The Linux build's own checks and its tarball (scripts/build_linux.py, KAN-1097), on made-up folders: no compile, no
network. CI's build (build-app-linux.yml) runs the rest. In CI."""

import fnmatch
import hashlib
import importlib.util
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from apply.sign_in_link import SCHEME

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_linux.py"
spec = importlib.util.spec_from_file_location("build_linux", SCRIPT)
build_linux = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_linux)


def test_the_app_leaves_every_system_library_to_the_system_and_keeps_its_own():
    # The faults: Ubuntu 22.04's GLib beside the program, which a newer WebKitGTK can't load with; or no libpython.
    def left_out(path: str) -> bool:
        return any(fnmatch.fnmatch(path, pattern) for pattern in build_linux.SYSTEM_LIBRARIES)

    assert all(map(left_out, ("libglib-2.0.so.0", "libpango-1.0.so.0", "libpcre.so.3", "libcairo.so.2")))
    assert not any(map(left_out, ("libpython3.12.so.1.0", "gi/_gi.so", "cryptography.libs/libssl.so.3")))


def test_a_system_library_or_typelib_in_the_app_is_found(tmp_path):
    report = tmp_path / "report.xml"
    report.write_text('''<r><included_dll dest_path="x/libffi.so.8" source_path="/usr/lib/libffi.so.8" ignored="no"/>
        <included_dll dest_path="x/libz.so.1" source_path="/usr/lib/libz.so.1" ignored="yes"/>
        <included_dll dest_path="y/own.so" source_path="${sys.prefix}/y/own.so" ignored="no"/></r>''')
    app = tmp_path / "app"
    (app / "girepository").mkdir(parents=True)
    for name in ("libpython3.12.so.1.0", "libcairo.so.2", "girepository/Gtk-3.0.typelib"):
        (app / name).touch()
    assert build_linux.system_parts(report, app) == ["girepository/Gtk-3.0.typelib", "libcairo.so.2", "x/libffi.so.8"]


def test_the_newest_glibc_is_read_as_numbers():
    assert build_linux.newest_glibc("Name: GLIBC_2.4  Name: GLIBC_2.35 GLIBC_PRIVATE CXXABI_1.3") == (2, 35)
    assert build_linux.newest_glibc("no version information") == (0,)


def test_an_update_test_changes_only_apps_version(tmp_path):
    # The faults: a "-1" that stops every Start (KAN-1102), and a changed dependency's version.
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = "0.1.0"\ndependencies = ["x>=1"]\n')
    build_linux.set_version(pyproject, build_linux.version_number("0.1.1"))
    assert pyproject.read_text() == '[project]\nversion = "0.1.1"\ndependencies = ["x>=1"]\n'
    with pytest.raises(ValueError, match="numbers and dots"):
        build_linux.version_number("0.1.0-1")


def test_the_tarball_names_no_builder_and_is_the_same_each_time(tmp_path):
    app = tmp_path / build_linux.NAME
    app.mkdir()
    (app / build_linux.NAME).write_text("program")
    (app / build_linux.NAME).chmod(0o700)
    (app / "VERSION").write_text("0.1.0\n")
    (app / "VERSION").chmod(0o600)  # a builder's umask: a student who isn't root must read it in /opt
    first, second = tmp_path / "a.tar.gz", tmp_path / "b.tar.gz"
    digest = build_linux.make_tarball(app, first, 1_700_000_000)
    assert digest == build_linux.make_tarball(app, second, 1_700_000_000) == hashlib.sha256(first.read_bytes()).hexdigest()
    with tarfile.open(first) as tar:
        got = {m.name: (m.mode, m.uid, m.uname) for m in tar}
    top = build_linux.NAME
    assert got == {top: (0o755, 0, "root"), f"{top}/VERSION": (0o644, 0, "root"), f"{top}/{top}": (0o755, 0, "root")}


def test_the_menu_entry_claims_the_sign_in_link_under_the_apps_id():
    entry = dict(line.split("=", 1) for line in (SCRIPT.parents[1] / build_linux.DESKTOP).read_text().splitlines()[1:])
    assert entry["MimeType"] == f"x-scheme-handler/{SCHEME};"
    assert entry["Exec"] == f"{build_linux.NAME} %u"
    assert entry["Icon"] == entry["StartupWMClass"] == build_linux.NAME
    icon = (SCRIPT.parents[1] / build_linux.ICON).read_bytes()
    assert (icon[16:20], icon[20:24]) == ((512).to_bytes(4, "big"),) * 2  # the PNG header's width and height


@pytest.mark.skipif(sys.platform != "linux" or os.getuid() == 0, reason="a Linux student's script")
def test_the_tarballs_menu_script_names_the_folder_it_is_in_and_takes_it_away_again(tmp_path):
    # The fault: a menu entry with no full path, so the browser's sign-in link starts nothing.
    root, app, data = SCRIPT.parents[1], tmp_path / "my apps" / build_linux.NAME, tmp_path / "data"
    for file, place in ((build_linux.DESKTOP, "share/applications"), (build_linux.MENU_SCRIPT, "."),
                        (build_linux.ICON, "share/icons/hicolor/512x512/apps")):
        (app / place).mkdir(parents=True, exist_ok=True)
        (app / place / file.name).write_bytes((root / file).read_bytes())
    script = ["/bin/sh", app / build_linux.MENU_SCRIPT.name]
    env = {**os.environ, "XDG_DATA_HOME": str(data)}
    subprocess.run(script, env=env, check=True, capture_output=True)
    entry = data / "applications" / build_linux.DESKTOP.name
    assert f'Exec="{app / build_linux.NAME}" %u' in entry.read_text().splitlines()
    assert (data / "icons/hicolor/512x512/apps" / build_linux.ICON.name).is_file()
    subprocess.run([*script, "--remove"], env=env, check=True, capture_output=True)
    assert not entry.exists() and not list(data.rglob("*.png"))


@pytest.mark.skipif(sys.platform != "linux", reason="the stand-in program is a shell script")
def test_the_build_refuses_a_version_or_a_folder_that_isnt_the_programs_own(tmp_path):
    # The faults: VERSION with a package's "-1", which stops every Start (KAN-1102); a program that reads its files
    # beside the link it was started through; and one that lacks a module or drops the sign-in link.
    app = tmp_path / build_linux.NAME
    app.mkdir()
    tarball = tmp_path / f"{build_linux.NAME}-0.1.0-linux-x86_64.tar.gz"

    def program(code: Path, more: str = "") -> None:
        (app / build_linux.NAME).write_text(f"""#!/bin/sh\n{more}\nmkdir -p "$APPLY_HOME"
case $1 in workit*) printf %s "$1" > "$APPLY_HOME/sign-in-link"; exit;; esac\necho '{{"version": "0.1.0", "code": "{code}"}}'\n""")
        (app / build_linux.NAME).chmod(0o755)

    program(app)
    (app / "VERSION").write_text("0.1.0\n")
    build_linux.check_program(app, tarball)
    with pytest.raises(SystemExit, match="versions differ"):
        build_linux.check_program(app, tmp_path / f"{build_linux.NAME}-0.1.1-linux-x86_64.tar.gz")
    (app / "VERSION").write_text("0.1.0-1\n")
    with pytest.raises(SystemExit, match="versions differ"):
        build_linux.check_program(app, tarball)
    program(tmp_path)
    with pytest.raises(SystemExit, match="not from its own folder"):
        build_linux.check_program(app, tarball)
    program(app, "[ $1 = --build-check ] || exit 0")
    with pytest.raises(SystemExit, match="sign-in link"):
        build_linux.check_program(app, tarball)
    program(app, "exit 1")
    with pytest.raises(SystemExit, match="lacks a module"):
        build_linux.check_program(app, tarball)
