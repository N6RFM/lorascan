#!/bin/sh
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
# Start, stop or check the scanner using the settings in station.json.
#   ./lorascan.sh start | stop | restart | status      (extra words go to scan.py: ./lorascan.sh start --gain 18)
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
case "$1" in
  stop) stop; echo "scanner stopped" ;;
  status) status ;;
  start|restart)
    [ -f station.json ] || { echo "no station.json: copy station.example.json to station.json and edit it"; exit 1; }
    cmd=$1; shift
    stop; sleep 3
    nohup $PY -u scan.py "$@" >> scan.out 2>> scan.err < /dev/null &
    sleep 25; status; echo "UI: http://localhost:$PORT/" ;;
  *) echo "usage: ./lorascan.sh start | stop | restart | status"; exit 1 ;;
esac
