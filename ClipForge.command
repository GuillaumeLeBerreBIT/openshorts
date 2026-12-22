#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -gt 0 ]; then exec ./clipforge "$@"; fi
printf '\n  ClipForge\n\n  1   Start or open studio\n  2   Stop ClipForge\n  3   Show status\n  q   Quit menu\n\n'
while true; do
  printf 'Choose an option [1]  '
  read -r choice || exit 0
  case "$choice" in
    1|'') ./clipforge up; open http://127.0.0.1:5175/; exit ;;
    2) exec ./clipforge down ;;
    3) ./clipforge status ;;
    q|Q) exit 0 ;;
    *) echo "Choose 1, 2, 3 or q." ;;
  esac
done
