# WorkIt Auto Apply in Nixpkgs: notes for a later PR (KAN-1101)

**Status:** notes only. Nothing is opened. A Nixpkgs PR needs its own explicit
approval and the answers below. Until then students use the flake in this repo
(`../../docs/linux_desktop.md`, L15).

## What the PR would hold

- `pkgs/by-name/wo/workit-auto-apply/package.nix`, from
  `packaging/nix/package.nix`, with `version` and `hash` written in it in place
  of `release.json`, a `passthru.updateScript`, and a maintainer who is in
  Nixpkgs' maintainer list.
- No module at first: `environment.systemPackages` is enough on NixOS.
- `sourceProvenance` stays `binaryNativeCode`. Reviewers prefer a source build
  and will ask why this is none: `LICENSE` allows none.
- The license stays unfree and not redistributable. So Nixpkgs' Hydra builds
  and caches no copy: each student's computer downloads the tarball from
  WorkIt, and a student must allow unfree packages. `google-chrome` is unfree too.

## Questions for the team, before any PR

1. **May a package manager patch the app?** The EULA's section 2a forbids
   changing the app, "except to install it as section 1 allows".
   `autoPatchelfHook` changes the programs' interpreter and library paths, and
   the package drops Playwright's Node. The flake does the same, so this comes
   before the flake's first release too.
2. **May students fetch the flake from this repo?** `nix run github:...`
   downloads the whole source, and `LICENSE` lets only the team copy it. Either
   allow it for installing the app, or keep the recipe in a small public repo.
3. **What license does the recipe have?** Nixpkgs is MIT, and the AUR asks for a
   license on its package files. `LICENSE` covers `packaging/` as well today.
4. **Does the EULA cover Linux?** It names "WorkIt for Mac" and the macOS
   Keychain, and says the app installs its own updates.
5. **Do old tarballs stay up?** A pinned Nixpkgs or flake asks for its own
   version's file for years. A deleted tarball breaks those installs.
