"""Velopack's hooks (apply.windows_setup, KAN-859): what the installed app claims, and what its uninstall leaves."""

import inspect
import subprocess
import sys

import fake_chrome
import pytest

from apply import build, chrome_host, home, updates, windows_setup
from apply.plain import extension

PROGRAM = r"C:\Users\Łukasz\AppData\Local\WorkItAutoApply\current\WorkIt.exe"


def installed() -> fake_chrome.FakeRegistry:
    registry = fake_chrome.FakeRegistry()
    windows_setup.installed("0.1.0", PROGRAM, registry)
    return registry


def test_install_claims_the_sign_in_link_for_this_program():
    # Fault: a wrong key or command, and Windows never starts the app with WorkIt's sign-in link.
    values = {(path, name): value for (_, path, name), (_, value) in installed().values.items()}
    assert values == {
        (r"Software\Classes\workit-auto-apply", ""): "URL:WorkIt",
        (r"Software\Classes\workit-auto-apply", "URL Protocol"): "",
        (r"Software\Classes\workit-auto-apply\shell\open\command", ""): f'"{PROGRAM}" "%1"',
    }


def test_only_the_program_the_key_starts_counts_as_claimed():
    # Fault: a test build, or an old install elsewhere, waits for a link Windows sends to another program.
    registry = fake_chrome.FakeRegistry()
    assert not windows_setup.claimed(PROGRAM, registry)
    windows_setup.installed("0.1.0", PROGRAM, registry)
    assert windows_setup.claimed(PROGRAM, registry)
    assert not windows_setup.claimed(r"C:\elsewhere\WorkIt.exe", registry)


def test_uninstall_keeps_the_passwords_and_waiting_writes_and_removes_the_rest(tmp_path, monkeypatch):
    # Fault: the secrets file, a copy Secrets set aside as unreadable, or the queue deleted (the student locked out
    # of each account Apply made); the data or a registry key left behind; or the hook clearing the folder
    # APPLY_HOME names, where a developer's own data may be, not the app's data folder.
    monkeypatch.setattr(build, "STUDENT", True)
    registry = installed()
    host_key = rf"{chrome_host.KEY}\{extension.HOST_NAME}"
    registry.SetValueEx(("HKEY_CURRENT_USER", host_key), "", 0, 1, "manifest.json")
    kept = (*windows_setup.KEEP, "secrets-unreadable-20261223-101010.bin")
    for name in (*kept, "open-forms.json", "secrets-unreadable-notes.txt"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "profiles" / "worker-1").mkdir(parents=True)
    windows_setup.uninstalling("0.1.0", tmp_path, registry)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(kept)
    assert registry.values == {}
    assert inspect.signature(windows_setup.uninstalling).parameters["home"].default == home.APP_FOLDER


def test_a_developer_checkout_keeps_its_data_folder(tmp_path, monkeypatch):
    # Fault: the hook run from a checkout wipes the developer's own data folder.
    monkeypatch.setattr(build, "STUDENT", False)
    (tmp_path / "profile.yaml").write_text("x", encoding="utf-8")
    windows_setup.uninstalling("0.1.0", tmp_path, installed())
    assert (tmp_path / "profile.yaml").exists()


def test_on_quit_starts_the_asked_uninstall_from_the_install_folder_or_else_installs_the_downloaded_update(
        tmp_path, monkeypatch):
    # The faults: Uninstall offered in a build with no Update.exe (it removed the data, then failed); Update.exe
    # looked for beside the program, in current\\ (it is one folder up), or started without --silent, so Velopack asks
    # again what Settings asked; an uninstall nobody asked for; or, with none asked, the downloaded update never
    # installed.
    folder = tmp_path / "WorkItAutoApply"
    program = folder / "current" / "WorkIt.exe"
    program.parent.mkdir(parents=True)
    assert not windows_setup.can_uninstall(str(program))
    (folder / windows_setup.UPDATER).write_bytes(b"")
    assert windows_setup.can_uninstall(str(program))
    installs, started = [], []
    monkeypatch.setattr(updates, "install_pending", lambda: installs.append(True))
    monkeypatch.setattr(windows_setup, "_uninstall_asked", False)
    windows_setup.on_quit(str(program), started.append)
    assert (installs, started) == ([True], [])
    windows_setup.request_uninstall()
    windows_setup.on_quit(str(program), started.append)
    assert started == [[folder / windows_setup.UPDATER, "--uninstall", "--silent"]] and installs == [True]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own named mutex")
def test_a_second_copy_of_the_app_finds_the_one_windows_mutex_taken():
    # Fault: a second copy opens a second window, whose start sweeps the open forms' files (local_data.sweep) and
    # lets Velopack install a downloaded update under the first window; or the mutex outlives its program.
    assert windows_setup.only_copy()
    second = "from apply import windows_setup; print(windows_setup.only_copy())"
    assert subprocess.run([sys.executable, "-c", second], capture_output=True, text=True).stdout.strip() == "False"
