#!/usr/bin/env bash
# Start the built Linux app on a virtual screen, and fail unless its window opens and stays (KAN-1097).
#     smoke.sh <tarball> <screenshot.png>
# Run by build-app-linux.yml in a clean container of each distro. It needs Xvfb, xdotool, xprop, ImageMagick and
# dbus-run-session, and no desktop, keyring or sign-in: it shows only that the program loads the distro's own GTK and
# WebKitGTK. A desktop's checks are the test matrix's (docs/linux_desktop.md).
set -euo pipefail

tarball=$(realpath "$1")
picture=$(realpath -m "$2")
work=$(mktemp -d)
export HOME="$work/home" DISPLAY=:99
mkdir -p "$HOME" "$work/opt"
unset WAYLAND_DISPLAY
tar -xzf "$tarball" -C "$work/opt"
# As a package installs it: started through a link, from another folder.
ln -s "$work/opt/workit-auto-apply/workit-auto-apply" "$work/workit-auto-apply"
cd /

Xvfb "$DISPLAY" -screen 0 1400x900x24 -nolisten tcp > "$work/xvfb.log" 2>&1 &
screen=$!
app=""
trap 'kill ${app:+"$app"} "$screen" 2> /dev/null || true' EXIT
sleep 2
dbus-run-session -- "$work/workit-auto-apply" > "$work/app.log" 2>&1 &
app=$!

window=""
for _ in $(seq 60); do
  kill -0 "$app" 2> /dev/null || break
  window=$(xdotool search --onlyvisible --name '^WorkIt' 2> /dev/null | head -1 || true)
  [ -n "$window" ] && break
  sleep 1
done
sleep 10  # the page loads, and a web process that can't start takes the window down
import -window root "$picture" || true
# What the app hands the programs it starts (WebKitGTK's own here; Chrome, notify-send and xdg-open the same way): a
# library path of the app's would make them load its libraries.
echo "--- added to the environment of the programs it starts:"
child=$(pgrep -f WebKitWebProcess | head -1 || true)
if [ -n "$child" ]; then
  tr '\0' '\n' < "/proc/$child/environ" | sort > "$work/child.env"
  env | sort | comm -13 - "$work/child.env"
  if grep -E '^(LD_|PYTHON)' "$work/child.env"; then
    echo "::error::The app's own library or Python settings reach the programs it starts."
    exit 1
  fi
fi
echo "--- the app printed:"
cat "$work/app.log"
if [ -z "$window" ]; then
  echo "::error::The app opened no window."
  exit 1
fi
if ! kill -0 "$app" 2> /dev/null; then
  echo "::error::The app opened its window, then stopped."
  exit 1
fi
if [ "$(import -window "$window" -format %k info:)" -lt 20 ]; then
  echo "::error::The window is blank: WebKitGTK drew no page."
  exit 1
fi
if ! xprop -id "$window" WM_CLASS | grep -q '"workit-auto-apply"'; then  # the .desktop file's StartupWMClass
  echo "::error::The window isn't under the app's own id: $(xprop -id "$window" WM_CLASS)"
  exit 1
fi
echo "The window opened, drew its page and stayed: $(xdotool getwindowname "$window")"
