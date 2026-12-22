#!/bin/sh
# Adds WorkIt to your apps menu from the folder this script is in, and lets your browser hand it WorkIt's sign-in link.
#     ./add-to-menu.sh             run it again if you move the folder
#     ./add-to-menu.sh --remove    takes both away
# It changes only your own account. The .deb, .rpm, AUR and Nix packages do this themselves: don't run it with one.
set -eu

app=workit-auto-apply
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
data=${XDG_DATA_HOME:-$HOME/.local/share}
entry=$data/applications/$app.desktop
icon=$data/icons/hicolor/512x512/apps/$app.png

if [ "$(id -u)" -eq 0 ]; then
  echo "Run this as yourself, not as root." >&2
  exit 1
fi
if [ "${1:-}" = --remove ]; then
  rm -f -- "$entry" "$icon"
else
  case $here in
    *[\"\`\$\\%\&\|]* | *"
"*)
      echo "Move the folder to a path with none of these characters, then run this again: \" \` \$ \\ % & |" >&2
      exit 1 ;;
  esac
  mkdir -p -- "$(dirname -- "$entry")" "$(dirname -- "$icon")"
  cp -- "$here/share/icons/hicolor/512x512/apps/$app.png" "$icon"
  sed "s|^Exec=$app |Exec=\"$here/$app\" |" "$here/share/applications/$app.desktop" > "$entry"
fi
if command -v update-desktop-database > /dev/null; then
  update-desktop-database "$(dirname -- "$entry")"
else
  echo "Install desktop-file-utils and run this again if your browser doesn't open WorkIt's sign-in link." >&2
fi
