# Commandocentrum

Zoekt elke ochtend naar vacatures in defensie en veiligheid en toont ze in een eigen dashboard. Er komt geen AI aan te pas: alles werkt met vaste regels die je zelf kunt aanpassen.

## Bijsturen

Het meeste gaat in het dashboard zelf, via **Instellingen** en de **Weekcheck**. Die keuzes worden versleuteld bewaard en gelden op al je apparaten.

Voor grotere veranderingen pas je een van deze bestanden aan. Klik in GitHub op het bestand, dan op het potlood, en daarna op Commit changes. Er wordt dan meteen opnieuw gezocht.

| Bestand | Wat je er regelt |
| --- | --- |
| `instellingen.json` | Onderwerpen met hun zoekwoorden, gewichten, salarisschalen, titels die afvallen, voorkeursplaatsen |
| `bronnen.json` | Welke werkgevers worden gelezen. Met `"aan": false` zet je er een uit |
| `vooruitblik.json` | Programma's die later opengaan, events en open sollicitaties |

Handige knoppen in `instellingen.json`:

| Regel | Wat het doet |
| --- | --- |
| `onderwerpen` → `waarde` | Van 0 tot 1: hoe hoog een onderwerp op de lijst komt |
| `titel_regels` | Titels met een patroon naar een ander onderwerp verplaatsen |
| `overheid` | Welke functies bij de overheid door mogen, en welke afdelingen extra punten krijgen |
| `rijk_werkgevers` | Welke onderdelen van het Rijk meedoen |
| `beleid_alleen_met` | Beleidsbanen komen alleen door als de titel of de taken hierover gaan |
| `zware_functies` | Banen die meer dan 3 jaar ervaring vragen tonen bij `privaat`, `alles` of `nergens` |
| `plaatsen_dichtbij`, `plaatsen_voorkeur`, `plaatsen_weg` | Plaatsen die hoger scoren, of juist afvallen |
| `buitenland_vanaf`, `buitenland_max`, `buitenland_aftrek`, `aftrek_vk` | Hoe streng de zeef is buiten Nederland. Met `buitenland_max` op 0 zie je niets |

Een werkgever toevoegen kan met één regel als hij een van deze systemen gebruikt:

| `via` | Herken je aan | `code` |
| --- | --- | --- |
| `greenhouse` | job-boards.greenhouse.io/**naam** | naam |
| `lever` | jobs.lever.co/**naam** | naam |
| `ashby` | jobs.ashbyhq.com/**naam** | naam |
| `workable` | apply.workable.com/**naam** | naam |
| `recruitee` | **naam**.recruitee.com | naam |
| `teamtailor`, `personio` | eigen adres | gebruik `url` |
| `kaart` | site met een sitemap.xml | gebruik `url` van de sitemap en `link` als patroon van een vacatureadres |

Zet er `"streng": true` bij voor werkgevers buiten defensie. Dan komen alleen titels door over crisis, security, geopolitiek of public affairs. Bij `"type": "cyber"` komen alleen strategie, markt en product door.

## Volglijst

`Marktkaart defensie en ruimtevaart` in `bronnen.json` volgt bedrijven die nu geen vestiging in Nederland hebben. Hun vacatures worden gelezen, en je ziet alleen wat in Nederland is. Onder `lijst` staat per vacaturesysteem de naam en de code. Onder `zonder_site` staan bedrijven zonder leesbare vacaturesite. Opent zo'n bedrijf een kantoor in Nederland, geef het dan een eigen regel.

## Hoe het werkt

1. `.github/workflows/radar.yml` start elke ochtend `python -m radar`.
2. Het script leest alle bronnen, zeeft ze en versleutelt het resultaat met `RADAR_WACHTWOORD` (AES-256, sleutel via PBKDF2).
3. De website staat op GitHub Pages en ontsleutelt alles in de browser. Zonder wachtwoord is er niets te lezen.
4. Eigen keuzes staan versleuteld op de tak `mijn`, de laatste zoekronde op de tak `data`.

Het script houdt zich aan `robots.txt`, leest rustig en slaat sites over die automatisch zoeken weigeren.

## Weekmail

Elke ronde maakt `radar/mail.py` een weekmail met de tien beste vacatures, nieuwe eerst. Die staat als `weekmail.enc` op de tak `data`, dichtgedaan met de publieke sleutel `mail_publiek` uit `instellingen.json`. Alleen wie de geheime sleutel heeft kan hem openen. Een geplande taak in Claude opent hem elke maandagochtend en stuurt hem door.

## Geheimen

| Naam | Nodig | Waarvoor |
| --- | --- | --- |
| `RADAR_WACHTWOORD` | ja | Minstens 12 tekens. Hiermee log je in op het dashboard |
| `RADAR_TOKEN` | nee | Houdt telefoon en laptop gelijk en laat de knop Zoek nu werken. Fijnmazig token met alleen toegang tot deze repo: Contents en Actions op Read and write |

## Testen

`python tests/test_site.py staat.json` opent de website op telefoon- en laptopformaat met een nagemaakte GitHub.
