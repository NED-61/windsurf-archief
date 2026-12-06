#!/usr/bin/env bash
P=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/venv/Scripts/python
T=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/ronde2/tools/cc_zipnum.py
D=C:/source/windsurf-archief/inbox/los/bronnenonderzoek-2026-12-05/commoncrawl
NL='ned|dutch|holland|netherland|nederland|(^|[^a-z])o?nk([^a-z]|$)|almere|brouwersdam|grevelingen|workum|medemblik|scheveningen|zandvoort|texel|lowland|northsea|north-sea|aalsmeer|stavoren|lelystad|hargen|ijsselmeer'
for s in "org,formulawindsurfing)" "org,techno293)" "com,internationalwindsurfing)" "com,internationalwindsurfing,ifca)" "org,raceboard)" "org,rsxclass)" "org,iqfoilclass)"; do
  name=$(echo "$s" | tr -d ')' | tr ',' '_')
  echo "=== $s $(date +%H:%M)" >> "$D/_intl.log"
  "$P" -I "$T" "$s" 2008-2024 "$D/$name" "uitslag|result|klassement|ranking|standing" "$NL" >> "$D/_intl.log" 2>&1
  echo "$s: $(grep -c FETCHED "$D/$name/log.txt" 2>/dev/null) fetched" >> "$D/_intl_summary.txt"
done
echo "INTL DONE $(date)" >> "$D/_intl_summary.txt"
