import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { DISTROS } from "./linux.ts";

const repo = (path: string) =>
  readFileSync(new URL(`../../../../../${path}`, import.meta.url), "utf8");

// Fault: a package, a file or a distro's step is renamed, and the page keeps a command that installs nothing.
test("each install step is the one the packages and their docs name", () => {
  const packaging = [
    "apply-agent/packaging/make_repository.sh",
    "apply-agent/packaging/aur/PKGBUILD",
    "apply-agent/packaging/nfpm.yaml",
  ]
    .map(repo)
    .join("\n");
  const docs = repo("docs/linux_desktop.md").replace(/\s+/g, " ");
  const updates = repo("apply-agent/src/apply/version_check.py");
  const [ubuntu, fedora, arch, nixos] = DISTROS;

  const deb = ubuntu.steps[1].link?.href.split("/").at(-1);
  assert.ok(packaging.includes(`$site/${deb}`));
  assert.ok(ubuntu.steps[2].command?.endsWith(`/${deb}`));
  assert.match(packaging, /^name: workit-auto-apply$/m); // what apt and dnf remove
  for (const step of fedora.steps.slice(1, 3))
    assert.ok(docs.includes(step.command!), step.command);
  assert.match(packaging, /^pkgname=workit-auto-apply-bin$/m);
  assert.ok(updates.includes(arch.steps[0].command!));
  assert.ok(docs.includes(nixos.steps[0].command!.replace("nix profile install", "nix run")));
  assert.ok(docs.includes(nixos.steps[1].command!));
  assert.ok(updates.includes("nix profile upgrade apply-agent"));
});

// Fault: a student installs the app and is not told what to open, or is told a name the launcher doesn't show.
test("each distro's steps end with how to open the app, by its own names", () => {
  const entry = repo("apply-agent/assets/linux/workit-auto-apply.desktop");
  const name = /^Name=(.+)$/m.exec(entry)![1];
  const program = /^Exec=(\S+)/m.exec(entry)![1];
  for (const { name: distro, steps } of DISTROS) {
    const last = steps.at(-1)!;
    assert.ok(last.text.startsWith(`Open ${name} from your app launcher`), distro);
    assert.equal(last.command, program, distro);
  }
});
