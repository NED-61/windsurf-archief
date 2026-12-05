#!/usr/bin/env bash
# Automatic loop: collect new windsurf domains from all saved pages -> Common Crawl on those -> repeat,
# until no new domains appear (max 4 rounds, max 25 domains per round). No AI, no tokens.
P=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/venv/Scripts/python
T=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/ronde2/tools
I=C:/source/windsurf-archief/inbox/los/bronnenonderzoek-2026-12-05
D=$I/commoncrawl
DONE=$T/../cc_done_domains.txt
for r in 1 2 3 4; do
  # domains already done = folder names in commoncrawl/ + list
  ls "$D" | grep -v '^_' | "$P" -I -c "
import sys
for n in sys.stdin.read().split():
    p=n.split('_'); print('.'.join(reversed(p)))" >> "$DONE"
  sort -u "$DONE" -o "$DONE"
  "$P" -I "$T/linked_domains.py" "$I" "$DONE" 2>/dev/null | awk '$1>=2 {print $2}' \
    | grep -v -E "sailing\.org|sailwave\.com|manage2sail|pwaworldtour|internationalwindsurfing|sail-world|windfinder|formulawindsurfing|watersportverbond|zakelijk|doylesails|quantumsails|rssailing|surfgear|mijnsurfwinkel|surfspullen|speedworldcup|gps-speedsurfing|speedsurfing|euro-cup|sailspeedrecords|angulosurf|ikwilsurfen|sailing1st|deltalloydregatta|zwitserleven" \
    | head -25 > "$T/../cc_new_domains.txt"
  n=$(wc -l < "$T/../cc_new_domains.txt")
  echo "round $r: $n new domains $(date +%H:%M)" >> "$D/_loop.txt"
  cat "$T/../cc_new_domains.txt" >> "$D/_loop.txt"
  [ "$n" -eq 0 ] && break
  while read dom; do
    surt=$("$P" -I -c "import sys; d=sys.argv[1].split('.'); print(','.join(reversed(d))+')')" "$dom")
    name=$(echo "$surt" | tr -d ')' | tr ',' '_')
    "$P" -I "$T/cc_zipnum.py" "$surt" 2008-2024 "$D/$name" >> "$D/_loop_batch.log" 2>&1
    echo "$dom: $(grep -c FETCHED "$D/$name/log.txt" 2>/dev/null) fetched" >> "$D/_loop.txt"
    echo "$dom" >> "$DONE"
  done < "$T/../cc_new_domains.txt"
done
echo "LOOP DONE $(date)" >> "$D/_loop.txt"
