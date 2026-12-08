# Verhalen bij de wedstrijden

Stand van 8 december 2026: **159 pagina's met een verhaal**, in `data/verhalen.json`. Van de 271 wedstrijden met een uitslag hebben er 114 nog geen verhaal.

Dit stuk legt vast hoe de verhalen gemaakt worden, welke bronnen gebruikt zijn, wat er onderweg gevonden is en wat nog open staat. Het onderzoek naar ontbrekende uitslagen staat in `docs/bronnenonderzoek.md`.

## De opdracht en de afspraken

Max vroeg op 7 december 2026 om bij de wedstrijden te zoeken naar geschreven verslagen, die te bewaren en er een tekst van bij de wedstrijd te zetten. Dezelfde aanpak als bij de uitslagen: zoeken, origineel bewaren, verwerken, controleren.

- **Niets verzinnen.** Elk feit komt uit een uitslag in het archief of uit een bron die onder het verhaal staat.
- **Over de hele wedstrijd.** Niet rond één surfer en niet rond de schrijver van het verslag.
- **Luchtig maar duidelijk.** Gewone, vloeiende zinnen.
- **In eigen woorden.** Verslagen van anderen worden samengevat en niet overgenomen. De originelen worden bewaard, maar niet gepubliceerd.
- **Weglaten:** blessures, ziekte, overlijden, leeftijden en verjaardagen van kinderen, lichaamsgewicht, woonplaatsen en gênante verhalen.
- **Een aankondiging is geen verslag.** Wat vooraf gepland was, staat er alleen als plan in.
- **Verschillen de bron en de uitslag,** dan geldt de uitslag, of er staat "volgens ..." bij.
- **Het weer** komt later, per stop per dag (gegevens van het KNMI), niet per seizoen.

## Een verhaal toevoegen

Een verhaal staat in `data/verhalen.json` onder `verhalen`, met de mapnaam van de wedstrijd als sleutel:

```json
"north-sea-cup-2016": {
  "kop": "Hagel in april",
  "cijfers": [["8 graden", "op zaterdag"]],
  "tekst": ["Eerste alinea met [een naam](rider:pieter-eliens).", "Tweede alinea."],
  "bronnen": [["Naam van de bron (datum)", "https://..."]]
}
```

- `cijfers` mag ontbreken. Gebruik het alleen voor getallen die iets vertellen.
- Links in de tekst: `[tekst](rider:<id>)`, `[tekst](wedstrijd:<mapnaam>)` of `[tekst](https://...)`. Een wedstrijd zonder uitslag heeft geen pagina, dus daar kan geen link naartoe.
- Een jaarpagina zonder eigen map kan ook een verhaal hebben, zoals `holland-windsurfing-serie-2011`.
- Een bron zonder adres krijgt `null` als adres.

Controleer voor het online zetten:

1. Elk getal, elke plaats en elke winnaar tegen de uitslag.
2. Of de gelinkte rider echt de genoemde persoon is (er zijn naamgenoten en dubbele schrijfwijzen).
3. Geen gedachtestreepjes en geen vet in de tekst, en bij elk verhaal minstens één bron.
4. `python3 tools/build_site.py --out <proefmap>`. Het bouwen stopt als een link naar een rider of wedstrijd niet bestaat.
5. De pagina bekijken, ook op de breedte van een telefoon.

Na een push naar `main` bouwt GitHub de site zelf. Tot 8 december 2026 gebeurde dat niet als alleen `data/verhalen.json` was veranderd; dat bestand staat nu in de lijst van `.github/workflows/site.yml`.

Op de pagina staat het verhaal naast de top 10 of naast de tabel met stops. Zijn er deelklassementen, dan staat het bij de hoofduitslag en komen de deelklassementen eronder.

## Waar de originelen staan

De pagina's van deze zoektocht staan in `local-only/verhalenonderzoek-2026-12-08/`. Een deel van de oudere pagina's van de NVW en de Holland Windsurfing Serie was al bewaard en staat in `local-only/bronnenonderzoek-2026-12-05/`. Beide mappen zitten niet in git en staan op 8 december 2026 alleen op de pc waarop het zoekwerk is gedaan. `backup-bronnen.bat` neemt ze mee naar de NAS.

