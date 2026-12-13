#!/bin/bash
# Endlosschleife: eine Claude-Arbeitsrunde nach der anderen, bis FERTIG/STOP-Ende oder 08:30.
cd ~/triage-nacht
set -a; . ./secrets.env; set +a
export PATH="$HOME/.local/bin:$PATH"
while true; do
  [ -f FERTIG ] && { echo "FERTIG – Ende"; exit 0; }
  [ "$(date +%H%M)" -ge 0830 ] && [ "$(date +%H)" -lt 12 ] && { echo "08:30 – Ende"; exit 0; }
  start=$(date +%s)
  echo "=== Runde $(date '+%F %T') ===" | tee -a runden.log
  timeout 3600 claude -p "Lies PROGRAMM.md und arbeite die nächste Runde ab (Stand: JOURNAL.md, queue.md, ergebnisse.jsonl). Uhrzeit: $(date '+%H:%M'). Modal-Kosten bisher: $(./kosten.sh 2>/dev/null)." \
    --model opus --dangerously-skip-permissions --output-format text >> runden.log 2>&1
  code=$?
  echo "=== Runde beendet $(date '+%T') (Code $code) ===" >> runden.log
  # Claude-Nutzungslimit oder sonstiger Sofort-Abbruch: warten statt im Kreis laufen
  if tail -n 30 runden.log | grep -qiE "usage limit|rate limit|limit reached|resets at|overloaded|529|Credit balance"; then
    echo "Limit erkannt – warte 20 min ($(date '+%T'))" >> runden.log; sleep 1200
  elif [ $(( $(date +%s) - start )) -lt 120 ]; then
    echo "Runde < 2 min – warte 5 min" >> runden.log; sleep 300
  fi
  sleep 20
done
