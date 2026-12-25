"""Third-party notices for WorkIt Auto Apply (KAN-723, W10 of docs/desktop_application_auto_apply.md).

    uv run python scripts/third_party_notices.py [--out dist/THIRD-PARTY-NOTICES.txt] [--strict]

Writes one plain-text file with the license of each part of other people's software the app ships:

1. Apply's Python packages without the dev group, read by pip-licenses from a new environment built
   from uv.lock (`uv export --no-dev`). A dev tool never lands in the file, and a package added to
   pyproject.toml lands in it with no edit here.
2. Playwright's driver: Node.js and playwright-core, from the driver's own license and notice files.
3. Python itself (Nuitka compiles its runtime into the app), from the interpreter's LICENSE.txt.
4. BY_HAND: what no Python package gives, each with its license name. A hand entry whose package
   pip-licenses already lists is left out, so pywebview's entry goes by itself once W5 adds it to
   the dependencies. The full text of a hand entry comes from legal/licenses/<file>; until that
   file exists the entry says so, and --strict fails (W8's build runs with --strict). A hand entry
   with a `system` is in that OS's app only (Sparkle, the Mac's updater).
5. FILLS: the text of a package that ships no license file (velopack, proxy_tools), from
   legal/licenses/. --strict fails on any part with no text at all: a package FILLS lacks, or a
   Python whose LICENSE.txt wasn't found (Windows keeps it beside python.exe, not in Lib).

Run it on the Mac that builds the app: packages resolve for the platform the script runs on. It
needs uv and the network (uvx fetches pip-licenses, pinned in PIP_LICENSES; the new environment downloads
the packages).
"""

import argparse
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENSES = ROOT / "legal" / "licenses"
RULE = "=" * 78
# The app's name as a page about it says it (KAN-1126): the notices are made on the OS whose app they go in.
APP_NAME = "WorkIt for Windows" if sys.platform == "win32" else "WorkIt for Mac"
THIN = "-" * 78
# Pinned: uvx fetched the newest, and 6.0.2 (2026-12-12) crashed on --with-license-file with KeyError 'license_text',
# which failed every app build (the first Windows build too, 2026-12-16). Move it only after a build passes on the
# new version, on the Mac and on Windows.
PIP_LICENSES = "pip-licenses==5.5.0"


@dataclass(frozen=True)
class Part:
    name: str
    license: str
    url: str = ""
    version: str = ""
    text: str = ""
    note: str = ""


@dataclass(frozen=True)
class Hand:
    name: str
    license: str
    url: str
    file: str  # the full text, under legal/licenses/
    note: str
    package: str = ""  # its Python package, once Apply depends on it
    system: str = ""  # the one sys.platform whose app holds it; "" for every OS's


# A package that ships no license file: pip-licenses' name, lowercased, to its text under legal/licenses/ (the
# shipped version's, from its project), and the license's name when the package's metadata says another.
FILLS = {
    "velopack": ("velopack-LICENSE.txt", "MIT"),  # its wheel ships only an SBOM: LICENSE from its 1.2.161 tag
    # LICENSE.txt from its repository, unchanged since the day 0.1.0 was released; PyPI's metadata says MIT.
    "proxy_tools": ("proxy_tools-LICENSE.txt", "BSD (its LICENSE.txt; PyPI's metadata says MIT)"),
    # Mac only. Three of pyobjc 13.0's wheels ship no license file (the first Mac release build under the strict
    # check failed on them, 2026-12-25); every pyobjc package has the same License.txt, from its v13.0 tag.
    "pyobjc-core": ("pyobjc-LICENSE.txt", "MIT"),
    "pyobjc-framework-security": ("pyobjc-LICENSE.txt", "MIT"),
    "pyobjc-framework-uniformtypeidentifiers": ("pyobjc-LICENSE.txt", "MIT"),
}


