#!/usr/bin/env bash
# Night run (no AI): 3 rounds of {polite Wayback crawler (max 3 h) -> follow links -> copy to the inbox -> overview}.
R=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/ronde2
P=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/venv/Scripts/python
I=C:/source/windsurf-archief/inbox/los/bronnenonderzoek-2026-12-05
for r in 1 2 3; do
  echo "round $r start $(date +%H:%M)" >> "$I/_overnight.txt"
  (cd "$R" && "$P" -I tools/wayback_crawl.py 3 >> "$R/wayback/crawl_stdout.log" 2>&1)
  cp -u -p "$R"/wayback/files/* "$I/wayback/" 2>/dev/null; cp -p "$R/wayback/index.tsv" "$I/wayback/_index.tsv"
  "$P" -I "$R/tools/link_follow.py" "$I" >> "$R/link_follow.log" 2>&1
  (cd "$R" && "$P" -I tools/overzicht_wayback.py > /dev/null 2>&1)
  echo "round $r end $(date +%H:%M): wayback $(ls "$I/wayback" | grep -c '\.txt$') files, links $(grep -c fetched "$I/links/_links.tsv")" >> "$I/_overnight.txt"
done
echo "NIGHT DONE $(date)" >> "$I/_overnight.txt"
