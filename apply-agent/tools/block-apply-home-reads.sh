#!/usr/bin/env bash
# A Claude Code PreToolUse hook: refuses a Bash command that reads Apply's data folder raw, since what it
# prints lands in the session's log. `apply data` shows the same folder masked. Install: apply-agent/CLAUDE.md,
# "The data folder". Exit 2 refuses the command and shows stderr to Claude. It can't see a path built at run
# time ($(echo ...), a variable set earlier): it stops the mistake, not someone set on it.
set -u
input=$(cat)
# A reader counts only if it ran: on Windows "python3" can be the Microsoft Store's stub, which is on the PATH but
# only prints "Python was not found". Taken for a reader, it gave an empty command, and every read went through
# (found on Windows, KAN-956). No reader that runs: refuse.
read=
if command -v jq >/dev/null 2>&1 && command=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null); then
  read=1
else
  for python in python3 python; do
    if command=$(printf '%s' "$input" | "$python" -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("command") or "")' 2>/dev/null); then
      read=1
      break
    fi
  done
fi
if [ -z "$read" ]; then
  echo "block-apply-home-reads: no jq or Python that runs here, so the command can't be checked." >&2
  exit 2
fi
# Windows' jq and Python may end lines with \r\n: a \r left after ".config/apply" would hide it from the pattern.
line=$(printf '%s' "$command" | tr '\r\n' '  ')

# The data folder by any name: ~/.config/apply, $HOME/.config/apply, an absolute path, $APPLY_HOME, or Python's
# Path.home() / ".config" / "apply".
home='(\.config/apply([/"'"'"' ;|&)]|$)|\$\{?APPLY_HOME\b|\.config["'"'"'], *["'"'"']apply["'"'"']|\.config["'"'"'] */ *["'"'"']apply["'"'"'])'
# What prints a file. Word starts: "category" or "scatter" never match.
readers='(^|[[:space:]|;&(`])(([^[:space:]]*/)?(cat|bat|less|more|head|tail|nl|grep|egrep|fgrep|rg|ag|ack|sed|awk|gawk|cut|sort|uniq|strings|xxd|od|hexdump|base64|jq|yq|diff|python[0-9.]*|node|ruby|perl|php)|uv run python[0-9.]*)([[:space:]]|$)'

if printf '%s' "$line" | grep -Eq "$home" && printf '%s' "$line" | grep -Eq "$readers"; then
  echo "Refused: that reads Apply's data folder raw, and its values would land in this session's log. Use \`uv run apply data keys [FILE]\` and \`uv run apply data show-key KEY [--file FILE]\` from apply-agent/: they show keys and shapes, masked." >&2
  exit 2
fi
exit 0