BY_HAND = (
    Hand("pywebview", "BSD-3-Clause (Copyright (c) 2014-2017, Roman Sirokov)",
         "https://github.com/r0x0r/pywebview", "pywebview-LICENSE.txt",
         "The app's window (W5). pip-licenses lists it once pyproject.toml names it.", package="pywebview"),
    Hand("Sparkle", "MIT, with notices for the code it includes: bsdiff and bspatch (BSD), sais-lite (MIT), "
         "Ed25519 (zlib) and SUSignatureVerifier (BSD)", "https://github.com/sparkle-project/Sparkle",
         "Sparkle-LICENSE.txt",
         "The app's updater (W8): a macOS framework, not a Python package. Copy LICENSE from the Sparkle "
         "release the build uses.", system="darwin"),
    Hand("Nuitka runtime", "AGPL-3.0, with the Nuitka runtime exception: the compiled app is not bound by the "
         "AGPL", "https://nuitka.net/", "Nuitka-LICENSE-RUNTIME.txt",
         "Nuitka compiles the app (W8) and puts its runtime code in it. Copy LICENSE-RUNTIME from the Nuitka "
         "release the build uses."),
    Hand("Latin Modern Roman fonts", "GUST Font License (c) 2003-2009 B. Jackowski and J. M. Nowacki (GUST)",
         "http://www.gust.org.pl/fonts/licenses/GUST-FONT-LICENSE.txt", "GUST-FONT-LICENSE.txt",
         "The cover letters' font (src/apply/fonts/README.md)."),
    # The student page (window/, built into src/apply/student_page/index.html) carries these inside it.
    Hand("Inter", "SIL Open Font License 1.1 (c) 2016 The Inter Project Authors", "https://github.com/rsms/inter",
         "Inter-LICENSE.txt", "The student page's font (its Latin subset). Copy LICENSE from "
         "window/node_modules/@fontsource-variable/inter."),
    Hand("Plus Jakarta Sans", "SIL Open Font License 1.1 (c) 2020 The Plus Jakarta Sans Project Authors",
         "https://github.com/tokotype/PlusJakartaSans", "PlusJakartaSans-LICENSE.txt",
         "The connect screen's heading (its Latin subset, KAN-934). Copy LICENSE from "
         "window/node_modules/@fontsource-variable/plus-jakarta-sans."),
    Hand("Figtree", "SIL Open Font License 1.1 (c) 2022 The Figtree Project Authors",
         "https://github.com/erikdkennedy/figtree", "Figtree-LICENSE.txt",
         "The top bar's product name, the face WorkIt's wordmark is drawn in (its Latin subset). Copy LICENSE from "
         "window/node_modules/@fontsource-variable/figtree."),
    Hand("React", "MIT (c) Meta Platforms, Inc. and affiliates", "https://react.dev/", "React-LICENSE.txt",
         "The student page: react, react-dom, scheduler and use-sync-external-store (Base UI's). Copy LICENSE from "
         "window/node_modules/react."),
    Hand("Phosphor Icons", "MIT (c) 2020 Phosphor Icons", "https://phosphoricons.com/", "Phosphor-LICENSE.txt",
         "The student page's icons. Copy LICENSE from window/node_modules/@phosphor-icons/react."),
    Hand("Tailwind CSS", "MIT (c) Tailwind Labs, Inc.", "https://tailwindcss.com/", "Tailwind-LICENSE.txt",
         "The student page's base styles. Copy LICENSE from window/node_modules/tailwindcss."),
    # The UI the student page shares with the website (frontend/src/shared-ui, KAN-944) brings these with it.
    Hand("clsx", "MIT (c) Luke Edwards", "https://github.com/lukeed/clsx", "clsx-LICENSE.txt",
         "The shared UI's class helper (cn.ts). Copy license from window/node_modules/clsx."),
    Hand("tailwind-merge", "MIT (c) 2021 Dany Castillo", "https://github.com/dcastil/tailwind-merge",
         "tailwind-merge-LICENSE.txt",
         "The shared UI's class helper (cn.ts). Copy LICENSE.md from window/node_modules/tailwind-merge."),
    Hand("Base UI", "MIT (c) 2019 Material-UI SAS", "https://base-ui.com/", "BaseUI-LICENSE.txt",
         "The shared UI's controls (@base-ui/react and @base-ui/utils). Copy LICENSE from "
         "window/node_modules/@base-ui/react."),
    Hand("Floating UI", "MIT (c) 2021-present Floating UI contributors", "https://floating-ui.com/",
         "FloatingUI-LICENSE.txt",
         "Base UI's placement of menus and tooltips (@floating-ui/core, dom, react-dom and utils). Copy LICENSE from "
         "window/node_modules/@floating-ui/dom."),
    Hand("Reselect", "MIT (c) 2015-2018 Reselect Contributors", "https://github.com/reduxjs/reselect",
         "reselect-LICENSE.txt", "Used by Base UI. Copy LICENSE from window/node_modules/reselect."),
    Hand("class-variance-authority", "Apache-2.0 (c) Joe Bell", "https://github.com/joe-bell/cva",
         "class-variance-authority-LICENSE.txt",
         "The shared UI's Button and chip variants. Copy LICENSE from window/node_modules/class-variance-authority."),
    Hand("date-fns", "MIT (c) 2021 Sasha Koss and Lesha Koss", "https://github.com/date-fns/date-fns",
         "date-fns-LICENSE.txt",
         "The shared top bar's bell: each notification's age (\"5 minutes ago\"). Copy LICENSE.md from "
         "window/node_modules/date-fns."),
    Hand("tw-animate-css", "MIT (c) 2025 Wombosvideo", "https://github.com/Wombosvideo/tw-animate-css",
         "tw-animate-css-LICENSE.txt",
         "The shared UI's enter and leave animations, in the page's styles. Copy LICENSE from "
         "window/node_modules/tw-animate-css."),
    Hand("shadcn/ui", "MIT (c) 2023 shadcn", "https://ui.shadcn.com/", "shadcn-LICENSE.txt",
         "The shared UI's shadcn parts and their variants (shadcn/tailwind.css), in the page. Copy LICENSE.md from "
         "window/node_modules/shadcn."),
)


