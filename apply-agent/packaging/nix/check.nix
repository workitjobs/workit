# The package on a stand-in of the tarball: `nix flake check` proves the patching and the wrapper with no release and no
# build of the app. The stand-in is linked for an ordinary distro, as the real program is.
{
  lib,
  runCommand,
  runCommandCC,
  desktop-file-utils,
  glib,
  gobject-introspection,
  patchelf,
  pkg-config,
  workit-auto-apply,
}:
let
  version = "0.0.1";
  tarball =
    runCommandCC "workit-auto-apply-${version}-linux-x86_64.tar.gz"
      {
        nativeBuildInputs = [
          patchelf
          pkg-config
        ];
        buildInputs = [
          glib
          gobject-introspection
        ];
      }
      ''
        app=workit-auto-apply
        mkdir -p $app/legal $app/share/applications $app/share/icons/hicolor/512x512/apps $app/playwright/driver
        $CC ${./stand-in.c} -o $app/$app $(pkg-config --cflags --libs gobject-introspection-1.0 gio-2.0)
        patchelf --set-interpreter /lib64/ld-linux-x86-64.so.2 --remove-rpath $app/$app
        echo ${version} > $app/VERSION
        touch $app/legal/EULA.txt $app/share/icons/hicolor/512x512/apps/$app.png
        cp $app/$app $app/playwright/driver/node
        printf '%s\n' '[Desktop Entry]' Type=Application Name=WorkIt 'Exec=workit-auto-apply %u' \
          'MimeType=x-scheme-handler/workit-auto-apply;' > $app/share/applications/$app.desktop
        tar -czf $out $app
      '';
  app = workit-auto-apply.overrideAttrs {
    inherit version;
    src = tarball;
  };
in
runCommand "workit-auto-apply-check" { nativeBuildInputs = [ desktop-file-utils ]; } ''
  program=${app}/opt/workit-auto-apply/workit-auto-apply

  mkdir own && printf '#!/bin/sh\n' > own/google-chrome && chmod +x own/google-chrome
  PATH=$PWD/own:$PATH ${lib.getExe app} workit-auto-apply://link > said
  cat said
  grep -Fx "program $program" said
  grep -Fx "argument workit-auto-apply://link" said
  grep -Fx "google-chrome $PWD/own/google-chrome" said # the student's own comes first
  env -i ${lib.getExe app} | grep -F "google-chrome ${builtins.storeDir}/" # and nixpkgs' when they have none

  # GLib finds the sign-in link's app in the profile's folder, not in the package's own, which has no mimeinfo.cache.
  grep -F XDG_DATA_DIRS ${lib.getExe app}
  if grep -F "${app}/share" ${lib.getExe app}; then exit 1; fi

  # A plain Worker's Chrome starts the program itself, with no wrapper, as the relay.
  env -i $program --worker-host | grep -Fx "program $program"

  [ "$(cat ${app}/opt/workit-auto-apply/VERSION)" = ${version} ]
  [ ! -e ${app}/opt/workit-auto-apply/playwright/driver/node ]
  [ -f ${app}/share/icons/hicolor/512x512/apps/workit-auto-apply.png ]
  cp -rL --no-preserve=mode ${app}/share/applications . && update-desktop-database applications
  grep -Fx "x-scheme-handler/workit-auto-apply=workit-auto-apply.desktop;" applications/mimeinfo.cache
  touch $out
''
