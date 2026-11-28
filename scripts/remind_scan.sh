#!/bin/sh
# 每 20 分钟扫描一次"到期未回访"，把条数写进 due.count（供 Android 侧通知）
DB=/storage/emulated/0/DatingPro
CL=/root/skills/dating-pro/scripts/choice_log.py
LOG=$DB/remind.log
mkdir -p "$DB"
while true; do
  N=$(python3 "$CL" --due --json 2>/dev/null | python3 -c "import sys,json;print(len(json.load(sys.stdin)))" 2>/dev/null)
  [ -z "$N" ] && N=0
  echo "$N" > "$DB/due.count"
  echo "$(date '+%F %T') scan due=$N" >> "$LOG"
  sleep 1200
done