def by_hand(listed: set[str], licenses: Path = LICENSES, system: str = sys.platform) -> tuple[list[Part], list[str]]:
    """The hand entries pip-licenses doesn't list, in `system`'s app, and the license files they still lack."""
    parts, missing = [], []
    for hand in BY_HAND:
        if (hand.package and hand.package.lower() in listed) or (hand.system and hand.system != system):
            continue
        path = licenses / hand.file
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        if not text:
            missing.append(f"legal/licenses/{hand.file}")
        parts.append(Part(hand.name, hand.license, hand.url, text=text or f"LICENSE TEXT MISSING: add "
                          f"legal/licenses/{hand.file}.", note=hand.note))
    return parts, missing


def packages(rows: list[dict], licenses: Path = LICENSES) -> list[Part]:
    """pip-licenses' JSON rows as parts, without Apply itself; a package that ships no license file takes FILLS'."""
    parts = []
    for row in sorted(rows, key=lambda r: r["Name"].lower()):
        if row["Name"].lower() == "apply":
            continue
        text = "\n\n".join(t for t in (row.get("LicenseText"), row.get("NoticeText")) if t and t != "UNKNOWN")
        license = row["License"]
        if not text and row["Name"].lower() in FILLS:
            file, license = FILLS[row["Name"].lower()]
            path = licenses / file
            text = path.read_text(encoding="utf-8") if path.is_file() else ""
        parts.append(Part(row["Name"], license, "" if row.get("URL") == "UNKNOWN" else row.get("URL", ""),
                          row.get("Version", ""), text))
    return parts


def without_text(parts: list[Part]) -> list[str]:
    """The parts with no license text at all, as --strict names them."""
    return [f"{p.name}: no license text (add it to FILLS, with its text in legal/licenses/)"
            for p in parts if not p.text.strip()]


