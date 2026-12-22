"""Velopack's hooks (apply.windows_setup, KAN-859): what the installed app claims, and what its uninstall leaves."""

from pathlib import Path

import fake_chrome

from apply import build, chrome_host, windows_setup
from apply.plain import extension

PROGRAM = r"C:\Users\Łukasz\AppData\Local\WorkItAutoApply\current\WorkIt Auto Apply.exe"


def installed() -> fake_chrome.FakeRegistry:
    registry = fake_chrome.FakeRegistry()
    windows_setup.installed("0.1.0", PROGRAM, registry)
    return registry


def test_install_claims_the_sign_in_link_for_this_program():
    # Fault: a wrong key or command, and Windows never starts the app with WorkIt's sign-in link.
    values = {(path, name): value for (_, path, name), (_, value) in installed().values.items()}
    assert values == {
        (r"Software\Classes\workit-auto-apply", ""): "URL:WorkIt Auto Apply",
        (r"Software\Classes\workit-auto-apply", "URL Protocol"): "",
        (r"Software\Classes\workit-auto-apply\shell\open\command", ""): f'"{PROGRAM}" "%1"',
    }


def test_only_the_program_the_key_starts_counts_as_claimed():
    # Fault: a test build, or an old install elsewhere, waits for a link Windows sends to another program.
    registry = fake_chrome.FakeRegistry()
    assert not windows_setup.claimed(PROGRAM, registry)
    windows_setup.installed("0.1.0", PROGRAM, registry)
    assert windows_setup.claimed(PROGRAM, registry)
    assert not windows_setup.claimed(r"C:\elsewhere\WorkIt Auto Apply.exe", registry)


def test_uninstall_keeps_the_passwords_and_waiting_writes_and_removes_the_rest(tmp_path, monkeypatch):
    # Fault: the secrets file or the queue deleted (the student locked out of each account Apply made), or the
    # data or a registry key left behind.
    monkeypatch.setattr(build, "STUDENT", True)
    registry = installed()
    host_key = rf"{chrome_host.KEY}\{extension.HOST_NAME}"
    registry.SetValueEx(("HKEY_CURRENT_USER", host_key), "", 0, 1, "manifest.json")
    for name in (*windows_setup.KEEP, "open-forms.json"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    (tmp_path / "profiles" / "worker-1").mkdir(parents=True)
    windows_setup.uninstalling("0.1.0", tmp_path, registry)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(windows_setup.KEEP)
    assert registry.values == {}


def test_a_developer_checkout_keeps_its_data_folder(tmp_path, monkeypatch):
    # Fault: the hook run from a checkout wipes the developer's own data folder.
    monkeypatch.setattr(build, "STUDENT", False)
    (tmp_path / "profile.yaml").write_text("x", encoding="utf-8")
    windows_setup.uninstalling("0.1.0", tmp_path, installed())
    assert (tmp_path / "profile.yaml").exists()


def test_settings_uninstall_starts_velopacks_uninstaller_from_the_install_folder_with_no_window_of_its_own():
    # The faults: Update.exe looked for beside the program, in current\ (it is one folder up), or started without
    # --silent, so Velopack asks again what Settings already asked.
    started = []
    windows_setup.uninstall(str(Path("WorkItAutoApply", "current", "WorkIt Auto Apply.exe")), started.append)
    assert started == [[Path("WorkItAutoApply", "Update.exe"), "--uninstall", "--silent"]]
