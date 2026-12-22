{
  # Apply's developer shell on NixOS (KAN-1091, docs/linux_desktop.md).
  # `nix develop` from apply-agent/, then `uv run apply ...` as on any distro.
  # packaging/nix adds the app itself: its package, modules and check (KAN-1101).
  description = "WorkIt Auto Apply (Apply): the app and its developer shell";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux"; # the only Linux the port supports (docs/linux_desktop.md)
      pkgs = import nixpkgs {
        inherit system;
        # Google Chrome is unfree. Workers run in the student's own Chrome, so developers test on it too.
        config.allowUnfreePredicate = pkg: (nixpkgs.lib.getName pkg) == "google-chrome";
      };
      python = pkgs.python312; # .python-version
    in nixpkgs.lib.recursiveUpdate (import ./packaging/nix { inherit nixpkgs; }) {
      devShells.${system}.default = pkgs.mkShell {
        packages = [
          python
          pkgs.uv
          pkgs.nodejs # runs Playwright's driver: its bundled Node can't run on NixOS without nix-ld
          pkgs.google-chrome # google-chrome-stable on the PATH, where chrome_finder looks

          # PyGObject builds from source in uv's venv, as on every distro (README.md, On Linux), so the shell gives its headers.
          pkgs.pkg-config
          pkgs.ninja # meson-python builds pycairo and PyGObject with it, and the ninja it gets from PyPI can't run on NixOS without nix-ld
          pkgs.gobject-introspection
          pkgs.cairo

          # What pywebview's GTK backend loads at run time.
          pkgs.gtk3
          pkgs.webkitgtk_4_1
          pkgs.glib-networking # TLS for WebKitGTK: without it every https page fails to load
          pkgs.gsettings-desktop-schemas
        ];

        # uv uses the shell's Python and downloads none: uv's own Python builds are linked for other distros.
        UV_PYTHON = "${python}/bin/python3";
        UV_PYTHON_DOWNLOADS = "never";
        # Playwright's Python package starts its driver with this Node in place of the one in its wheel.
        PLAYWRIGHT_NODEJS_PATH = "${pkgs.nodejs}/bin/node";
        # PyPI's manylinux wheels (greenlet, under Playwright) link libraries that NixOS keeps out of /usr/lib.
        LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [ pkgs.stdenv.cc.cc.lib pkgs.zlib ];

        shellHook = ''
          export GIO_EXTRA_MODULES="${pkgs.glib-networking}/lib/gio/modules''${GIO_EXTRA_MODULES:+:$GIO_EXTRA_MODULES}"
          export XDG_DATA_DIRS="${pkgs.gsettings-desktop-schemas}/share/gsettings-schemas/${pkgs.gsettings-desktop-schemas.name}:${pkgs.gtk3}/share/gsettings-schemas/${pkgs.gtk3.name}''${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}"
        '';
      };
    };
}