def driver(folder: Path) -> list[Part]:
    """Playwright's driver: Node.js's license, and playwright-core's with the files beside its bundles."""
    core = folder / "package"
    texts = [core / "LICENSE", core / "NOTICE", core / "ThirdPartyNotices.txt", *sorted((core / "lib").rglob("*.LICENSE"))]
    return [
        Part("Node.js (in Playwright's driver)", "MIT, with the licenses of the code Node.js includes",
             "https://nodejs.org/", text=(folder / "LICENSE").read_text(encoding="utf-8")),
        Part("playwright-core (in Playwright's driver)", "Apache-2.0, with the licenses of the code its bundles include",
             "https://github.com/microsoft/playwright",
             text="\n\n".join(f"{THIN}\n{p.relative_to(folder)}\n{THIN}\n{p.read_text(encoding="utf-8")}" for p in texts if p.is_file())),
    ]


def render(parts: list[Part], made: date) -> str:
    head = [
        f"{APP_NAME}: third-party notices",
        "",
        f"{APP_NAME} includes the software below. Each part keeps its own license, and its license text",
        "follows. The rest of the app is under the app's own license (EULA.txt). Where a license asks us to say",
        "where its source code is (certifi's MPL-2.0, for one), the link with each part names it.",
        "",
        f"Made {made.isoformat()} by apply-agent/scripts/third_party_notices.py from apply-agent/uv.lock.",
        "",
        "Contents",
        *(f"  {p.name}{' ' + p.version if p.version else ''}: {p.license}" for p in parts),
    ]
    body = []
    for p in parts:
        body += ["", RULE, f"{p.name}{' ' + p.version if p.version else ''}", f"License: {p.license}"]
        body += [f"Source: {p.url}"] if p.url else []
        body += [p.note] if p.note else []
        body += [THIN, p.text.strip() or "(This package ships no license file: see its link above.)"]
    return "\n".join(head + body) + "\n"


# Run in the new environment: where its Playwright driver and its Python's license are, and its Python's version.
# Python's LICENSE.txt is in its stdlib folder on the Mac, and beside python.exe on Windows (sys.base_prefix).
WHERE = """import json, pathlib, platform, sys, sysconfig, playwright
found = [p for p in (pathlib.Path(sysconfig.get_paths()["stdlib"]), pathlib.Path(sys.base_prefix)) if (p / "LICENSE.txt").is_file()]
print(json.dumps([str(pathlib.Path(playwright.__file__).parent / "driver"),
                  str((found or [pathlib.Path(sys.base_prefix)])[0] / "LICENSE.txt"), platform.python_version()]))"""


def _run(*command: str, cwd: Path = ROOT) -> str:
    return subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def build() -> tuple[str, list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        env, requirements = Path(tmp) / "env", Path(tmp) / "requirements.txt"
        _run("uv", "export", "--frozen", "--no-dev", "--no-hashes", "--no-emit-project", "--quiet",
             "--output-file", str(requirements))
        _run("uv", "venv", "--quiet", str(env))
        python = next(p for p in (env / "bin" / "python", env / "Scripts" / "python.exe") if p.exists())
        _run("uv", "pip", "install", "--quiet", "--python", str(python), "-r", str(requirements))
        rows = json.loads(_run("uvx", PIP_LICENSES, "--python", str(python), "--from=mixed", "--with-urls",
                               "--with-license-file", "--no-license-path", "--with-notice-file", "--format=json"))
        driver_folder, python_license, python_version = json.loads(_run(str(python), "-c", WHERE))
        driver_folder, python_license = Path(driver_folder), Path(python_license)
        listed = {row["Name"].lower() for row in rows}
        hand, missing = by_hand(listed)
        parts = [*packages(rows), *driver(driver_folder),
                 Part("Python", "PSF-2.0, with the licenses of the code Python includes", "https://www.python.org/",
                      python_version, python_license.read_text(encoding="utf-8") if python_license.is_file() else ""),
                 *hand]
        # A hand entry with no file says so in its text, and is named once, by its file.
        return render(parts, datetime.now(UTC).date()), missing + without_text([p for p in parts if p not in hand])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "THIRD-PARTY-NOTICES.txt")
    parser.add_argument("--strict", action="store_true", help="fail while any part has no license text")
    args = parser.parse_args(argv)
    text, missing = build()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"wrote {args.out}")
    for path in missing:
        print(f"missing license text: {path}", file=sys.stderr)
    return 1 if args.strict and missing else 0


if __name__ == "__main__":
    sys.exit(main())
