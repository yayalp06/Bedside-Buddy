#!/bin/zsh
cd "$(dirname "$0")" || exit 1
if [[ -f buddy_local.sqlite ]]; then
  python3 server.py --db buddy_local.sqlite --port 8879
else
  python3 server.py --init --db buddy_local.sqlite --port 8879
fi
