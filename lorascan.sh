#!/bin/sh
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
# Start, stop or check the scanner using the settings in station.json.
#   ./lorascan.sh start | stop | restart | status | watch      (extra words go to scan.py: ./lorascan.sh start --gain 18)
cd "$(dirname "$0")" || exit 1
PY=python3; [ -x .venv/bin/python ] && PY=.venv/bin/python
PORT=$($PY - <<'P' 2>/dev/null
import json
try: print(json.load(open("station.json")).get("port", 8080))
except Exception: print(8080)
P
)
stop() {
  pkill -f "scan.py" 2>/dev/null
  for i in 1 2 3 4 5 6 7 8 9 10; do ss -ltn 2>/dev/null | grep -q ":$PORT " || break; sleep 1; done
}
status() {
  pgrep -af "scan.py" | cut -c1-70 || echo "scanner is not running"
  tail -3 scan.out 2>/dev/null | cut -c1-120
}
# watch: every minute, restart the scanner if it is gone, or if the radio has delivered no samples for 5 minutes
# (a pass handed to groundtrack is fine: the scanner says it is "held"). Everything is logged to watch.log.
watch_loop() {
  bad=0
  while :; do
    sleep 60
    if ! pgrep -f "scan.py" >/dev/null; then why="scanner not running"
    else
      st=$(curl -s -m 10 "http://localhost:$PORT/api/state" | $PY -c '
import json, sys
try:
    d = json.load(sys.stdin); s = d.get("status", d)
    print("ok" if s.get("held") or (s.get("rx_sps") or 0) > 1e5 else "nodata")
except Exception:
    print("noanswer")')
      case "$st" in ok) bad=0; continue ;; esac
      bad=$((bad+1)); [ $bad -lt 5 ] && continue
      why="no samples for 5 minutes ($st)"
    fi
    echo "$(date '+%F %T') restarting: $why" >> watch.log
    bad=0; stop; sleep 3
    nohup $PY -u scan.py >> scan.out 2>> scan.err < /dev/null &
  done
}

case "$1" in
  watch)
    [ -f station.json ] || { echo "no station.json"; exit 1; }
    pgrep -f "lorascan.sh watch-loop" >/dev/null && { echo "watch is already running"; exit 0; }
    nohup "$0" watch-loop >> watch.log 2>&1 < /dev/null &
    echo "watching: restarts are logged in ~/lorascan/watch.log (stop it with: pkill -f 'lorascan.sh watch-loop')" ;;
  watch-loop) watch_loop ;;
  stop) stop; echo "scanner stopped" ;;
  status) status ;;
  start|restart)
    [ -f station.json ] || { echo "no station.json: copy station.example.json to station.json and edit it"; exit 1; }
    cmd=$1; shift
    stop; sleep 3
    nohup $PY -u scan.py "$@" >> scan.out 2>> scan.err < /dev/null &
    sleep 25; status; echo "UI: http://localhost:$PORT/" ;;
  *) echo "usage: ./lorascan.sh start | stop | restart | status | watch"; exit 1 ;;
esac