In de eerste map:

- `LEESMIJ.md`: de inhoud van de map.
- `wayback/` met `index.tsv`: pagina's uit de Wayback Machine (tijdstip, adres, bestand).
- `live/`: berichten van sites die nog bestaan; `live/web/index.tsv` is de lijst van losse pagina's.
- `cdx/`: per site de lijst van wat de Wayback Machine ervan heeft.
- `werkbestanden/`: de teksten per lading, de scripts en de doorzoekbare tekst van alle pagina's. De scripts verwijzen nog naar een tijdelijke map en moeten voor hergebruik worden aangepast.

Raken de mappen kwijt, dan zijn de bronnen terug te vinden via de adressen in `data/verhalen.json` en in dit stuk.

## Doorzochte bronnen

Het getal is het aantal verhalen dat de site als bron noemt.

| Site | Verhalen | Opmerking |
|---|---|---|
| wedstrijdsurfen.nl (NVW) | 37 | nieuws en verslagen vanaf 2004, vooral uit de Wayback Machine |
| hollandwindsurfing.nl | 30 | verslagen per wedstrijddag |
| windsurfing.nl | 26 | nieuwsberichten vanaf 2003; alleen losse berichten ophalen, rustig aan |
| ridersguide.nl | 14 | berichten vanaf 2010 |
| windsurferclass.nl | 12 | Windsurfer LT, verslagen en aankondigingen |
| wsvzegerplas.nl | 8 | 2 Uren van Alphen |
| internationalwindsurfing.com (IWA) | 6 | |
| roundtexel.com | 6 | Ronde om Texel |
| funsporttour.nl | 5 | NK's van 2002 en 2003 |
| wsca.nl (Windsurfclub Aalsmeer) | 5 | Grote Prijs van Aalsmeer |
| formulawindsurfing.org | 4 | |
| knwv.nl | 3 | 1998 tot en met 2001 |

De andere verhalen gebruiken onder meer dfws.nl, therealtrip.nl, dutchyouthregatta.org, techno293.org, dennislittel.com en NH Nieuws. Ook exventure.nl, windsurfers.nl, the-mission.eu en nkwindsurf.nl zijn doorzocht.

Beperkingen:

- **forum.windsurfing.nl** is gesloten voor AI-programma's. Niet gebruiken.
- **surfclubteraar.nl** vraagt 350 seconden tussen twee verzoeken. Gebruik de kopieën van Common Crawl.
- **sneekweek.nl** sluit in robots.txt de adressen onder `/wp-` af.
- **Wayback Machine:** één verzoek tegelijk, met minstens 5 seconden ertussen. Bij meer tegelijk gaat hij dicht.
- **motionwindsurf.nl** en de lijst van **regiocup.nl** waren niet op te halen, omdat de Wayback Machine een storing gaf. Die kunnen nog een keer geprobeerd worden.

## Wat er in het archief is verbeterd

| Wedstrijd | Nieuw |
|---|---|
| NK Course 2000 | 26-29 oktober 2000, Grevelingenmeer (Brouwersdam) |
| NK Jeugd 2006 | 10 september en 8 oktober 2006, Zegerplas |
| NK Jeugd 2007 | 13-14 oktober 2007, Leidschendam |
| NK Slalom 2007 | 28 oktober 2007, Almere-Haven |
| Grote Prijs van Aalsmeer 2008 | 5 oktober 2008 |
| NK Slalom 2012 | einddatum 14 oktober 2012; Lelystad, Brouwersdam en Lauwersmeer |
| NK Slalom 2014 | Brouwersdam |
| North Sea Cup 2016 | 23-24 april 2016, Grevelingendam. Stond als tussenstand in het archief, maar er is op zondag niet gevaren: het is de einduitslag |
| The Real Trip 2019 | 14-15 september 2019 (uit de aankondiging) |
| NK Slalom 2020 | 19-20 september 2020, Amstelmeer |
| DAM-X 2022 | 8-9 oktober 2022 |

