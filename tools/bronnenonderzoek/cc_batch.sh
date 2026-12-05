#!/usr/bin/env bash
# Common Crawl (zipnum, without the index server) for all known old Dutch windsurf sites.
# Output goes straight to the archive inbox, one folder per site.
P=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/venv/Scripts/python
T=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/ronde2/tools/cc_zipnum.py
D=C:/source/windsurf-archief/inbox/los/bronnenonderzoek-2026-12-05/commoncrawl
mkdir -p "$D"
for s in \
  "nl,hollandwindsurfing)" "nl,funsporttour)" "com,roundtexel)" "nl,therealtrip)" "nl,windsurferclass)" \
  "nl,dfws)" "eu,northseacup)" "com,slalomxl)" "org,dutchyouthregatta)" "nl,dutchyouthregatta)" \
  "nl,surfclubterraar)" "nl,scta)" "nl,wscreeuwijk)" "nl,wsvalmere)" "nl,wsvalmerecentraal)" "nl,wsca)" "nl,wscaalsmeer)" \
  "nl,zegerplas)" "nl,wsvzegerplas)" "nl,delftplane)" "nl,drechtstreek)" "nl,vwsv)" "nl,wsvleidschendam)" \
  "nl,damx)" "nl,dam-x)" "nl,stonedam)" "nl,ijsselmeerrace)" "nl,eilandrace)" "nl,themission)" \
  "nl,surfnieuws)" "nl,windsurfjournal)" "nl,nkwindsurf2006)" "nl,raceboard)" "nl,techno293)" \
  "nl,windsurfing)" ; do
  name=$(echo "$s" | tr -d ')' | tr ',' '_')
  echo "=== $s $(date +%H:%M)" >> "$D/_batch.log"
  "$P" -I "$T" "$s" 2008-2024 "$D/$name" >> "$D/_batch.log" 2>&1
  grep -E "different|finished" "$D/$name/log.txt" 2>/dev/null | tail -2 >> "$D/_summary.txt"
  echo "$s" >> "$D/_summary.txt"
done
echo "ALL DONE $(date)" >> "$D/_summary.txt"
