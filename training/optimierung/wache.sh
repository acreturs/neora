#!/bin/bash
# Cron alle 15 min: Session am Leben halten, Budget erzwingen.
cd ~/triage-nacht
k=$(./kosten.sh 2>/dev/null || echo 0)
echo "$(date '+%F %T') kosten=$k" >> wache.log
if python3 -c "import sys; sys.exit(0 if float('$k') >= 95 else 1)"; then touch STOP; fi
[ -f FERTIG ] && exit 0
[ "$(date +%H)" -ge 9 ] && [ "$(date +%H)" -lt 19 ] && exit 0
if ! tmux has-session -t triage-nacht 2>/dev/null; then
  tmux new-session -d -s triage-nacht "bash ~/triage-nacht/treiber.sh"
  echo "$(date '+%F %T') Session neu gestartet" >> wache.log
elif ! pgrep -f "triage-nacht/treiber.sh" >/dev/null; then
  tmux kill-session -t triage-nacht; tmux new-session -d -s triage-nacht "bash ~/triage-nacht/treiber.sh"
  echo "$(date '+%F %T') Treiber neu gestartet" >> wache.log
fi
