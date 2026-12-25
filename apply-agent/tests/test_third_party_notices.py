"""The third-party notices script (W10): what it keeps from pip-licenses and when a hand entry goes. Its
run with uv and the network is checked by hand (scripts/third_party_notices.py)."""

import importlib.util
from datetime import date
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "third_party_notices.py"
spec = importlib.util.spec_from_file_location("third_party_notices", SCRIPT)
notices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notices)


def test_a_package_keeps_its_license_and_notice_and_apply_is_left_out():
    rows = [{"Name": "apply", "Version": "0.1.0", "License": "UNKNOWN", "URL": "UNKNOWN"},
            {"Name": "certifi", "Version": "1", "License": "MPL-2.0", "URL": "https://example.org/certifi",
             "LicenseText": "the MPL text", "NoticeText": "UNKNOWN"},
            {"Name": "pyee", "Version": "2", "License": "MIT", "URL": "UNKNOWN", "LicenseText": "the MIT text",
             "NoticeText": "a notice"}]
    certifi, pyee = notices.packages(rows)
    assert (certifi.name, certifi.text, certifi.url) == ("certifi", "the MPL text", "https://example.org/certifi")
    assert (pyee.text, pyee.url) == ("the MIT text\n\na notice", "")
    text = notices.render([certifi, pyee], date(2026, 11, 14))
    assert "  certifi 1: MPL-2.0" in text and "the MPL text" in text and "a notice" in text


def test_a_hand_entry_goes_once_its_package_is_listed(tmp_path):
    (tmp_path / "Sparkle-LICENSE.txt").write_text("Sparkle's text")
    parts, missing = notices.by_hand({"pywebview"}, tmp_path, "darwin")
    names = [p.name for p in parts]
    assert "pywebview" not in names and "Sparkle" in names
    assert next(p for p in parts if p.name == "Sparkle").text == "Sparkle's text"
    assert "legal/licenses/Sparkle-LICENSE.txt" not in missing
    assert "legal/licenses/Nuitka-LICENSE-RUNTIME.txt" in missing


def test_strict_fails_while_a_license_text_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(notices, "build", lambda: ("notices", ["legal/licenses/Sparkle-LICENSE.txt"]))
    out = tmp_path / "NOTICES.txt"
    assert notices.main(["--out", str(out)]) == 0
    assert notices.main(["--out", str(out), "--strict"]) == 1
    assert out.read_text() == "notices"


def test_every_license_the_student_page_ships_is_in_the_notices():
    """Fault: window/licenses.json names a license file for a package the page ships (its build fails on a package
    with none), and no Hand entry puts that file in the notices, so the app ships the code without its text."""
    import json

    shipped = json.loads((SCRIPT.parents[1] / "window" / "licenses.json").read_text(encoding="utf-8"))
    in_notices = {hand.file for hand in notices.BY_HAND}
    assert {file for file in shipped.values() if file not in in_notices} == set()


def test_a_package_with_no_license_file_takes_its_fill_and_strict_names_one_with_none(tmp_path):
    """Fault: velopack or proxy_tools (no license file in what they ship) goes into the app with no license text, or
    with the license their metadata names wrongly; or a part with no text at all passes --strict, as the Windows
    notices did with Python's own license, which Windows keeps beside python.exe."""
    (tmp_path / "proxy_tools-LICENSE.txt").write_text("The BSD License (BSD)", encoding="utf-8")
    rows = [{"Name": "proxy_tools", "Version": "0.1.0", "License": "MIT", "URL": "UNKNOWN"},
            {"Name": "orphan", "Version": "1", "License": "MIT", "URL": "UNKNOWN"}]
    orphan, proxy = notices.packages(rows, tmp_path)
    assert (proxy.text, proxy.license) == ("The BSD License (BSD)", notices.FILLS["proxy_tools"][1])
    assert [line.split(":")[0] for line in notices.without_text([proxy, orphan])] == ["orphan"]


def test_sparkle_is_in_the_macs_notices_only():
    """Fault: the Windows app's notices list Sparkle, the Mac's updater, which it doesn't hold; or the Mac's lose it."""
    def names(system):
        return {p.name for p in notices.by_hand(set(), notices.LICENSES, system)[0]}

    assert "Sparkle" in names("darwin") and "Sparkle" not in names("win32")


def test_every_fill_names_a_license_file_that_is_there():
    """Fault: FILLS names a file legal/licenses/ lacks, so the package still has no text and every release build
    fails at --strict, as the Mac's did on three pyobjc packages (2026-12-25)."""
    assert [file for file, _ in notices.FILLS.values() if not (notices.LICENSES / file).is_file()] == []
