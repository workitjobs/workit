"""
The Fill engine's Rules table (KAN-745), as the API serves it (KAN-756):
the engine's own bundled table, read from the JSON its build writes into the
submodule (`autofiller_extension/fill-engine/dist/rules-table.json`, which
the engine's CI keeps equal to `bundledRules()`). Never a copy kept here: a
copy drifts from the engine the extension ships.

**The one exception is for Store extensions before 1.0.12** (KAN-1037): they
ship engine 0.3.58, whose `loadRules` refuses engine 0.4.0's table (a value
function it lacks, `allowed`), as 0.4.0 refuses 0.3.58's (`consent`), and a
refused table is a basic fill on every posting. So `for_site` serves those
versions 0.3.58's own table, `dist/rules-table-0.3.58.json` in the engine's
own repo (private, as the table is: this repo is public), beside the table
it serves, where the image copies it too. Delete it, with `OLD_STORE` and
its test, once the Chrome Web Store dashboard shows no installs below 1.0.12. A checkout's unpacked extension (0.x) runs the
submodule's engine, so it gets the submodule's table.

Read once at start (`load`, from app/main.py's lifespan) and again on the
first use if that failed, so the app still starts without the submodule
(backend/CLAUDE.md, "The app starts with no credentials"); the image always
has it (Dockerfile). The table is handed on as data: nothing here names its
version or its fields beyond `answers` and `systems`, so the engine's next
schema version is a data change (a submodule bump), not a change here.
"""

import copy
import json
import logging
from typing import Any

from app.config import get_settings
from app.schemas.extension_config import version_key

logger = logging.getLogger(__name__)

_table: dict[str, Any] | None = None
# The Store versions that ship engine 0.3.58, from the first Store version to the one before 1.0.12, and its table.
OLD_STORE = ((1, 0, 0, 0), (1, 0, 12, 0))
BEFORE_0_4_0 = "rules-table-0.3.58.json"  # beside rules_table_path, in the engine's dist/
_before: dict[str, Any] | None = None


class NoRulesTable(Exception):
    """The engine's table is not on this computer (the submodule isn't checked out or built)."""


def load() -> dict[str, Any] | None:
    """Reads the engine's table into memory; None, logged, when it isn't there."""
    global _table
    path = get_settings().rules_table_path
    try:
        _table = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("No Fill engine Rules table at %s: /extension/rules answers 503 (git submodule update --init)", path)
        return None
    return _table


def bundled() -> dict[str, Any]:
    """The whole table as the engine bundles it. NoRulesTable when it isn't there."""
    table = _table if _table is not None else load()
    if table is None:
        raise NoRulesTable
    return table


def sites() -> set[str]:
    """The job systems the engine's table has data for."""
    return set(bundled().get("systems") or {})


def before_0_4_0() -> dict[str, Any]:
    """Engine 0.3.58's table, for Store extensions before 1.0.12. NoRulesTable when it isn't there."""
    global _before
    if _before is None:
        try:
            _before = json.loads(get_settings().rules_table_path.with_name(BEFORE_0_4_0).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise NoRulesTable from None
    return _before


def for_site(site: str, extension: str | None = None) -> dict[str, Any]:
    """
    What one job system's fill loads: the whole table with `systems` cut to
    that site, a fresh copy the caller may change. The engine's `loadRules`
    replaces everything on each load, so the answer rules always come along.
    `extension` is the version the extension names (X-WorkIt-Extension): a
    Store version before 1.0.12 gets engine 0.3.58's table.
    """
    key = version_key(extension) if extension else None
    old = key is not None and OLD_STORE[0] <= key < OLD_STORE[1]
    table = copy.deepcopy(before_0_4_0() if old else bundled())
    table["systems"] = {site: table.get("systems", {})[site]}
    return table
