#!/usr/bin/env bash
# Deploy edited files from a work folder (made by pulse_fetch.sh) to the live V2Pulse share.
#
#   bash pulse_deploy.sh <WORK_DIR> <short-label> [--dry-run]
#
# 1. Refuses if any live file differs from WORK_DIR/base (someone else changed it -> re-fetch and re-apply your edit).
# 2. Backs up every live file it will replace to _pulsebak/<yyyymmdd-HHMMSS>-<label>/<path>.
# 3. Copies WORK_DIR/new/* over the live files.
# 4. Says whether update.bat is needed (any .py / .sql / requirements change) or only a browser hard-refresh.
#
# Roll back: copy the files from the printed _pulsebak folder back over the live ones (then update.bat if .py).
set -euo pipefail
LIVE="${PULSE_LIVE:-//DataCenter/Python/v2pulse}"
[ $# -ge 2 ] || { echo "usage: $0 WORK_DIR label [--dry-run]"; exit 2; }
WORK="$1"; LABEL="$2"; DRY="${3:-}"
[ -d "$WORK/new" ] || { echo "no $WORK/new - run pulse_fetch.sh first"; exit 2; }

mapfile -t FILES < <(cd "$WORK/new" && find . -type f | sed 's#^\./##' | sort)
CHANGED=(); BAD=0
for rel in "${FILES[@]}"; do
  live="$LIVE/$rel"
  if [ -f "$WORK/base/$rel.__new__" ]; then
    if [ -e "$live" ]; then echo "STOP: $rel was meant to be new but now exists live"; BAD=1; fi
    CHANGED+=("$rel"); continue
  fi
  [ -f "$WORK/base/$rel" ] || { echo "STOP: $rel has no base copy (fetch it with pulse_fetch.sh)"; BAD=1; continue; }
  if ! cmp -s "$live" "$WORK/base/$rel"; then
    echo "STOP: live $rel changed since you fetched it (someone else edited it). Re-fetch and re-apply."; BAD=1; continue
  fi
  cmp -s "$WORK/new/$rel" "$WORK/base/$rel" || CHANGED+=("$rel")
done
[ $BAD -eq 0 ] || exit 1
[ ${#CHANGED[@]} -gt 0 ] || { echo "nothing changed"; exit 0; }

STAMP="$(date +%Y%m%d-%H%M%S)-$LABEL"
BK="$LIVE/_pulsebak/$STAMP"
echo "files to deploy:"; printf '  %s\n' "${CHANGED[@]}"
[ "$DRY" = "--dry-run" ] && { echo "(dry run - nothing copied)"; exit 0; }

NEED_UPDATE=0
for rel in "${CHANGED[@]}"; do
  if [ -f "$LIVE/$rel" ]; then mkdir -p "$BK/$(dirname "$rel")"; cp -p "$LIVE/$rel" "$BK/$rel"; fi
  mkdir -p "$LIVE/$(dirname "$rel")"
  cp "$WORK/new/$rel" "$LIVE/$rel"
  cmp -s "$WORK/new/$rel" "$LIVE/$rel" || { echo "COPY FAILED: $rel"; exit 1; }
  case "$rel" in *.py|*.sql|requirements.txt) NEED_UPDATE=1;; esac
done
echo "deployed. backup: _pulsebak\\$STAMP"
if [ $NEED_UPDATE -eq 1 ]; then
  echo "Python/SQL changed -> on DataCenter run deploy\\update.bat as Administrator (check *_META for a BUILDING row first)."
else
  echo "static files only -> no restart; bump the ?v= stamp in pulse/mis_ui/index.html if a .js/.css changed, then Ctrl+F5."
fi