Nieuw ingevoerd zijn de uitslagen van de 2 Uren van Alphen 2023 en 2026 (`tools/import_wayback_ronde2.py`). De bron van elke datum en plaats staat in `event.json` onder `metadata_sources`.

## Uitslagen gevonden, nog niet ingevoerd

Bij een laatste controle op 8 december zijn alle bewaarde pagina's doorzocht op lange lijsten met namen. Max beslist of deze uitslagen erin komen.

| Wedstrijd | Wat er staat | Advies |
|---|---|---|
| Ronde om Texel 2016 (26 juni, Open NK Marathon) | plaats 1 tot en met 17: iedereen die de finish haalde, van de 23 starters. Alleen de tijd van de winnaar staat erbij (2 uur en 31 minuten). [Bron](https://www.windsurfing.nl/index.php/windsurf-nieuws/1833-amado-vrieswijk-snelste-windsurfer-rond-texel) | invoeren |
| Grote Prijs van Aalsmeer 2010 (3 oktober) | tien klassen, 73 namen met zeilnummer en finishtijd, ook wie uitviel of werd gediskwalificeerd. Voor de Open Class staat er geen tabel. [Bron](https://web.archive.org/web/20101006132942/http://www.wsca.nl/website/archives/290) | invoeren |
| Zuid-Holland Windsurfing 2000 (B-serie) | de eindstand over zeven wedstrijden met 56 surfers, en zes daguitslagen: [7 mei](https://web.archive.org/web/20001203064700/http://www.knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs7mei.asp), [21 mei](https://web.archive.org/web/20001118112400/http://www.knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs21mei.asp), [1 juni](https://web.archive.org/web/20001213022400/http://knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs1juni.asp), [12 juni](https://web.archive.org/web/20001203051000/http://www.knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs12juni.asp), [27 augustus](https://web.archive.org/web/20001213041000/http://knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs27aug.asp), [17 september met de eindstand](https://web.archive.org/web/20001213013400/http://knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs17sept.asp). Van [9 april](https://web.archive.org/web/20001118124300/http://www.knwv.nl/asp/windsurfen/wedstrijdsurfen/ZHW/zhs9april.asp) is alleen het verslag bewaard. Op 27 augustus staan alleen de totalen en niet de races | invoeren |
| NK Formula 2011, Hoorn (14 mei) | 28 surfers met het totaal na vijf races. In Almere was er daarvoor te weinig wind, dus deze stand is ook de uitslag van Hoorn ([verslag](https://www.windsurfing.nl/index.php/windsurf-nieuws/1520-verslag-nk-windsurfen-in-hoorn)). De pagina staat in `local-only/bronnenonderzoek-2026-12-05/wayback/`, bestand `20110921142250_...ix_332...` | invoeren als stop |
| NK Course 2011 na drie stops | [tussenstand](https://web.archive.org/web/20110809021533/http://www.nkwindsurf.nl/nkw10_FE/index.php?ax=900&dx=100&ix=6&lx=31&xx=1) met 34 surfers. Van de einduitslag zijn alleen de podiums bekend. De slalomlijst van Hoorn breekt in de bewaarde pagina af bij plek 23 | als tussenstand, of laten |
| WAVES Invitational Grand Prix Texel 2019 (foil) | 17 surfers met punten, op uitnodiging, met buitenlandse deelnemers. [Bron](https://ridersguide.nl/fransman-goyard-aan-de-leiding/) | Max beslist |
| NK IJssurfen 2009 | 42 namen met voorronde en finale. [Bron](https://web.archive.org/web/20101128172941/http://the-mission.eu/mission_IFE/index.php?dx=310&ax=900&ix=27&lx=1&xx=) | Max beslist of ijssurfen in het archief hoort |

Niet bruikbaar:

- Grote Prijs van Aalsmeer 2012: alleen de eerste drie per klasse, en volgens de reacties eronder kloppen die niet ([pagina](https://web.archive.org/web/20121031145917/http://www.wsca.nl/website/archives/1226)).
- NK Masters 2000: de pagina verwijst naar vijf uitslagen, maar die staan niet in de lijst van de Wayback Machine. Hetzelfde geldt voor Zuid-Holland Windsurfing van 9 april 2000.
- ONK Kona One 2014: alleen een top 10.

## Verslagen van wedstrijden zonder pagina

Van deze wedstrijden is een verslag gevonden, maar er staat geen uitslag in het archief. Ze hebben daarom geen pagina op de site. Max beslist of er pagina's komen met alleen een verhaal, met erbij dat de uitslag ontbreekt.

- Ronde om Texel: [2004](https://www.windsurfing.nl/index.php/windsurf-nieuws/1034-de-ronde-van-texel-2004-v15-1034), [2016 (met uitslag, zie hierboven)](https://www.windsurfing.nl/index.php/windsurf-nieuws/1833-amado-vrieswijk-snelste-windsurfer-rond-texel)
- Grote Prijs van Aalsmeer: [2006](https://www.windsurfing.nl/index.php/windsurf-nieuws/1192-ron-ruiter-wint-grote-prijs-aalsmeer), [2010](https://www.windsurfing.nl/index.php/windsurf-nieuws/1363-dirk-doppenberg-wint-grote-prijs-van-aalsmeer), [2011](https://web.archive.org/web/20111005155037/http://www.wsca.nl/website/archives/900), [2016](https://web.archive.org/web/20161021212211/http://dfws.nl/675-2/), [2018](https://www.windsurfing.nl/index.php/windsurf-nieuws/3005-aspirant-olympisch-windsurfer-kiran-badloe-wint-grote-prijs-aalsmeer), [2019](https://web.archive.org/web/20200921161931/http://wsca.nl/nieuws/wedstrijden/109-gpa-2019-weer-groot-succes)
- NK 2010: [Almere, te weinig wind](https://ridersguide.nl/wind-net-niet-voldoende-voor-nk-windsurfen-almere/), [augustus](https://ridersguide.nl/dennis-littel-overheerst-op-yoghoyogho-nk-windsurfen/), [de kampioenen](https://www.windsurfing.nl/index.php/windsurf-nieuws/668-nederlands-kampioenen-windsurf-2010-bekend-v15-668)
- NK 2011: [Almere](https://www.windsurfing.nl/index.php/windsurf-nieuws/1499-weinig-wind-op-het-nk-windsurf-almere), [Hoorn](https://www.windsurfing.nl/index.php/windsurf-nieuws/1520-verslag-nk-windsurfen-in-hoorn), [Hoorn (Ridersguide)](https://ridersguide.nl/mooi-en-gevarieerd-weekeinde-in-yoghoyogho-nk-windsurf/), [Grevelingen](https://www.windsurfing.nl/index.php/windsurf-nieuws/1542-adri-keet-wint-nk-windsurf-wedstrijd-op-de-grevelingen), [voorlaatste stop](https://ridersguide.nl/veel-wind-bij-voorlaatste-tourstop-nk-windsurf/), [finale](https://ridersguide.nl/mooie-najaarsfinale-van-het-nk-windsurf-2011/)
- NK 2013: [aftrap](https://www.windsurfing.nl/index.php/windsurf-nieuws/1705-spannende-aftrap-nk-formula-en-nvw-tour-2013), [eerste wedstrijd](https://web.archive.org/web/20190723180004/http://www.exventure.nl/littel-komt-bij-eerste-wedstrijd-nk-windsurf-het-sterkst-uit-de-lange-winter/), [slalom in Lelystad](https://web.archive.org/web/20190818043554/http://www.exventure.nl/world-cup-windsurfer-peter-volwater-wint-eerste-nk-slalom-2013-in-lelystad/), [Almere](https://www.windsurfing.nl/index.php/windsurf-nieuws/1709-casper-bouman-wint-nk-windsurf-tourstop-almere), [september](https://ridersguide.nl/dennis-littel-wint-nk-windsurf/), [laatste weekend afgelast](https://web.archive.org/web/20190818053505/http://www.exventure.nl/extreem-weer-noodzaakt-nk-windsurfen-tot-cancellen-laatste-weekeinde/), [de kampioenen](https://www.windsurfing.nl/index.php/windsurf-nieuws/1736-nk-2013)
- NK Course 2014: [Grevelingendam](https://www.windsurfing.nl/index.php/windsurf-nieuws/1759-zonnige-start-fruit-to-go-nk-windsurfen-2014-op-grevelingendam), [Stavoren](https://web.archive.org/web/20190818044101/http://www.exventure.nl/nk-windsurfen-brengt-op-de-valreep-nog-resultaat-in-stavoren/), [vooruitblik op de finale](https://web.archive.org/web/20190818051304/http://www.exventure.nl/finale-nk-windsurf-race-lelystad-dennis-littel-gaat-voor-tiende-titel-op-rij/)
- NK Masters 2000: [de vijf wedstrijden](https://web.archive.org/web/20001019112320/http://knwv.nl/asp/windsurfen/wedstrijdsurfen/nkmasters2000.asp)
- NK Wave: [2006](https://www.windsurfing.nl/index.php/windsurf-nieuws/1180-ben-van-der-steen-wint-nk-wave-2006), [2007](https://www.windsurfing.nl/index.php/windsurf-nieuws/1288-nikaj-droop-en-femke-van-der-valk-winnen-nk-wave), [2015](https://www.windsurfing.nl/index.php/windsurf-nieuws/1819-nederlands-kampioenen-windsurfen-2015)
- NK Freestyle: [2009](https://www.windsurfing.nl/index.php/windsurf-nieuws/553-uitslag-nk-freestyle-2009-v15-553), [2010, eerste wedstrijd](https://www.windsurfing.nl/index.php/windsurf-nieuws/784-verslag-yogho-yogho-nk-freestyle-tour), [2010, de kampioenen](https://www.windsurfing.nl/index.php/windsurf-nieuws/677-nederlands-kampioenen-freestyle-bekend-v15-677), [2012](https://www.windsurfing.nl/index.php/windsurf-nieuws/1673-nederlands-kampioenschap-freestyle-windsurfen-ongekend-niveau)
- NK Speed: [2007](https://www.windsurfing.nl/index.php/windsurf-nieuws/1291-peter-de-wit-wint-go-fast-nk-speed)
- NK Foil en Raceboard: [2021, Aalsmeer](https://web.archive.org/web/20210729020859/https://www.wedstrijdsurfen.nl/?fbclid=IwAR3I_AfPgjufdcbrudNA06dEwy5mqwTj-O_wwsCNhsOQekWH7sELYJhHzMI&cff_ppca_check_notice_dismiss=0)
- ONK Kona One: [2014](https://www.windsurfing.nl/index.php/windsurf-nieuws/1796-kona-one-klasse-wordt-volwassen-met-eerste-onk)
- iQFOiL jeugd in Almere: [2020](https://web.archive.org/web/20201130162158/https://www.wedstrijdsurfen.nl/?dx=310&ax=900&ix=650&px=100&lx=31&tx=1&xx=1)
- The Real Trip: [2005](https://www.windsurfing.nl/index.php/windsurf-nieuws/1065-real-trip-2005), [2009](https://www.windsurfing.nl/index.php/windsurf-nieuws/542-real-trip-2009-v15-542), [2010](https://www.windsurfing.nl/index.php/windsurf-nieuws/834-verslag-realtrip-2010), [2012](https://ridersguide.nl/veel-wind-kitesurf-en-sup-actie-tijdens-geslaagde-real-trip-makkum-2/), [2014](https://www.windsurfing.nl/index.php/windsurf-nieuws/1791-the-realtrip-is-terug-en-hoe), [2015](https://www.windsurfing.nl/index.php/windsurf-nieuws/1818-the-real-trip-2015), [2016](https://www.windsurfing.nl/index.php/windsurf-nieuws/1836-the-realtrip-2016), [2017](https://web.archive.org/web/20190717062325/https://www.therealtrip.nl/nieuws/3250/Thank+you+all+%21%21%21), [2018](https://web.archive.org/web/20211019062957/https://www.therealtrip.nl/nieuws/3309/2018+Bedankt+en+tot+volgend+jaar+%21%21%21)
- The Mission en Mission XL: [2005](https://www.windsurfing.nl/index.php/windsurf-nieuws/1058-the-mission-2nd-edition-was-groots), [2008, kort](https://www.windsurfing.nl/index.php/windsurf-nieuws/1318-mission-magazine-2008), [XL 2011](https://www.windsurfing.nl/index.php/windsurf-nieuws/1566-missionxl-2011-zeer-geslaagd), [XL 2012](https://www.windsurfing.nl/index.php/windsurf-nieuws/1669-missionxl-2012-sneak-preview)
- Dutch Youth Regatta en ONK Techno 293: [2012](https://techno293.org/2012/05/23/dutch-youth-regatta-2012-report/), [2013](https://techno293.org/2013/05/17/strong-winds-at-dutch-youth-regatta-2013/), [2013 (Windsurfing.nl)](https://www.windsurfing.nl/index.php/windsurf-nieuws/1706-heftige-nederlandse-kampioenschappen-bic-techno-en-rs-x-youth)
- North Sea Cup Brouwersdam: [2010](https://techno293.org/2010/04/29/north-sea-cup-brouwersdam/)
- DAM-X: [2025, zonder wind](https://ridersguide.nl/windsurffestival-dam-x/)
- Almere Eilandrace: [2016](https://web.archive.org/web/20161021214320/http://dfws.nl/fantastisch-weer-bij-eilandrace/), [2017](https://web.archive.org/web/20180901112417/http://dfws.nl/2-tot-18-knopen-tijdens-almere-eilandrace/)
- Tjeukemeer Cup: [juli 2016](https://web.archive.org/web/20161021212142/http://dfws.nl/witteveen-wint-1e-tjeukemeer-cup/), [september 2016](https://web.archive.org/web/20161021212636/http://dfws.nl/weinig-wind-bij-tjeukemeerrace/)
- Regiocup Noord: [26 september 2004, een andere dag dan de uitslag van het Tjeukemeer in het archief](https://web.archive.org/web/20050214145916/http://www.windsurfers.nl/forum/viewtopic.php?p=177&amp)
- Kampioenschap Zuid-Holland: [2004, eerste wedstrijd](https://www.windsurfing.nl/index.php/windsurf-nieuws/993-marco-kraayenzank-wint-1e-wedstrijd-kampioenschap-zh-windsurfing-v15-993), [2004, tweede wedstrijd](https://www.windsurfing.nl/index.php/windsurf-nieuws/1000-robbert-jan-van-velzen-wint-2e-wedstrijd-kamp-zh-windsurfing-v15-1000)
- Holland Windsurfing Serie: [Aalsmeer, 4 september 2011](https://web.archive.org/web/20111003154005/http://www.wsca.nl/website/archives/805)
- EK Division II: [Heeg 2019](https://internationalwindsurfing.com/2019/06/04/a-great-time-for-all-at-the-dii-european-championships/)
- Overige: [Gaastra Challenge 2003](https://www.windsurfing.nl/index.php/windsurf-nieuws/932-verslag-gaastra-challenge-2003-v15-932), [Naish Wave Challenge 2004](https://www.windsurfing.nl/index.php/windsurf-nieuws/1037-naish-wave-challenge-2004-v15-1037), [Return of the Super-8, 2007](https://www.windsurfing.nl/index.php/windsurf-nieuws/1271-teade-de-jong-wint-return-of-the-super-8), [Naish Wavemasters 2009](https://www.windsurfing.nl/index.php/windsurf-nieuws/550-extreme-condities-tijdens-de-naish-wavemasters-v15-550), [Speed Trophy Bad Hoophuizen 2010](https://www.windsurfing.nl/index.php/windsurf-nieuws/627-verslag-fsmspeed-trophy-bad-hoophuizen-v15-627), [Gaastra Grand Slam 2010](https://www.windsurfing.nl/index.php/windsurf-nieuws/637-verslag-gaastra-grand-slam-16-mei-v15-637)

Van The Mission 2007, 2009 en 2010 zijn alleen aankondigingen gevonden ([2007](https://www.windsurfing.nl/index.php/windsurf-nieuws/1279-the-mission-4th-edition-komt-er-aan), [2009](https://www.windsurfing.nl/index.php/windsurf-nieuws/709-6de-editie-the-mission), [2010](https://www.windsurfing.nl/index.php/windsurf-nieuws/663-the-mission-2010-the-final-edition-v15-663)).

Voor een deel van deze wedstrijden bestaat al een map in `archive/`, zonder uitslag: The Mission 2005 tot en met 2010, The Mission XL 2012, The Real Trip 2018, Grote Prijs van Aalsmeer 2012 en DAM-X 2025.

## Wedstrijden zonder verhaal

Bij deze 114 wedstrijden is in de doorzochte bronnen geen bruikbaar verslag gevonden. Er is bewust geen tekst gemaakt uit alleen de uitslag.

- **Holland Windsurfing Serie** (32): `holland-windsurfing-serie-2008-0831`, `holland-windsurfing-serie-2008-0907`, `holland-windsurfing-serie-2009-0405`, `holland-windsurfing-serie-2009-0419`, `holland-windsurfing-serie-2009-0621`, `holland-windsurfing-serie-2009-0705`, `holland-windsurfing-serie-2009-0913`, `holland-windsurfing-serie-2009-0927`, `holland-windsurfing-serie-2009-1025`, `holland-windsurfing-serie-2010-0328`, `holland-windsurfing-serie-2010-0411`, `holland-windsurfing-serie-2010-almere`, `holland-windsurfing-serie-2010-leidschendam`, `holland-windsurfing-serie-2010-reeuwijk`, `holland-windsurfing-serie-2011-0522`, `holland-windsurfing-serie-2014`, `holland-windsurfing-serie-2015`, `holland-windsurfing-serie-2016-0410`, `holland-windsurfing-serie-2016-0516`, `holland-windsurfing-serie-2016-0605`, `holland-windsurfing-serie-2016-0612`, `holland-windsurfing-serie-2016-0828`, `holland-windsurfing-serie-2016-0904`, `holland-windsurfing-serie-2016-0925`, `holland-windsurfing-serie-2016-1009`, `holland-windsurfing-serie-2016`, `holland-windsurfing-serie-2025-0601`, `holland-windsurfing-serie-2025-0622`, `holland-windsurfing-serie-2025-0921`, `holland-windsurfing-serie-2025-1026`, `holland-windsurfing-serie-2026-0329`, `holland-windsurfing-serie-2026-0628`
- **NK Course** (10): `nk-course-1999`, `nk-course-2009-stop1`, `nk-course-2016-stop1`, `nk-course-2016-stop2`, `nk-course-2018-stop1`, `nk-course-2018-stop2`, `nk-course-2018-stop3`, `nk-course-2018-stop4`, `nk-course-2019`, `nk-course-2026`
- **Windsurfer LT Jaarprijs** (8): `windsurfer-lt-jaarprijs-2023-0402`, `windsurfer-lt-jaarprijs-2024-0414`, `windsurfer-lt-jaarprijs-2024-0520`, `windsurfer-lt-jaarprijs-2024-0602`, `windsurfer-lt-jaarprijs-2024-0623`, `windsurfer-lt-jaarprijs-2024-0825`, `windsurfer-lt-jaarprijs-2024-1027`, `windsurfer-lt-jaarprijs-2025-0511`
- **Regiocup Zuid** (7): `regiocup-zuid-2004`, `regiocup-zuid-2007`, `regiocup-zuid-2011-0918`, `regiocup-zuid-2013-0608`, `regiocup-zuid-2013-0928`, `regiocup-zuid-2017-0506`, `regiocup-zuid-2017-0910`
- **Sneekweek** (5): `sneekweek-2022`, `sneekweek-2023`, `sneekweek-2024`, `sneekweek-2025`, `sneekweek-2026`
- **The Real Trip** (5): `the-real-trip-1998-0509`, `the-real-trip-1998-0912`, `the-real-trip-1999-0529`, `the-real-trip-2002`, `the-real-trip-2004`
- **Gooimeer Funcup** (4): `gooimeer-funcup-2002-0615`, `gooimeer-funcup-2002-0622`, `gooimeer-funcup-2002`, `gooimeer-funcup-2003-0621`
- **Regiocup** (4): `regiocup-2013-1019`, `regiocup-2015`, `regiocup-2019-0929`, `regiocup-2021-1031`
- **Stonedam Foil Cup** (4): `stonedam-foil-cup-2023`, `stonedam-foil-cup-2024`, `stonedam-foil-cup-2025`, `stonedam-foil-cup-2026`
- **Grote Prijs van Aalsmeer** (3): `gpa-2000`, `gpa-2001`, `gpa-2002`
- **IJspegel Trofee** (3): `ijspegel-trofee-2016`, `ijspegel-trofee-2017`, `ijspegel-trofee-2025`
- **NK Slalom** (3): `nk-slalom-2018`, `nk-slalom-2026-0613`, `nk-slalom-2026`
- **Brouwersdam Cup** (2): `brouwersdam-cup-2019-0713`, `brouwersdam-cup-2019-0901`
- **Island Race Almere** (2): `island-race-almere-2010`, `island-race-almere-2013`
- **Kleine Sneekweek** (2): `kleine-sneekweek-2023`, `kleine-sneekweek-2024`
- **North Sea Cup** (2): `north-sea-cup-2014`, `north-sea-cup-2015`
- **Regiocup Midden** (2): `regiocup-midden-2004`, `regiocup-midden-2008`
- **Regiocup Noord** (2): `regiocup-noord-2004-tjeukemeer`, `regiocup-noord-2013-0525`
- **University of Speed** (2): `university-of-speed-1998-0627`, `university-of-speed-1998-0712`
- **Clubcompetitie Surfclub Ter Aar** (1): `sta-clubcompetitie-2016-0522`
- **F2 Speedchallenge** (1): `f2-speedchallenge-2006`
- **Grevelingencup** (1): `grevelingencup-2015`
- **Kampioenschap Zuid-Holland Windsurfing** (1): `zuid-holland-windsurfing-2002`
- **NK Freestyle** (1): `nk-freestyle-2017`
- **NK RS:X** (1): `nk-rsx-2015`
- **NK Wave** (1): `nk-wave-2017`
- **Raceboard Trofee** (1): `raceboard-trofee-2013`
- **Ronde om Texel** (1): `ronde-om-texel-1996`
- **Schotsmancup** (1): `schotsmancup-2012`
- **United4** (1): `united4-2026-0418`
- **XstreamGames** (1): `xstream-games-2008`

## Open vragen aan Max

1. Mag de lange versie van het verhaal over het NK Course 2009 online? Die gebruikt een verslag waarvan de schrijver nog toestemming moet geven. Op de site staat een korte versie uit openbare bronnen.
2. Mogen de gevonden uitslagen erin (zie de tabel hierboven)?
3. Komen er pagina's voor wedstrijden met een verslag maar zonder uitslag? Advies: ja, met duidelijk erbij dat de uitslag ontbreekt.
4. Komt er bij de wedstrijden zonder verslag een korte tekst uit alleen de uitslag? Advies: nee, dat wordt snel veel van hetzelfde.
5. Komt de lijst met winnaars van de 2 Uren van Alphen vanaf 1980 ([wsvzegerplas.nl](https://wsvzegerplas.nl/2-uur-van-alphen/)) op de pagina van die reeks?
6. Naamvragen. De open koppelvragen staan in `data/people.json` onder `pending`. Drie staan daar nog niet in:
   - Taty Frans en Elton "Taty" Frans.
   - "Van Santen" bij de Grote Prijs van Aalsmeer 2009 is volgens [het verslag](https://www.windsurfing.nl/index.php/windsurf-nieuws/1340-de-grote-prijs-van-aalsmeer) Marc van Santen. Dat verslag steunt ook de open vraag dat "Vermeulen" daar Carlijn Vermeulen is.
   - "Van 't Hoff" in dezelfde uitslag is volgens dat verslag Matthijs van 't Hoff.
