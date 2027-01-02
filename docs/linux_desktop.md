# WorkIt Auto Apply on Linux

**Status:** built, not published. Section 4 says what passed on each distro,
and what nobody has checked yet. This file takes the Linux port (KAN-860) one
problem at a time, in the shape of `windows_desktop.md`, shorter. Paths
without a folder are under `apply-agent/src/apply/`.

## 1. Decisions

- **Distros:** Ubuntu 22.04 and 24.04, Fedora, Arch Linux, NixOS. x86_64
  only.
- **Desktops:** two desktop environments, GNOME and KDE Plasma, and two
  window managers, Hyprland and Sway. All on Wayland. X11 only for GNOME
  on Ubuntu, Ubuntu's Xorg fallback (Fedora 43 has no GNOME X11). Other
  desktops are best effort; X11 outside GNOME is not supported.
- **Build:** Nuitka, as on the Mac, as a standalone folder built on
  Ubuntu 22.04 (the oldest glibc), and a tarball of it. Every package
  wraps that folder. Nuitka does not bundle WebKitGTK: PyGObject loads it
  at run time, so the system supplies it.
- **Packages:** a `.deb` and an `.rpm` with WorkIt's own signed
  repositories on R2, the AUR package `workit-auto-apply-bin`, and a Nix
  flake. Updates come through the package manager (KAN-1102 adds a
  version check). Other distros get the tarball, best effort.
- **Out:** Flatpak and Snap (their sandboxes block starting the student's
  Chrome and writing native messaging hosts, as D17 says of the App
  Store). AppImage, for now: it must bundle WebKitGTK and bring its own
  updater and desktop integration. Start it when students on uncovered
  distros ask.

### The test matrix

Five release rows. CI builds in containers with no desktop; these run on
desktop VMs or real computers.

| Distro | Desktop | Package |
|---|---|---|
| Ubuntu 24.04 | GNOME, Wayland | `.deb` |
| Ubuntu 24.04 | GNOME, Xorg | `.deb` |
| Fedora 45 | KDE Plasma, Wayland | `.rpm` |
| Arch Linux | Hyprland, Wayland | AUR |
| NixOS | Sway, Wayland | Nix flake |

**These five are not yet confirmed.** The ticket has eight rows: also
Ubuntu 22.04 on GNOME Wayland and X11, and Fedora on GNOME. Here Ubuntu 22.04
is only the build's base (the oldest glibc) and a smoke test, and nobody
tests Fedora's GNOME.

Each configuration checks: install, launch, Chrome found, the native
messaging host, a run to a held form, an update, an uninstall.

## 2. The problems

Each one: what breaks, the fix, the test, the ticket.

### L1. The window (KAN-1092)

- **Breaks:** pywebview's GTK backend needs PyGObject and WebKitGTK 4.1,
  which `pyproject.toml` doesn't list. The Mac-only calls in
  `app_window.py` (`notify`, `badge`, `look_like_the_app`,
  `bring_forward`, `steady_windows`) return early off the Mac, so they
  break nothing but do nothing.
