#!/usr/bin/env bash
# Copy live V2Pulse files into a work folder before editing them.
#
#   bash pulse_fetch.sh <WORK_DIR> <path-relative-to-share> [more paths...]
#   e.g. bash pulse_fetch.sh ~/work/fix1 pulse/mis_ui/pages/stmj-explorer.js pulse/modules/mis_explorer_engine.py
#
# Makes WORK_DIR/base/<path> (untouched copy = what was live when you started)
# and WORK_DIR/new/<path> (edit this one). pulse_deploy.sh compares base with live
# so it can refuse to overwrite somebody else's change made in the meantime.
set -euo pipefail
LIVE="${PULSE_LIVE:-//DataCenter/Python/v2pulse}"
[ $# -ge 2 ] || { echo "usage: $0 WORK_DIR path [path...]"; exit 2; }
WORK="$1"; shift
for rel in "$@"; do
  src="$LIVE/$rel"
  mkdir -p "$WORK/base/$(dirname "$rel")" "$WORK/new/$(dirname "$rel")"
  if [ -f "$src" ]; then
    cp -p "$src" "$WORK/base/$rel"
    cp -p "$src" "$WORK/new/$rel"
    echo "fetched  $rel"
  else
    : > "$WORK/base/$rel.__new__"      # marks a brand-new file (must not exist live at deploy time)
    echo "NEW FILE $rel (not live yet) - create it under $WORK/new/$rel"
  fi
done
