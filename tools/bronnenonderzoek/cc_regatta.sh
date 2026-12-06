#!/usr/bin/env bash
# Regatta sites (sailing) with windsurf classes: only urls with a windsurf word.
P=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/venv/Scripts/python
T=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/ronde2/tools/cc_zipnum.py
D=C:/source/windsurf-archief/inbox/los/bronnenonderzoek-2026-12-05/commoncrawl
WS='windsurf|rs-?x|rsx|mistral|techno|raceboard|formula|funboard|plank|board|lechner|div(ision)?[-_ ]?ii|iqfoil|windglider'
for s in "org,deltalloydregatta)" "org,hollandregatta)" "nl,hollandregatta)" "com,sailingholland)" "nl,regattacentermedemblik)" "nl,sneekweek)" "nl,kws-sneek)" "nl,dutchsailing)" "nl,dutchwaterweek)" "com,dutchwaterweek)" "nl,watersportverbond)" "nl,knwv)" ; do
  name=$(echo "$s" | tr -d ')' | tr ',' '_')
  "$P" -I "$T" "$s" 2008-2024 "$D/$name" "uitslag|result|klassement|ranking|standing" "$WS" >> "$D/_regatta.log" 2>&1
  echo "$s: $(grep -c FETCHED "$D/$name/log.txt" 2>/dev/null) fetched" >> "$D/_regatta_summary.txt"
done
echo "REGATTA DONE $(date)" >> "$D/_regatta_summary.txt"
