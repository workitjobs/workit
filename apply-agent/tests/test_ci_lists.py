"""Every test file here runs in CI (KAN-1139). The workflows name Apply's test files one by one, and 69 files that no
list named broke for weeks with nobody told."""

import re
from pathlib import Path

TESTS = Path(__file__).parent
WORKFLOWS = TESTS.parent.parent / ".github" / "workflows"


def named(workflow: str) -> set[str]:
    """The test files a workflow runs: a comment that names one runs nothing."""
    code = re.sub(r"(^|\s)#.*", "", workflow, flags=re.MULTILINE)
    return set(re.findall(r"\btests/(test_\w+\.py)", code))


def test_every_test_file_is_in_a_ci_list():
    """Fault: a new test file joins no list, so CI never runs it."""
    listed = set().union(*(named(path.read_text(encoding="utf-8")) for path in WORKFLOWS.glob("*.yml")))
    missing = sorted({path.name for path in TESTS.glob("test_*.py")} - listed)
    assert not missing, (f"No CI job runs {', '.join(missing)}. Add each to a list: apply-fast in ci.yml when it opens "
                         "no browser, else the apply job in mac-tests.yml (apply-agent/CLAUDE.md, Testing).")