- **Fix:** PyGObject as a Linux-only dependency; the system libraries in
  KAN-1091's list. The desktop's own title bar (`title_bar.join` is the
  Mac's only). Hyprland and Sway draw none and tile the window.
- **Test:** the window shows sign-in in every configuration, tiled as the
  only window with a bar visible, in full screen, and at a half and a
  third of a screen (640 and 425 px on Sway; Chrome opens beside the setup).
  There its right side was cut off, the setup's Copy and Start applying with
  it, for the window asked for 900 px at least: on Linux it asks for 320
  (`linux_window.smallest_width`, KAN-860), and the page works from there
  (`apply-agent/docs/apply-window.md`, "A narrow window"). Not yet checked
  on a desktop.
- **Built** (`linux_window.py`): GTK by name, never Qt; the program's name
  `workit-auto-apply`, for Wayland's app_id, X11's WM_CLASS and the
  `.desktop` file; one line that names the fix where the system lacks a
  library; the close question, where Escape now keeps the forms; and `kill`
  and Ctrl-C, which PyGObject's loop swallowed. How to run and read the
  window: `apply-agent/docs/apply-window.md`, "On Linux".
- **Checked in a headless Sway with software drawing, no guest**
  (2026-12-22, WebKitGTK 2.54.3): sign-in and the student page drawn, tiled
  under a bar and in full screen at 1280 by 800; the app_id and WM_CLASS; a
  route through the bridge; a copy, as Copy password makes it, read back
  with `wl-paste`; the page's own Inter font; the close question; `kill`,
  also while it asks; `apply window state`.
- **Failed on Ubuntu 24.04 and Fedora KDE, fixed (2026-12-22):** the
  window opened with no Jobs, no Settings and no account menu. On GTK,
  pywebview makes `window.pywebview.api` empty in one script and fills it
  in a second one, and the page had looked between the two. The page now
  waits for `pywebviewready` while the `api` is empty.
- **More found on the guests, fixed (2026-12-22):**
  - The mouse wheel did not scroll the page. `overscroll-behavior-y: none`
    on `html` (`shared-ui/base.css`, for the Mac's bounce) stops the wheel
    in WebKitGTK 2.52 and 2.54. The window sets it back to `auto` on Linux
    (`window/src/main.tsx`). The same rule on `body` or on a box is fine.
  - The menu entry pressed again opened a second whole app on the same
    data folder. The app now holds `app.lock`, and a second start brings
    the open window forward and ends (`app_window.only_one`).
  - The window was taller than a 1280 by 800 screen's free area on KDE
    Plasma (`linux_window.height`).
- **Those three pass as packaged** (section 4). The desktop decides what a
  second start shows. From the desktop's own menu, GNOME and KDE Plasma bring
  the open window to the front. Hyprland and Sway mark it urgent. From a
  terminal, GNOME shows a notice and Sway shows nothing.
- **Not yet checked:** a real GPU's drawing. On the guests' virtual 3D card
  some company logos drew as noise, and well with software drawing.
  `WEBKIT_DISABLE_DMABUF_RENDERER` stays unset till a computer shows a blank
  window (section 3).

### L2. Sign-in and the Secret Service (KAN-1093)

**Built, and checked in guests** (section 4): the contract test with GNOME's
keyring and with KDE's wallet on all five rows, and the no-keyring page on Sway.

- **Broke:** `keyring` reaches the Secret Service through SecretStorage.
  GNOME and KDE Plasma start one at login; Hyprland and Sway don't. And
  where one runs but was never unlocked, the first use opens a prompt and
  waits for the answer (seen on Sway in KAN-1091's test).
- **Fix:** the key goes only in the Secret Service
  (`keychain.LinuxKeyring`), never in plain text and never in another
  backend `keyring` picked. The window opens the keyring in a thread before
  it reads or saves a sign-in, and shows one page while the prompt waits,
  or when no keyring runs or it stays locked, with the fix and Try Again
  (`apply-agent/docs/sign-in.md`).
- **Test:** `tests/test_keychain_contract.py` with
  `APPLY_TEST_KEYCHAIN=1`, in a guest only; the no-keyring page on Sway; a
  sign-in that survives a restart in every configuration.

**On Hyprland and Sway the student sets up a keyring once.** Pick one:

1. **gnome-keyring.** Install it: `sudo pacman -S gnome-keyring` on Arch,
   `services.gnome.gnome-keyring.enable = true;` on NixOS. Start it with the
   session:
   - Hyprland 0.57 (`~/.config/hypr/hyprland.lua`, the only file it reads):
     `hl.on("hyprland.start", function() hl.exec_cmd("...") end)`, once with
     `dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP`
     and once with `gnome-keyring-daemon --start --components=secrets`. An
     older Hyprland (`hyprland.conf`): each command after `exec-once =`.
   - Sway (`config`): the same two commands, each after `exec`.

   The first line lets the keyring's prompt open on the desktop. Log out and
   in. The first Connect in Browser asks for a new keyring password. Don't
   leave it empty: gnome-keyring then keeps its file unencrypted. A login
   that doesn't unlock the keyring (no PAM rule) asks for the password once
   a session.
2. **KeePassXC.** In Settings, Secret Service Integration, turn it on. In the
   database's settings, Secret Service Integration, choose the group it
   shares. Keep KeePassXC running and its database unlocked while the app is
   open. Turn off any other Secret Service first: only one can run.

### L3. The `workit-auto-apply://` link (KAN-1093)

**Built (the `.desktop` file by KAN-1097), and checked as packaged on
all five rows.** On NixOS the link failed as first packaged (L15).

- **Broke:** `sign_in_link.ready()` returned True in any built app, but
  `listen` took only the Mac's Apple event. A Linux build would wait for
  a link that never comes.
- **Fix:** the package's `.desktop` file claims the scheme
  (`MimeType=x-scheme-handler/workit-auto-apply;`,
  `Exec=workit-auto-apply %u`). The link starts a second process with the
  link as its one argument, which writes it to `sign_in_link.INBOX`
  (`sign-in-link` in the data folder, 0600, by a rename) and exits before
  any window, keychain or network work; the open window takes it within a
  second. A link with no window open signs nothing in, and the next launch
  forgets it. `ready()` asks the desktop (GLib) whether any app claims the
  scheme, so a tarball with no `.desktop` file installed asks for the code
  instead, which WorkIt shows only to its admins: a student needs the
  `.desktop` file. A Developer checkout keeps paste.
- **Test:** a browser sign-in returns to the open window in every
  configuration, from Ubuntu's Firefox snap too; on Hyprland and Sway,
  `xdg-open` finds the `.desktop` file.

### L4. Chrome (KAN-1094): built, checked in guests with saved forms

- **What broke:** no CDP Worker started on NixOS. Playwright's channel
  "chrome" looks only at `/opt/google/chrome/chrome`. On Linux
  `WorkerBrowsers.launch_options` now names the Chrome finder's binary.
- **Names on the PATH:** Google's `.deb` and `.rpm` and nixpkgs have
  `google-chrome` and `google-chrome-stable`; the AUR has only the second.
  `chrome_finder.places` looks for both. Each is a script that ends in
  `exec`, so the PID Apply starts is Chrome's own and the one in
  `SingletonLock`.
- **Wayland or X11:** Chrome picks, and Apply passes no flag for it. Each
  plain Worker's log (`plain-<k>.log`) says which one ran, as do
  `apply plain ping` and the last lines of `apply plain seed`.
- **Measured (2026-12-22, nixpkgs' Google Chrome 159, a private Xvfb and a
  private headless Sway, not a guest):** a CDP Worker filled a saved
  Greenhouse form, headless and with a window, on X11 and on Wayland.
- **Checked in guests (2026-12-22, from a checkout):** plain Workers on all
  five rows, with Google's `.deb` and `.rpm`, the AUR's package and nixpkgs'.
  Chrome ran on Wayland on the four Wayland rows and on X11 on Xorg.
- **Still open:** a real posting.

### L5. A plain Worker with no window (KAN-1094): built, checked in guests with saved forms

- **What broke:** a Worker started with `--no-startup-window` quits at once
  on Linux, as on Windows (`windows_desktop.md`, P6).
- **Built:** `PlainWorkers.arguments` adds `KEEP_ALIVE` on Linux too.
- **Broke in the built app, fixed (2026-12-22, Fedora KDE and Ubuntu
  24.04):** Apply never found its own Chrome, so the extension's setup
  stopped after 20 s. Chrome on Linux rewrites its command line as one
  string with spaces, psutil cuts it at each space, and the student's data
  folder is `WorkIt Auto Apply`. `host.whole` puts such a path together
  again: read a Chrome's arguments through it. A checkout with no space in
  `APPLY_HOME` never shows this, so test with one.
- **The stop is clean, unlike on Windows:** SIGTERM ends a kept-alive Chrome
  in 0.1 s with exit code 0, and a site's session cookie is there at the
  next start. As on Windows, a Worker whose windows the student closed
  stays up until Apply stops it (seen on Ubuntu 24.04).
- **Measured (as in L4):** a Worker from the seed said hello through its
  native host and filled a saved Lever form, on X11 and on Wayland.
- **Checked in guests (2026-12-22):** the extension's setup ends in the
  packaged app, in its folder with spaces. From a checkout, a Worker filled a
  saved form with nothing read back wrong, on all five rows.
- **Still open:** a held form.

### L6. The host file on NixOS (KAN-1094): built, checked in part

- **What could break:** the host's wrapper names the program's path. A NixOS
  update moves the program to a new store path, and garbage collection
  deletes the old one.
- **Decided: the wrapper names the program that runs now**, its store path,
  and `PlainWorkers.launch` writes it again before each Worker's Chrome
  starts, as it always did. The host is of use only while that Apply runs,
  and garbage collection keeps a running program's path. A link such as
  `/run/current-system/sw/bin/workit-auto-apply` would start the new
  version's relay under the old app. The wrapper's own interpreter is
  `/bin/sh`, which NixOS keeps in place. A checkout names its `.venv`'s
  Python.
- **The Worker extension's copy** (KAN-1101): the store's files are
  read-only, and the copy in the profiles folder kept that, so nothing could
  delete it. `extension.install` now makes the copy the owner's to write.
- **Checked in the guest (2026-12-22):** after `nix flake update` and a
  garbage collection the app starts, signed in, with no new setup. The seed
  holds no host file and no old copy of the extension.
- **Still open:** a Worker fills after them.

### L7. The seed guide's words (KAN-1094): built, checked in guests

- **Built:** Linux words in `plain/seed_setup.WORDS`: "your file manager",
  and in the folder picker Home, Ctrl+L, Ctrl+V, Enter.
- **Home comes first** because GTK's own picker opens on Recent. There it
  takes the pasted path, but Enter does nothing and Open stays off.
- **With no clipboard tool** the guide says which one to install
  (`wl-clipboard` on Wayland, `xclip` on X11) and to type the address and
  the path. Before, it said "on your clipboard" and nothing was there.
- **Measured (as in L4, on X11):** `apply plain seed` ended with "Setup is
  done" in Google Chrome 159, by clicks and these keys in GTK's picker.
- **Checked on Ubuntu 24.04, GNOME on Wayland** (2026-12-22, Google's
  `.deb`, Chrome 159): the seed ended with "Setup is done" by a drag and by
  the keys as printed, in GNOME's portal picker. A folder dropped before the
  page says "Drop to install" opens as a list of files instead, so the
  guide now says to wait for those words. L4's and L5's saved forms passed
  there too.
- **The window's guide** names `chrome://extensions` on Linux, where Chrome
  opens on a new tab, offers the drag only once a file manager opened the
  folder (L10), and goes on to the picker's last button, Select or Open.
- **Checked on Sway and Hyprland too** (2026-12-22): the seed ended by the
  copied path and Load unpacked. In both, "the folder window" was Chrome or
  a terminal, which L10 now stops.
- **Checked on Fedora, KDE Plasma** (2026-12-22): KDE's picker takes the same
  keys. Enter only goes into the folder there, so the click on Open is needed,
  as the guide says.

### L8. Keep awake (KAN-1096)

- **Built; on Ubuntu 24.04 the first version failed.** GNOME 46 locked the
  screen 57 s after the last input while logind's idle lock was held. So a
  run also calls `org.freedesktop.ScreenSaver.Inhibit` on the session bus
  (`linux_desktop.hold_screen`), which GNOME keeps to and KDE Plasma offers
  too. It ends with the run, and with Apply's connection after a crash. As
  built it holds the lock off for a 150 s run on Ubuntu 24.04 (GNOME, on
  Wayland and on Xorg), Fedora 45 (KDE Plasma) and Arch (Hyprland), and
  the screen locks again after the run and after `kill -9`. Screen-off and
  suspend are not proven: the guests turned off neither.
- **Sleep and hypridle:** `awake.command` runs
  `systemd-inhibit --what=idle:sleep --mode=block` around
  `tail --pid=<Apply's PID> -f /dev/null`. The locks go when the run ends,
  and `tail` ends them within about a second when Apply crashes or is
  killed. With no `systemd-inhibit`, or with locks that logind refuses, the
  run goes on and says so on stderr.
- **What the student sets.** The locks are logind's. The desktop's idle
  daemon decides whether to read them:
  - GNOME and KDE Plasma: nothing to set.
  - Hyprland: nothing, unless `~/.config/hypr/hypridle.conf` sets
    `ignore_systemd_inhibit = true` (its default is `false`) or
    `ignore_inhibit` on a listener. Remove that line.
  - Sway: `swayidle` counts the compositor's idle time, which Sway's own
    inhibitors stop and logind's locks don't. So the screen can still lock.
    Add this to Sway's config, which holds while the app's window is open:
    `for_window [app_id="workit-auto-apply"] inhibit_idle open`. It needs
    the window's app id from KAN-1092.
- **Test:** the screen doesn't lock during a long run, in each
  configuration, and does lock again after it.

### L9. Focus and notices (KAN-1096)

- **Built.** `app_window.notify` shows a
  desktop notice for each form that newly waits, while the window is
  behind (`linux_desktop.notice`). It runs `notify-send`, so the packages
  need libnotify's program (`libnotify-bin` on Ubuntu, `libnotify`
  elsewhere). `Gio.Notification` was the other choice: GNOME drops its
  notices when the app's `.desktop` file isn't installed, as in a
  Developer checkout. The Student build leaves out `apply.notify`, and
  neither path uses it.
- **Hyprland and Sway** start no notification daemon by themselves: the
  student needs one, such as `mako`. With none, the run goes on and the
  reason is on stderr. The window still lists what waits.
- **Focus stays the student's.** `focus.keeper` is a `NoKeeper`, and
  `bring_forward` and `dashboard.raise_window` return False. Open in
  Chrome asks through the Worker extension's `windows.focus`, which the
  desktop may show as a notice or a mark on the window. After a captcha or
  a browser sign-in, the student goes back to the window themselves.
- **Window position and size:** nothing depends on them. A Worker's
  `--window-position` and `--window-size` only place it, and the code reads
  the page's real size (`page.VIEWPORT`, `tile.js`). There is no Dock
  badge on Linux.
- **Test:** a held form shows a notice in each configuration, and a Worker
  that a tiling window manager resized still takes a click from its tile.
- **Checked in guests (2026-12-22, from a checkout):** a notice shows on all
  five rows. On Sway a click in the tile of a Worker 427 px wide landed on its
  field. A new Worker's window takes the focus as it starts, on GNOME, Sway
  and Hyprland. **Still open:** the notice of a real held form.

### L10. Small checks (KAN-1096)

- **Clipboard: two paths.** The window's page writes its own (D35: Copy
  password, the Copy icons), with no program needed. The seed guide runs
  before that and writes through `pyperclip` (`seed_setup.Desk.copy`),
  which on Linux needs `wl-copy` (`wl-clipboard`) on Wayland, or `xclip` or
  `xsel` on X11. With none, the guide names the one to install and says to
  type the address and the path instead (L7).
- **Show a folder: built.** `linux_desktop.open_folder` runs
  `xdg-open`, and raises `NoFileManager`, whose words name the folder to
  open by hand, when no file manager does. Without one, `xdg-open` gave the
  folder to a terminal (kitty, on Hyprland) or to Chrome (on Sway), so
  `has_file_manager` first asks that the default app for folders has the
  category `FileManager`. It waits 5 s at most: with no
  desktop environment `xdg-open` stays as long as the file manager.
  The seed guide says those words and goes on; the window's Show in Finder
  prints them.
- **A link in the student's Chrome:** `captcha.to_everyday_chrome` starts
  the Chrome finder's Chrome, never `xdg-open`, which opens the default
  browser, where the extension may not be. Nothing to change.
- **Data folder:** `~/.local/share/WorkIt Auto Apply`, or under
  `$XDG_DATA_HOME` (`home.py`, through platformdirs). Remove All My Data
  deletes the whole folder (the Worker profiles, with the native host
  files inside each one; the seed; `secrets.bin`; open forms) and the
  Secret Service item `WorkIt Auto Apply`. With a locked keyring the item
  stays, opens nothing, and is named in the window till the student quits.
  A request still on its way can make the folder again, with an empty
  lock file: that goes as the app ends. The window keeps no
  web data (pywebview's private mode). Two things stay: the package's own
  files, which the package manager removes, and an empty
  `/tmp/apply-<uid>` when the folder's path is too long for a socket.
  Remove All My Data passed on Ubuntu 24.04, Fedora and Arch as packaged
  (section 4), and with a second app open. The same with a held form is not
  yet checked.
- **Certificate authorities:** the app's Python looks for
  `/etc/ssl/cert.pem`, else for hashed names in `/etc/ssl/certs`. NixOS has
  neither, so every form failed with `CERTIFICATE_VERIFY_FAILED` as Apply
  read its questions (2026-12-22). Sign-in worked, since WorkIt's own calls
  pin their authorities.
  `linux_desktop.trust_the_systems_authorities` names the distro's own file
  in `SSL_CERT_FILE` as the app starts. Not yet checked in a packaged build.
- **Tiles:** `plain/window_capture.mode` is "extension" off the Mac, as on
  Windows: the worker extension takes the pictures, and Chrome must draw the
  Worker's window for one to come. On NixOS with Sway none came in 89 s of
  Watch, and the Record's own picture was empty (2026-12-26). The likely
  cause, not yet proven: Sway sends no frames to a window on another
  workspace, so Chrome draws nothing. Watch now says so after 5 s, and leads
  to Chrome or to the question that waits (`apply-window.md`, the live view).
  A real picture there is still open: it needs a change in the worker
  extension or in where the Worker's window opens.

### L11. The build (KAN-1097)

- **Broke:** `scripts/build_app.py` stops on anything but an Apple
  Silicon Mac, and `updates.start` imported Sparkle's PyObjC in any built
  app.
- **Built:** `apply-agent/scripts/build_linux.py`, which shares the Mac
  build's steps and checks (`apply-agent/CLAUDE.md`, "Building the app"),
  and `.github/workflows/build-app-linux.yml`, which runs it on Ubuntu
  22.04 and starts the tarball in clean containers of Ubuntu 22.04 and
  24.04, Fedora and Arch. `updates.start` runs on the Mac only.
- **What the student's system gives:** GTK 3, WebKitGTK 4.1 and their
  typelibs, `libgirepository-1.0` and `glib-networking`. Each package
  depends on them, and on `notify-send` and `xdg-open` (L9, L10).
  Where one is missing, the built app names only what it needs to run
  (`linux_setup.RUNS`), never a compiler.
- **From the tarball alone**, `add-to-menu.sh` puts the `.desktop` file and
  the icon in the student's own `~/.local/share`. Without it no app claims
  the sign-in link (L3).
- **Checked:** section 4, inside each distro's package. **Unchecked:** a held
  form, and the tarball alone with `add-to-menu.sh`.
- **Not built:** publishing. It needs its own approval.

### L12. Later

- **The website's web view** (`site_view.py`): WKWebView only today.
  WebKitGTK, after W14 (KAN-1103), with the adversarial review.
- **Developer setup (KAN-1091), built:** each distro's packages
  (`linux_setup.py`, the README's "On Linux"), a NixOS dev shell
  (`apply-agent/flake.nix`), and doctor's "Window libraries" and "Secret
  Service" checks, which open no window and no prompt. PyGObject is a
  Linux-only dependency, held under 3.52: later ones need girepository-2.0
  (GLib 2.80), which Ubuntu 22.04 lacks and 24.04 has. 3.50.2 builds on
  girepository-1.0, which all five distros package, and it built and loaded
  WebKitGTK in the dev shell (GLib 2.90). So the app's build links
  `libgirepository-1.0.so.1`, which its packages must depend on. On Ubuntu
  24.04 uv takes the system's Python 3.12, so the list has `python3-dev`:
  without it `uv sync` stopped at pycairo on a clean guest (2026-12-22).
  Checked in guests too (2026-12-22): Fedora's list on a clean system, the
  dev shell on NixOS, and doctor's new checks on all of them. Arch passed on a
  system that already had the packages, so its list is not proven complete.
- **Words (KAN-860), built:** the window says "this computer" and "your
  keyring" on Linux (`window/src/os.ts`, `os_words.py`), and the website's
  sign-in pages say WorkIt for Linux (`frontend/src/lib/app-name.ts`). The
  Mac's words did not change. The legal texts still name only the Mac: their
  words wait for the team.
- **Download for Linux (KAN-860), built and hidden:** the button and the
  steps per distro on `/download` show once `LINUX_LIVE` is true
  (`frontend/src/app/(landing)/download/live.ts`). Turn it on only when the
  packages are published.
- **CI (KAN-860), built:** `apply-nightly.yml` runs Apply's Workers on Ubuntu
  each night, and `nix-flake.yml` checks the flake when its inputs change
  (`.github/CLAUDE.md`).

### L13. The Ubuntu and Fedora packages (KAN-1098, KAN-1099)

- **Built, and checked in guests** (section 4): `apply-agent/packaging/` wraps
  KAN-1097's tarball in a `.deb` and an `.rpm`, installed at
  `/opt/workit-auto-apply`. One file, `nfpm.yaml`, says what each package
  holds and needs. Each adds WorkIt's repository and key. apt uses the key
  for that source only; rpm has one keyring for every package.
  One build and one suite (`stable`) serve every supported Ubuntu.
- **Fedora 45** (released 2026-11-03) installs the first download even when
  rpm doesn't hold its key: dnf only prints that it skipped the OpenPGP check
  (seen in a guest, 2026-12-22). WorkIt's repository does need the key: dnf
  asks to import it before the first update. So a student first runs `sudo rpm
  --import https://downloads.workitjobs.ai/linux/workit-archive-key.asc`,
  then `sudo dnf install
  https://downloads.workitjobs.ai/linux/workit-auto-apply.rpm`. The
  download page says both.
- **Ubuntu:** the app store does not list the app, so a student removes it
  with `sudo apt remove workit-auto-apply`. On 22.04 a double click on the
  `.deb` opens Archive Manager: install it with `sudo apt install`.
- **Checked by CI, once its first run passes:** install, two updates, a
  repository another key signed, removal and a second install, in Ubuntu
  22.04, Ubuntu 24.04 and Fedora 45 containers, around a stand-in app.
- **Missing:** the signing key, the staging bucket, and the approval to
  publish (`secrets.md`, Load the Linux package key).
- **Left behind on removal, on purpose:** the student's data. The native
  messaging host files in their Chrome folder stay too, since a package
  can't know every home folder. rpm keeps WorkIt's public key.
- **Test:** on a desktop, open the downloaded `.deb`, then take a staged
  update from Software Updater. On Fedora KDE, install with the two
  commands above and take the update from Discover.

### L14. The AUR package (KAN-1100)

- **Built:** `apply-agent/packaging/aur/`, the package
  `workit-auto-apply-bin`. It downloads the tarball from
  `https://downloads.workitjobs.ai/linux/`, checks its SHA-256 and puts it
  in `/opt/workit-auto-apply`. `google-chrome` is a dependency, itself
  from the AUR: the app finds no Chromium. The app starts `notify-send` and
  `xdg-open` by name, so `libnotify` and `xdg-utils` are dependencies too;
  a Secret Service and a notification daemon are optional, since GNOME and
  KDE Plasma bring their own, and so is a clipboard tool, which only saves
  typing a path. No `.install` file: pacman's
  own hooks register the `.desktop` file and the icon. An AUR helper (yay,
  paru) updates it; pacman alone doesn't.
- **A release:** `python3 packaging/pin_release.py <tarball>` writes the
  version and checksum into `PKGBUILD` and `.SRCINFO`. A published file
  never changes, so each build needs a new version, unlike the Mac's,
  whose build number grows under one version: the script refuses a second
  checksum for a version. A version holds no `-` (pacman's rule).
- **Not built, on purpose:** the CI step that pushes to the AUR. It waits
  for its own explicit approval, and needs WorkIt's AUR account and its SSH
  key. Until the first release is pinned, the version is 0 and `makepkg`
  stops at the download.
- **Checked on Arch, Hyprland** (section 4): an install and an update with
  paru, from a local copy of the recipe. **Not yet checked:** a helper that
  finds the update in the AUR itself.

### L15. The Nix flake (KAN-1101)

- **Built:** `apply-agent/packaging/nix/`, which `apply-agent/flake.nix`
  imports: the package, a NixOS module and a Home Manager module
  (`programs.workit-auto-apply.enable`), and a check.
- **The tarball, not a source build.** `autoPatchelfHook` patches the
  tarball that every other distro gets. Why: `LICENSE` (2026-12-21) lets
  only the team copy or build the source, while the EULA lets a student
  install the app; one tested artifact serves every distro; a source build
  would repeat `scripts/build_linux.py`'s steps and checks in Nix; and it
  would end if W0 moves Apply to a private repo. The Fill engine changes
  nothing: the app downloads it either way.
- **The system's parts come from nixpkgs:** WebKitGTK, GTK, their typelibs,
  the GSettings schemas, `glib-networking` (without it every https page
  fails), and Node in place of Playwright's. Google Chrome and the desktop
  programs go last on the PATH, so the student's own win.
- **Install:** `nix run "github:workitjobs/workit?dir=apply-agent"` opens
  the app, but no browser finds its sign-in link then: the `.desktop` file
  is in no profile. Use a module, or `nix profile install` and then
  `xdg-mime default workit-auto-apply.desktop
  x-scheme-handler/workit-auto-apply`. On Sway or Hyprland, also turn on a
  Secret Service (`services.gnome.gnome-keyring.enable`).
- **An update:** `pin_release.py` (L14) writes `nix/release.json`. Once that
  is on `main`, `nix flake update` brings the release. The old version's
  `VERSION` file never changes in the store, so an open window can't learn
  there that it was updated (KAN-1102).
- **The host file (L6):** each Worker's start writes it again with the
  running program's store path, before its Chrome starts, and a running
  program's path is never garbage collected.
- **The wrapper leaves the package's own `share` folder out of
  `XDG_DATA_DIRS`.** wrapGAppsHook3 puts it first, it has no
  `mimeinfo.cache`, and GLib then found no app for the sign-in link.
- **Checked:** `nix flake check` on a stand-in program. On a NixOS Sway
  guest (2026-12-22), as committed: a sign-in by the link, the setup, an
  update and a garbage collection. **Not yet checked:** a held form.

### L16. Updates (KAN-1102)

- **Breaks:** Sparkle is the Mac's. The package manager updates a Linux
  app, also while it is open, and nothing told a student that their
  version is old.
- **Built (`version_check.py`):** the app reads WorkIt's newest and
  minimum versions (`GET /apply-app/versions`, two settings). Below the
  newest, the window says so with the distro's own command, from
  `/etc/os-release`. Below the minimum, `Bridge.start` refuses with the
  same message. Start asks for a restart when the `VERSION` file beside
  the program is not the one the app opened with: another text, inode or
  time, or no file. The text alone misses a rebuilt package of the same
  version. In `/nix/store` only the message applies: a path's content
  never changes, but `nix store optimise` can give a file a new inode. No code downloads or replaces a file.
- **WorkIt out of reach, or an answer that can't be read, never stops
  Start.** An answer is kept for one minute.
- **The command is a package's only at `/opt/workit-auto-apply` or in
  `/nix/store`.** Any other folder is the tarball's, which gets words
  with no command: apt can't update it.
- **Test:** `tests/test_version_check.py`. In guests, the restart message
  passed (section 4). The other two messages need the API's two Linux version
  settings, so nobody has seen them there.

## 3. Open questions

- Does WebKitGTK draw on Wayland with every GPU, or does a blank window
  need `WEBKIT_DISABLE_DMABUF_RENDERER=1`?

## 4. Test results

### The packaged app on each distro, 2026-12-22

Clean desktop VMs with Google Chrome 159. The app is CI's build, versions
0.1.0 and 0.1.1, of the commit in the table's last column. Scripts gave all the input, through a virtual keyboard and
tablet: no person did a check by hand. **No run was started and nothing was
submitted.**

| Row | Package | Result | App built from |
|---|---|---|---|
| Ubuntu 24.04.5, GNOME, Wayland | `.deb` | Pass | `2cb4688bc`; a shorter pass on `693b010e9` |
| Ubuntu 24.04.5, GNOME, Xorg | `.deb` | Pass | `ff16ae978` |
| Fedora 45, KDE Plasma 6.8, Wayland | `.rpm` | Pass | `693b010e9` |
| Arch Linux, Hyprland 0.57.2 | AUR | Pass | `693b010e9` |
| NixOS 26.11, Sway 1.12 | flake | Pass | `ff16ae978`, with the flake at `bb3a3e2b4` |
| Smoke test: Ubuntu 22.04.5, GNOME, X11 | `.deb` | Pass | `2cb4688bc` |

- **A pass means:** the install, the sign-in by the link, the extension's
  setup, five starts of five on the Jobs page, the bell and the account menu,
  the mouse wheel, a second start, `secrets.bin` for its owner only, and an
  update from 0.1.0 to 0.1.1 with the app open, still signed in after.
- **Remove All My Data** passed on the five rows, with the keyring locked on
  Ubuntu, and with a second app open on Xorg. It was not run with these
  packages on Ubuntu 22.04.
- **Removing the package** passed on Ubuntu 24.04 with these packages, and on
  Ubuntu 22.04 and Fedora with earlier ones.
- **After an update with the app open**, the window says to open the app
  again (L16), within 10 minutes: on Ubuntu 24.04, Fedora and Arch.
- **The words** say "this computer" and "your keyring" on the same three.
- **One fault, fixed since, its fix not yet checked in a guest:** Application
  Info showed an error till the first Start, on any OS. It read the Question
  types, which only a Start fetches (`answers_tab._offers`).
- **One small fault, open:** after the student cancels the keyring's prompt
  at a save in Job-Site Accounts, a second Save doesn't ask again. They
  unlock the keyring, or open the app again.
- **On Fedora** Discover installs an update at the next restart; `dnf`
  installs it at once.
- **Ubuntu 24.04 on Xorg, from a checkout:** at `0cc68f224` the window, the
  keyring's contract test, a notice, the folder and clipboard checks, the
  extension's setup and a saved form; at `63c7ec584` keep-awake.

**Not checked by anyone yet:**

- A held form, or any run on a real posting, on any row. It needs a posting
  that the ticket's owner approves.
- The messages for a newer version and for one below the minimum (L16): they
  need the API's two Linux version settings.
- Real hardware: a GPU, a touchpad, screen-off and suspend.
- A published repository, and WorkIt's own signing key: the guests used local
  repositories and throwaway keys.

### NixOS + Sway: developer setup (KAN-1091), 2026-12-22

A clean NixOS 26.11 guest (Sway 1.12, Wayland, kernel 6.18, Nix 2.35)
on a KVM host, from a fresh clone.

- **Code from the checkout:** `workitjobs/workit` at `c89273d1c`, cloned
  from GitHub.
- **Code from a local transfer** (the branch was not pushed), each
  checked by SHA-256 in the guest:
  - the branch's work not yet committed, as `git diff --binary HEAD`,
    applied with `git apply --index` (a flake ignores untracked files):
    `apply-agent/flake.nix` and `flake.lock`, and PyGObject in
    `pyproject.toml` and `uv.lock`;
  - the Fill engine submodule at its pin `2813a10`, as a git bundle,
    since `workitjobs/fill-engine` is private.
- **Commands,** from `apply-agent/`: `nix develop`, then `uv sync`, a
  pywebview window, Chrome started with a throwaway profile, a Secret
  Service store, read and delete through `keyring`, `uv run apply
  doctor` and `uv run apply app`.

| Check | Result |
|---|---|
| `nix develop` | Pass |
| `uv sync` | Pass, once the shell had `ninja`. The first run failed: meson-python builds pycairo and PyGObject from source and needs it. |
| Window | Pass: PyGObject 3.58.2 (since pinned to 3.50.2, L12), GTK 3.24, WebKitGTK 2.54.3, native Wayland. |
| `uv run apply app` | Pass: the sign-in screen, tiled by Sway. At half the screen, its right column is cut off. |
| Chrome | Pass: Chrome 159 from nixpkgs, native Wayland (`xdg_shell`). |
| Secret Service | Pass, after a prompt. Sway unlocks no keyring at login, so the first use (Chrome's own, here) opens gnome-keyring's prompt to create one, and a probe with a time limit fails until it is answered (L2). |
| `apply doctor` | Chrome and the Fill engine pass. Its failures are accounts and data, and the `claude` CLI, which the dev shell does not supply. Doctor then checked neither the window's libraries nor the Secret Service; it does now (L12). |
