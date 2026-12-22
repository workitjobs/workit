# WorkIt Auto Apply on NixOS (KAN-1101, docs/linux_desktop.md): WorkIt's own Linux tarball, patched to run from the Nix
# store. ../pin_release.py writes release.json. Until the first release its version is 0, and the download fails.
{
  lib,
  stdenv,
  fetchurl,
  autoPatchelfHook,
  makeBinaryWrapper,
  wrapGAppsHook3,
  gobject-introspection,
  cairo,
  coreutils,
  glib,
  glib-networking,
  google-chrome,
  gsettings-desktop-schemas,
  gtk3,
  libffi,
  libnotify,
  nodejs,
  systemd,
  webkitgtk_4_1,
  wl-clipboard,
  xdg-utils,
  zlib,
  release ? lib.importJSON ./release.json,
}:

stdenv.mkDerivation {
  pname = "workit-auto-apply";
  inherit (release) version;
  src = fetchurl {
    url = "https://downloads.workitjobs.ai/linux/workit-auto-apply-${release.version}-linux-x86_64.tar.gz";
    inherit (release) sha256;
  };

  nativeBuildInputs = [
    autoPatchelfHook
    gobject-introspection # its hook collects GI_TYPELIB_PATH from the inputs below
    makeBinaryWrapper
    wrapGAppsHook3 # collects the GSettings schemas, the typelibs and glib-networking (TLS) for the wrapper
  ];
  buildInputs = [
    cairo
    glib
    glib-networking
    gobject-introspection # libgirepository-1.0, which the bundled PyGObject links
    gsettings-desktop-schemas
    gtk3
    libffi
    stdenv.cc.cc.lib
    webkitgtk_4_1
    zlib
  ];

  dontConfigure = true;
  dontBuild = true;
  dontStrip = true; # a compiled Python program: ship the bytes WorkIt built
  dontWrapGApps = true; # wrapped by hand in postFixup

  installPhase = ''
    runHook preInstall
    mkdir -p $out/opt $out/share/licenses
    cp -r . $out/opt/workit-auto-apply
    # Playwright's own Node is replaced by nixpkgs' (PLAYWRIGHT_NODEJS_PATH, below).
    rm -f $out/opt/workit-auto-apply/playwright/driver/node
    mv $out/opt/workit-auto-apply/share/{applications,icons} $out/share/
    ln -s $out/opt/workit-auto-apply/legal $out/share/licenses/workit-auto-apply
    runHook postInstall
  '';

  # The wrapper stands outside the app's folder and the program keeps its name: the app finds its files, its VERSION and
  # the program that a Worker's Chrome starts (/proc/self/exe) beside itself. That relay starts with no wrapper, so
  # the libraries it needs are in the program's own run path, never in LD_LIBRARY_PATH, which Chrome would inherit.
  # PATH gets a suffix: the student's own Chrome, file manager and tools come first.
  # The GTK hook puts this package's own share folder first in XDG_DATA_DIRS. It has the .desktop file and no
  # mimeinfo.cache, so GLib then found no app for the sign-in link, though the profile's folder has both: the window
  # asked for a code to paste (NixOS, 2026-12-22). The profile's folder is the one that counts.
  postFixup = ''
    wrapper=()
    while ((''${#gappsWrapperArgs[@]})); do
      if [ "''${gappsWrapperArgs[*]:0:4}" = "--prefix XDG_DATA_DIRS : $out/share" ]; then
        gappsWrapperArgs=("''${gappsWrapperArgs[@]:4}")
      else
        wrapper+=("''${gappsWrapperArgs[0]}")
        gappsWrapperArgs=("''${gappsWrapperArgs[@]:1}")
      fi
    done
    makeWrapper $out/opt/workit-auto-apply/workit-auto-apply $out/bin/workit-auto-apply \
      "''${wrapper[@]}" \
      --set PLAYWRIGHT_NODEJS_PATH ${lib.getExe nodejs} \
      --suffix PATH : ${
        lib.makeBinPath [
          coreutils
          google-chrome
          libnotify
          systemd
          wl-clipboard
          xdg-utils
        ]
      }
  '';

  meta = {
    description = "Fills job applications in your own Chrome, and submits only what you approve";
    homepage = "https://workitjobs.ai";
    license = {
      fullName = "WorkIt End User License Agreement";
      url = "https://github.com/workitjobs/workit/blob/main/apply-agent/legal/EULA.txt";
      free = false;
      redistributable = false;
    };
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
    platforms = [ "x86_64-linux" ];
    mainProgram = "workit-auto-apply";
  };
}
