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
    shift
    old=$(pgrep -f "scan.py" | tr '\n' ' ')
    [ -n "$old" ] && echo "stopping the running scanner (PID $old) ..." || echo "no scanner running"
    stop
    pgrep -f "scan.py" >/dev/null && { echo "the old scanner will not stop; try: pkill -9 -f scan.py"; exit 1; }
    echo "stopped; waiting 3 s for the radio to be released ..."; sleep 3
    if [ -f scan.out ]; then skip=$(wc -c < scan.out); else skip=0; fi
    echo "starting: $PY -u scan.py $* (settings from station.json)"
    nohup $PY -u scan.py "$@" >> scan.out 2>> scan.err < /dev/null &
    pid=$!
    echo "started as PID $pid; waiting for it to come up (up to 60 s) ..."
    shown=0
    for i in $(seq 1 60); do
      sleep 1
      kill -0 "$pid" 2>/dev/null || { echo "THE SCANNER STOPPED. Last lines:"; tail -n +$((skip+1)) scan.out | tail -8; tail -5 scan.err | cut -c1-140; exit 1; }
      n=$(tail -c +$((skip+1)) scan.out | wc -l)
      [ "$n" -gt "$shown" ] && { tail -c +$((skip+1)) scan.out | tail -n +$((shown+1)) | cut -c1-140; shown=$n; }
      tail -c +$((skip+1)) scan.out | grep -q "^UI:" && break
    done
    echo "--- checking ---"
    pgrep -af "scan.py" | cut -c1-70
    sleep 5
    curl -s -m 10 "http://localhost:$PORT/api/state" | $PY -c '
import json, sys
try:
    s = json.load(sys.stdin)["status"]
    print("receiving %.2f M samples/s, held %s, slice %.3f MHz" % ((s["rx_sps"] or 0) / 1e6, s["held"], s["center"] / 1e6))
except Exception:
    print("UI is not answering yet")'
    echo "UI: http://localhost:$PORT/   (log: tail -f scan.err)" ;;
  *) echo "usage: ./lorascan.sh start | stop | restart | status | watch"; exit 1 ;;
esac
