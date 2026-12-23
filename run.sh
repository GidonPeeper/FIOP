#!/bin/sh
# Start Fiop on this computer and open it in your browser.
#   ./run.sh                 http://127.0.0.1:8000, reachable from this computer only
#   PORT=9000 ./run.sh       another port
#   HOST=0.0.0.0 ./run.sh    also reachable from your phone on the same Wi-Fi
#                            (set DASHBOARD_PASSWORD in .env first: README.md, "On your phone")
#   ./run.sh claude          show how to connect Claude to your data (MCP.md)
#   ./run.sh update          get the newest version (your data folder is never touched)
set -e
cd "$(dirname "$0")"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
case "$PORT" in
  ''|*[!0-9]*) echo "PORT must be a number, for example PORT=9000 ./run.sh (it is \"$PORT\")."; exit 1 ;;
esac
REPO_PAGE="https://github.com/GidonPeeper/FIOP"

if [ "$1" = "update" ]; then
  # git only changes the app's own files; data/ and .env are yours and stay as they are.
  if ! command -v git >/dev/null 2>&1; then
    echo "Cannot update: the git program is not installed on this computer."
    echo "Install it from https://git-scm.com/downloads and run ./run.sh update again,"
    echo "or download the newest version from $REPO_PAGE and copy your data folder"
    echo "(and .env, if you have one) into the new folder."
    exit 1
  fi
  if ! git rev-parse --git-dir >/dev/null 2>&1; then
    echo "Cannot update: this folder was not downloaded with git (it has no .git folder)."
    echo "Download the newest version from $REPO_PAGE, then copy your data folder"
    echo "(and .env, if you have one) into the new folder. See TROUBLESHOOTING.md."
    exit 1
  fi
  CHANGED="$(git status --porcelain --untracked-files=no)"
  if [ -n "$CHANGED" ]; then
    echo "Cannot update: these files of the app were changed on this computer:"
    echo "$CHANGED" | sed 's/^/  /'
    echo "If you did not change them on purpose, set the changes aside and update:"
    echo "  git stash        (git stash pop brings them back)"
    echo "  ./run.sh update"
    echo "Your data folder and .env are not affected either way."
    exit 1
  fi
  BEFORE="$(git rev-parse --short HEAD)"
  echo "Looking for a newer version..."
  if ! git pull --ff-only --quiet; then
    echo
    echo "Could not update; nothing was changed. Git's message is above. Usually it is one of:"
    echo "  - no internet connection: connect, then run ./run.sh update again;"
    echo "  - \"no tracking information\": this copy is on another branch; run  git checkout main  first;"
    echo "  - \"Not possible to fast-forward\": this copy has its own commits; ask whoever made them."
    echo "More help: TROUBLESHOOTING.md (\"Updating\")."
    exit 1
  fi
  AFTER="$(git rev-parse --short HEAD)"
  if [ "$BEFORE" = "$AFTER" ]; then
    echo "Already up to date (version $AFTER)."
  else
    echo "Updated from version $BEFORE to $AFTER. What changed:"
    git log --no-decorate --format='  %s' "$BEFORE..$AFTER" | head -15
  fi
fi

if [ ! -x .venv/bin/python ]; then
  PY=""
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1 &&
       "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      PY="$c"; break
    fi
  done
  if [ -z "$PY" ]; then
    echo "Python 3.10 or newer is needed."
    echo "Install it from https://www.python.org/downloads/ and run this again."
    exit 1
  fi
  echo "First run: setting up (about a minute)..."
  "$PY" -m venv .venv
fi

# Install what the app needs, again after an update changed requirements.txt.
# That file names the exact version of every package and its checksum; pip
# refuses a file that does not match (--require-hashes).
WANT="$(cksum < requirements.txt)"
if [ "$WANT" != "$(cat .venv/.requirements 2>/dev/null)" ]; then
  echo "Installing what the app needs (about a minute)..."
  if ! .venv/bin/python -m pip install -q --disable-pip-version-check --require-hashes -r requirements.txt; then
    echo
    echo "Installing what the app needs failed (the message is above). Check the internet"
    echo "connection and run this again. If it keeps failing, see TROUBLESHOOTING.md."
    exit 1
  fi
  echo "$WANT" > .venv/.requirements
fi

if [ "$1" = "update" ]; then
  echo "Done. If Fiop is running, stop it (Ctrl+C in its window) and start it again: ./run.sh"
  exit 0
fi

if [ "$1" = "claude" ]; then
  DIR="$(pwd)"
  # -P keeps the folder Claude starts in off Python's search path. Python 3.10 does not have it.
  P="-P "; PJ='"-P", '
  "$DIR/.venv/bin/python" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null || { P=""; PJ=""; }
  cat <<TEXT
Connect Claude to Fiop (read-only; details in MCP.md).

Claude Code: run this once.

  claude mcp add fiop --scope user -e PYTHONPATH="$DIR" -- "$DIR/.venv/bin/python" ${P}-m backend.mcp_server

Claude Desktop: Settings > Developer > Edit Config, add this, then restart Claude.

  {
    "mcpServers": {
      "fiop": {
        "command": "$DIR/.venv/bin/python",
        "args": [${PJ}"-m", "backend.mcp_server"],
        "env": { "PYTHONPATH": "$DIR" }
      }
    }
  }
TEXT
  exit 0
fi

URL="http://127.0.0.1:$PORT"
# Something already answers on this port (often Fiop itself, started
# earlier): say so plainly instead of failing with a Python error.
if .venv/bin/python -c "import socket,sys; s=socket.socket(); s.settimeout(1); sys.exit(s.connect_ex(('127.0.0.1', int(sys.argv[1]))) != 0)" "$PORT" 2>/dev/null; then
  echo "Port $PORT is already in use. Fiop may already be running: open $URL"
  echo "Or start this copy on another port:  PORT=$((PORT + 1)) ./run.sh"
  exit 1
fi
echo "Fiop: $URL   (stop with Ctrl+C)"
echo "Information, not advice. No warranty; you use it at your own risk: see DISCLAIMER.md."
if [ "$HOST" != "127.0.0.1" ] && [ "$HOST" != "localhost" ]; then
  # The address other devices use: this computer's address on the local network.
  # (Connecting a UDP socket sends nothing; it only picks the network card.)
  LAN="$(.venv/bin/python -c "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('192.0.2.1', 9)); print(s.getsockname()[0])" 2>/dev/null || true)"
  [ -n "$LAN" ] && echo "On your phone or another computer on the same Wi-Fi: http://$LAN:$PORT"
  if ! .venv/bin/python -c "import os,sys; from dotenv import dotenv_values; sys.exit(not (os.getenv('DASHBOARD_PASSWORD') or dotenv_values('.env').get('DASHBOARD_PASSWORD')))" 2>/dev/null; then
    echo "No password set, so other devices see nothing. Set one in .env first: see \"On your phone\" in README.md."
  fi
fi
if [ -z "$NO_BROWSER" ]; then
  ( sleep 3
    if command -v open >/dev/null 2>&1; then open "$URL"
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"
    fi ) >/dev/null 2>&1 &
fi
exec .venv/bin/python -m uvicorn backend.main:app --host "$HOST" --port "$PORT" --log-level warning
