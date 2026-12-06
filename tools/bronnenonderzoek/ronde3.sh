#!/usr/bin/env bash
R=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/ronde2
P=C:/Users/maxba/AppData/Local/Temp/claude/s/073238910021/scratchpad/venv/Scripts/python
T=$R/tools/cc_zipnum.py
I=C:/source/windsurf-archief/inbox/los/bronnenonderzoek-2026-12-05
D=$I/commoncrawl
WS='windsurf|rs-?x|rsx|mistral|techno|raceboard|formula|funboard|plank|board|iqfoil|windfoil|lechner'
for s in "org,sparegatta)" "nl,sailcenter)" "com,sailcenter)" "com,championchipsailing)" "nl,sail24)"; do
  n=$(echo "$s" | tr -d ')' | tr ',' '_'); "$P" -I "$T" "$s" 2008-2024 "$D/$n" "uitslag|result|klassement|ranking|standing" "$WS" >> "$D/_ronde3.log" 2>&1
  echo "$s: $(grep -c FETCHED "$D/$n/log.txt" 2>/dev/null)" >> "$I/_ronde3.txt"
done
for s in "nl,surfclubteraar,oud)" "nl,wsvzegerplas)" "nl,wsvzegerplas,gallery)"; do
  n=$(echo "$s" | tr -d ')' | tr ',' '_'); "$P" -I "$T" "$s" 2008-2024 "$D/$n" >> "$D/_ronde3.log" 2>&1
  echo "$s: $(grep -c FETCHED "$D/$n/log.txt" 2>/dev/null)" >> "$I/_ronde3.txt"
done
(cd "$R" && "$P" -I tools/wayback_crawl.py 3 >> "$R/wayback/crawl_stdout.log" 2>&1)
cp -u -p "$R"/wayback/files/* "$I/wayback/" 2>/dev/null; cp -p "$R/wayback/index.tsv" "$I/wayback/_index.tsv"
"$P" -I "$R/tools/link_follow.py" "$I" >> "$R/link_follow.log" 2>&1
(cd "$R" && "$P" -I tools/overzicht_wayback.py > /dev/null 2>&1)
echo "RONDE3 DONE $(date): wayback $(ls "$I/wayback" | grep -c '\.txt$'), links $(grep -c fetched "$I/links/_links.tsv")" >> "$I/_ronde3.txt"
