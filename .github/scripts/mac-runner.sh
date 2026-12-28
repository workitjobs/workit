#!/usr/bin/env bash
# Runs this repo's Mac tests on your own Mac. docs/developer_mac_runners.md has the design.
#   mac-runner.sh setup          register this Mac (asks for a token from an admin, and whether to share it)
#   mac-runner.sh start          choose which waiting tests to run, then go online until Ctrl-C
#   mac-runner.sh remove         unregister this Mac and delete its PR label (asks for a removal token)
# For a repo admin:
#   mac-runner.sh token          print a registration token; works for one hour
#   mac-runner.sh remove-token   print a removal token; works for one hour
#   mac-runner.sh labels         create the two PR labels that name no person, once
set -euo pipefail
repo=workitjobs/workit
dir="$HOME/.workit-mac-runner"
version=2.339.1
sha256=7858ee3f0b31047857e4d2a5ab1858ac57dc585152033cc3c806434376826962 # osx-arm64, from the release's notes

die() { echo "$*" >&2; exit 1; }
set_up() { [[ -f "$dir/.runner" ]] || die "This Mac is not set up. Run: $0 setup"; }

case "${1:-}" in
setup)
  [[ "$(uname -sm)" == "Darwin arm64" ]] || die "Only a Mac with Apple Silicon can run these tests."
  user=$(gh api user -q .login) || die "Sign in first: gh auth login"
  [[ "$(gh api "repos/$repo" -q .permissions.push)" == true ]] || die "$user cannot push to $repo."
  if [[ "$(gh api "repos/$repo" -q .permissions.admin)" == true ]]; then
    echo "WARNING: you are a repo admin. A job on this Mac can use your gh login, so it can do what an admin can."
  fi
  read -rsp "Registration token (an admin runs: mac-runner.sh token): " token; echo
  [[ -n "$token" ]] || die "No token."
  read -rp "Share this Mac with teammates? [Y/n] " share
  labels="mac-$user" about="Run on $user mac (not shared)" # mac-place.mjs reads this text
  if [[ ! "$share" =~ ^[Nn] ]]; then
    labels="$labels,apply-mac" about="Run on $user mac"
  fi

  mkdir -p "$dir"
  if [[ ! -x "$dir/config.sh" ]]; then
    file="$dir/runner.tar.gz"
    curl -fL -o "$file" "https://github.com/actions/runner/releases/download/v$version/actions-runner-osx-arm64-$version.tar.gz"
    echo "$sha256  $file" | shasum -a 256 -c - || { rm -f "$file"; die "The download is not GitHub's runner $version."; }
    tar xzf "$file" -C "$dir"
    rm "$file"
  fi
  cd "$dir"
  # A second setup starts over: GitHub may have deleted this runner after 14 days offline.
  [[ ! -f .runner ]] || ./config.sh remove --local
  ./config.sh --unattended --replace --url "https://github.com/$repo" --token "$token" \
    --name "mac-$user" --labels "$labels"
  # The jobs' own browsers, never the ones your checkouts use.
  echo "PLAYWRIGHT_BROWSERS_PATH=$dir/browsers" > .env
  gh label create "mac-$user" -R "$repo" --force --color 1D76DB --description "$about"
  echo "Done. Go online with: $0 start"
  ;;
start)
  set_up
  # A second start would ask about, and could cancel, the tests the first one runs. The note covers its questions, the
  # listener the rest; the command is read too, as macOS gives an old number to another program.
  if pgrep -f "$dir/bin.*/Runner.Listener" >/dev/null || { [[ -f "$dir/start.pid" ]] \
    && ps -o command= -p "$(cat "$dir/start.pid")" | grep -qE 'mac-runner\.sh start|\./run\.sh'; }; then
    die "This Mac is already online, or start is open in another window. Use that one."
  fi
  echo $$ > "$dir/start.pid" # exec below keeps this number
  # Apply's tests refuse to run beside the open app (apply-agent/tests/conftest.py).
  for note in "$HOME/.config/apply/app.pid" "$HOME/Library/Application Support/WorkIt Auto Apply/app.pid"; do
    if [[ -f "$note" ]] && kill -0 "$(cat "$note")" 2>/dev/null; then die "WorkIt for Mac is open. Quit it first."; fi
  done
  # Behind the questions (1 s), and printed after them, so it never lands in the middle of one.
  node "$(dirname "$0")/actions-usage.mjs" > "$dir/usage.txt" 2>/dev/null & usage=$!
  node "$(dirname "$0")/mac-queue.mjs" # stops here, offline, on Ctrl-C or an error
  wait "$usage" || true
  cat "$dir/usage.txt"
  echo "Online until you press Ctrl-C. Stopping during a job stops that job."
  cd "$dir"
  # A clean environment, so no key or setting of your shell reaches a test. caffeinate keeps the Mac awake.
  exec env -i HOME="$HOME" USER="$USER" LOGNAME="$USER" SHELL=/bin/bash LANG=en_US.UTF-8 \
    TMPDIR="${TMPDIR:-/tmp}" PATH="$PATH" caffeinate -is ./run.sh
  ;;
remove)
  set_up
  user=$(gh api user -q .login) || die "Sign in first: gh auth login"
  read -rsp "Removal token (an admin runs: mac-runner.sh remove-token): " token; echo
  [[ -n "$token" ]] || die "No token."
  # The label first: without it, pushes go to any shared Mac, so a remove that stops here harms no one and runs again.
  gone=$(gh label delete "mac-$user" -R "$repo" --yes 2>&1) || [[ "$gone" == *"HTTP 404"* ]] || die "$gone"
  (cd "$dir" && ./config.sh remove --token "$token")
  rm -rf "$dir"
  echo "This Mac is removed."
  ;;
token) gh api -X POST "repos/$repo/actions/runners/registration-token" -q .token ;;
remove-token) gh api -X POST "repos/$repo/actions/runners/remove-token" -q .token ;;
labels)
  gh label create run-on-any-mac -R "$repo" --force --color 1D76DB --description "Run mac tests on any mac"
  gh label create run-on-github-mac -R "$repo" --force --color D93F0B --description "Run mac tests on github machine (cost money)"
  ;;
*) sed -n '2,10s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
