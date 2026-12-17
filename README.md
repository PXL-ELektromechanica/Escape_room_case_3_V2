# Escape room case 3: Box 3 als Sparkplug B-node

**Box 3** van de escape room: de 3 puzzels van case 3 (RGB-kleurmatch, dotmatrix timing, weerstand),
in dezelfde structuur als case 1. De box draait als gewone Python en is gekoppeld aan een
**Sparkplug B-node** over MQTT (met TLS). Hij praat alleen met de **PLC**, nooit rechtstreeks met een andere box
(zie [AFSPRAKEN_BOXEN.md](AFSPRAKEN_BOXEN.md)). Alle berichten zijn **JSON**, alle tijdstempels zijn **UTC epoch (ms)**.

Geen Pi nodig: er opent een venster dat de hardware van box 3 nabootst.
De originele Pico/Wokwi-code van case 3 staat in de map `wokwi/`.

## Snel starten

```
python -m venv .venv
.venv\Scripts\activate          (Windows)   source .venv/bin/activate   (Pi/Linux)
pip install -r requirements.txt
```

**Zonder broker** (berichten verschijnen in de console):

```
python main.py --offline
```

**Met de broker**: kopieer `.env.example` naar `.env`, vul host, gebruiker en wachtwoord in en start:

```
python main.py
```

In VS Code kan het ook met **F5** (Run and Debug): kies `Box 3 (offline, zonder broker)` of
`Box 3 (met broker uit .env)`.

## Het simulatievenster

| Onderdeel (hardware)          | In het venster                                    | Toetsenbord   |
| ----------------------------- | ------------------------------------------------- | ------------- |
| Dotmatrix 4x 8x8 (MAX7219)    | rode puntjes bovenaan                             |               |
| LCD 16x2                      | groen scherm                                      |               |
| Drukknop (puzzel 2)           | rode knop DRUK (ingedrukt houden = inhouden)      | spatie        |
| Keypad 3x4                    | knoppen 0-9 \* #                                  | 0-9, \*, #    |
| Potmeters R, G, B (puzzel 1)  | 3 schuifregelaars                                 |               |
| Referentie-led, speler-led    | 2 gekleurde bollen (RGB)                          |               |
| Status-led                    | gele bol                                          |               |
| Buzzer                        | tekst, **met geluid** (vinkje "Geluid")           |               |
| Stand / Modus                 | linksboven (volgt het spel, niet klikbaar)        |               |
| Spelleider                    | knoppen Activeer, Start (PLC), Hint, Reset = zelfde als de DCMD's | |

## De puzzels

| Puzzel | Wat de spelers doen | Opgelost als |
| ------ | ------------------- | ------------ |
| 1. RGB-kleurmatch | Draai aan de potmeters R, G en B tot de speler-led dezelfde kleur heeft als de referentie-led. De status-led knippert sneller naarmate je dichterbij komt. | 3 rondes, telkens 1 s binnen ±10% per kleur |
| 2. Dotmatrix timing | Een led loopt over de matrix; druk op de drukknop als hij in de opening van de rechthoek staat. Elke keer kleiner en sneller; 3 levens per ronde. Knop langer dan 1 s inhouden = herstart. | 5 keer na elkaar raak |
| 3. Weerstand | Bouw een netwerk met de gevraagde weerstand. Simulatie: toets `1`-`8` = weerstand aan/uit, `9` = serie/parallel, `0` = alles wissen. De referentie-led kleurt groen (juist), oranje (binnen 20%) of rood. | 4 doelwaarden, telkens 2 s binnen 5%; elk onthult een cijfer |

Na puzzel 1 en 2 wacht de box op `#`. Na puzzel 3 toont het LCD de code **4 7 2 1** (voor het keypad van de
volgende box) en meldt de box in PLC-modus `Opgelost` aan de PLC. Elke puzzel heeft 3 hints (`Commands/Hint`).
De instellingen van elke puzzel staan bovenaan `codebox/puzzel1.py` … `puzzel3.py` (zelfde waarden als in case 3).

## Beheercodes (keypad)

Druk `*`, typ de cijfers en sluit af met `#` (bv. `* 1 2 3 4 #`). Tijdens een puzzel opent `*` altijd het
beheermenu. Na 10 s zonder toets sluit het beheermenu.

| Code     | Wat doet het                                  | Waar werkt het                          |
| -------- | --------------------------------------------- | --------------------------------------- |
| `*1234#` | Box actief zetten = spel starten              | INACTIEF-scherm (ook als noodstart in PLC-modus) |
| `*0000#` | Reset: terug naar INACTIEF                    | Tijdens elke puzzel en op het eindscherm |
| `*8888#` | Huidige puzzel overslaan (telt als opgelost)  | Tijdens elke puzzel                     |
| `*7777#` | Testmenu: 1 puzzel apart spelen               | INACTIEF-scherm en tijdens elke puzzel  |
| `*9999#` | Wisselen tussen LOKAAL en PLC                 | INACTIEF-scherm (keuze wordt onthouden in `instellingen_box<n>.json`) |

- **LOKAAL**: de box werkt op zichzelf. Hij start alleen met `*1234#`, negeert `Commands/Activeer` en `Commands/Start` van de PLC, en meldt `Opgelost` niet.
- **PLC**: de box werkt samen met de PLC: hij start met `Commands/Start` of `Commands/Activeer` van de PLC en meldt `Opgelost` als puzzel 3 opgelost is; `*1234#` werkt als noodstart.

De codes zelf staan in `config.py`.

## Sparkplug B

Groep `SchoolLab`, node `Box 3` (= `Box <BOX_NR>`), device `IO`.

| Bericht | Topic                                  | Richting     | Inhoud                               |
| ------- | -------------------------------------- | ------------ | ------------------------------------ |
| NBIRTH  | `spBv1.0/SchoolLab/NBIRTH/Box 3`    | box → broker | node control + systeeminfo           |
| DBIRTH  | `spBv1.0/SchoolLab/DBIRTH/Box 3/IO` | box → PLC    | `Stand`, `Modus`, `Opgelost`, `Commands/...` |
| DDATA   | `spBv1.0/SchoolLab/DDATA/Box 3/IO`  | box → PLC    | `Stand` / `Modus` / `Opgelost` bij elke wijziging |
| NDEATH  | `spBv1.0/SchoolLab/NDEATH/Box 3`    | broker (WILL)| box is offline                       |
| DCMD    | `spBv1.0/SchoolLab/DCMD/Box 3/IO`   | PLC → box    | `Commands/Activeer`, `Start`, `Reset`, `Hint` |
| NCMD    | `spBv1.0/SchoolLab/NCMD/Box 3`      | PLC → box    | `Node Control/Rebirth` = true        |

## Vier boxen en de PLC

Elke Pi krijgt in `.env` een nummer: `BOX_NR=1` t/m `4`. De naam op de broker is dan `Box 1` … `Box 4`.
De boxen praten **nooit rechtstreeks met elkaar**, alles loopt via de **PLC (Beckhoff)**:

```
Box 1 --DDATA "Opgelost" = true--> PLC --DCMD "Commands/Activeer"--> Box 2 --> ... --> Box 4
```

In PLC-modus: is puzzel 3 opgelost, dan stuurt de box `Opgelost` = true (DDATA op zijn eigen topic, QoS 1).
De PLC stuurt dan `Commands/Activeer` naar de volgende box. Box 4 is de laatste en toont "Escape voltooid!".
In LOKAAL-modus werkt de box op zichzelf en meldt hij niets aan de PLC.
De volledige afspraak voor de andere groepen en de PLC staat in [AFSPRAKEN_BOXEN.md](AFSPRAKEN_BOXEN.md).

**Testen zonder echte PLC**: `python plc_sim.py` (of in VS Code **Test: PLC-sim + box 3 + box 4 (met broker)**).
De PLC-simulator toont per box online / Stand / Modus / Opgelost, stuurt `Opgelost` automatisch door naar de
volgende box en heeft per box knoppen voor Start, Activeer, Hint en Reset.

## Voor wie de PLC programmeert (Beckhoff / TwinCAT)

De boxen en de PLC praten **niet rechtstreeks** met elkaar: ze verbinden elk met **dezelfde broker** (HiveMQ).
Ze werken alleen samen als de PLC **exact** dezelfde topics en JSON gebruikt als hieronder. MQTT vergelijkt
letterlijk: hoofdletters, de **spatie** in `Box 1` en `Commands/` moeten precies kloppen (`box1` of `Box_1`
is voor de broker een ander topic, en dan komt er niets aan).

### 1. Verbinden met de broker

| Instelling | Waarde                                                                                 |
| ---------- | -------------------------------------------------------------------------------------- |
| Host       | dezelfde HiveMQ-host als de boxen (bv. `xxxxxxxx.s1.eu.hivemq.cloud`)                   |
| Poort      | `8883` (MQTT over TLS)                                                                  |
| TLS        | aan (CA-certificaat van de broker instellen in `FB_IotMqttClient`)                     |
| Login      | dezelfde gebruiker/wachtwoord als afgesproken (aangemaakt in HiveMQ *Access Management*) |
| Client-ID  | **uniek**, bv. `PLC_Case3` (nooit dezelfde als een box)                                 |

TwinCAT: functie **TF6701 IoT Communication**, bibliotheken `Tc3_IotBase` (MQTT) en `Tc3_JsonXml` (JSON).
Ter info: een browser (MQTTX web, HiveMQ-webclient) gebruikt bij HiveMQ poort `8884` (WebSocket), de PLC niet.

### 2. Abonneren (de PLC luistert)

| Topic                              | Wat zit erin                                                |
| ---------------------------------- | ----------------------------------------------------------- |
| `spBv1.0/SchoolLab/DDATA/+/IO`     | **verplicht**: `Stand`, `Modus` en `Opgelost` van elke box   |
| `spBv1.0/SchoolLab/DBIRTH/+/IO`    | begintoestand van een box bij het opstarten                  |
| `spBv1.0/SchoolLab/NBIRTH/+`       | box is online                                                |
| `spBv1.0/SchoolLab/NDEATH/+`       | box is offline (na ±33 s zonder contact, of meteen bij afsluiten) |

Het 4e deel van het topic is de box: `spBv1.0/SchoolLab/DDATA/Box 2/IO` komt van **Box 2**.

### 3. Wat de boxen sturen (de PLC leest dit)

Voorbeeld van een DDATA van een box (er kunnen 1 of meer metrics in de lijst staan):

```json
{ "timestamp": "1794320083078",
  "metrics": [
    { "name": "Opgelost", "timestamp": "1794320083078", "datatype": 11, "booleanValue": true }
  ] }
```

| `name`     | Waarde in       | Betekenis                                               |
| ---------- | --------------- | ------------------------------------------------------- |
| `Stand`    | `intValue`      | `1` = box actief (spel bezig), `0` = INACTIEF            |
| `Modus`    | `stringValue`   | `"PLC"` = luistert naar de PLC, `"LOKAAL"` = negeert de PLC |
| `Opgelost` | `booleanValue`  | `true` = box opgelost, `false` = na reset / nieuw spel   |

Let op: `timestamp` en `seq` staan als **tekst** tussen aanhalingstekens (bv. `"seq": "0"`). Zoek een metric
op zijn `name`, niet op zijn plaats in de lijst.

### 4. Wat de PLC stuurt (de boxen lezen dit)

Topic: `spBv1.0/SchoolLab/DCMD/Box <n>/IO`, met **QoS 1**, bv. `spBv1.0/SchoolLab/DCMD/Box 2/IO`.

```json
{ "metrics": [{ "name": "Commands/Activeer", "datatype": 11, "booleanValue": true }] }
```

| `name`              | Wanneer stuurt de PLC dit                        | Wat doet de box                                  |
| ------------------- | ------------------------------------------------ | ------------------------------------------------ |
| `Commands/Start`    | spelleider start het spel (meestal naar Box 1)   | box wordt actief (alleen in modus PLC)           |
| `Commands/Activeer` | `Box n` meldde `Opgelost` = `true` → naar `Box n+1` | box wordt actief (alleen in modus PLC)        |
| `Commands/Reset`    | spelleider                                       | alleen **die** box terug naar INACTIEF           |
| `Commands/Hint`     | spelleider                                       | volgende hint op het scherm van de box           |

Een `timestamp` meesturen mag, maar hoeft niet. `"booleanValue"` moet altijd `true` zijn.
De box antwoordt met een DDATA waarin hetzelfde commando op `false` staat (bevestiging, mag de PLC negeren).

### 5. De logica in de PLC

1. Per box (1 t/m 4) bijhouden: online, `Stand`, `Modus`, `Opgelost`.
2. Komt er een **DDATA** van `Box n` met `Opgelost` van `false` naar `true` (stijgende flank), stuur dan
   `Commands/Activeer` naar `Box n+1`. Bij `Box 4` is de escape voltooid: niets meer sturen.
3. Reageer **niet** op `Opgelost` = `true` in een **DBIRTH** (dat is een herstart van de box, geen nieuwe oplossing).
4. Staat een box in `Modus` = `"LOKAAL"`, dan negeert hij de PLC. Dat is zo bedoeld (de spelleider zet hem
   op het keypad met `*9999#` terug op PLC).

### 6. Controlelijst

- [ ] Zelfde host, poort `8883`, TLS aan, zelfde login, eigen client-ID
- [ ] Abonnement op `spBv1.0/SchoolLab/DDATA/+/IO`
- [ ] Leest `"name": "Opgelost"` + `"booleanValue"` uit de lijst `metrics`
- [ ] Stuurt naar `spBv1.0/SchoolLab/DCMD/Box <n>/IO` (met spatie, hoofdletter B, device `IO`)
- [ ] Metric-namen exact: `Commands/Start`, `Commands/Activeer`, `Commands/Reset`, `Commands/Hint`
- [ ] `"datatype": 11` en `"booleanValue": true`, QoS 1
- [ ] Alleen op een **stijgende flank** van `Opgelost` in een **DDATA** de volgende box activeren
- [ ] `plc_sim.py` staat **uit** als de echte PLC draait (anders krijgt de volgende box 2x `Activeer`)

### 7. Testen

1. Start de echte PLC en minstens 2 boxen (bv. deze box als `Box 3` en een tweede met `BOX_NR=4`), allemaal
   in modus **PLC**.
2. Kijk mee met MQTTX of de HiveMQ-webclient op `spBv1.0/SchoolLab/#`.
3. PLC stuurt `Commands/Activeer` (of `Commands/Start`) naar `Box 3` → box 3 start, DDATA `Stand` = 1.
4. Los box 3 op (snel: 3x `*8888#`) → DDATA `Opgelost` = true → de PLC moet meteen een
   DCMD `Commands/Activeer` sturen op `.../DCMD/Box 4/IO` → box 4 start.

Werkt iets niet, vergelijk dan in MQTTX het topic en de JSON die de PLC stuurt letter voor letter met hierboven.
De Python-versie van deze logica staat in `plc_sim.py` (functies `_handle` en `_box_solved`): handig als voorbeeld.

## Metrics

- **Stand**: `1` = box actief (spel bezig), `0` = INACTIEF.
- **Modus**: `"LOKAAL"` of `"PLC"`.
- **Opgelost**: `true` = alle puzzels opgelost (alleen in PLC-modus gemeld); `false` na een reset of bij een nieuw spel.
- **WILL / offline-alarm**: keepalive is 15 s, de broker stuurt de NDEATH na ongeveer **30-35 s** zonder
  communicatie (gemeten: 33 s). Bij netjes afsluiten stuurt de box zelf meteen een NDEATH.

Tip: abonneer je in MQTT Explorer op `spBv1.0/SchoolLab/#` om alles te zien.

**Commando's** (DCMD, telkens met `"datatype": 11, "booleanValue": true`):

| Metric              | Wat er gebeurt                                           |
| ------------------- | -------------------------------------------------------- |
| `Commands/Activeer` | PLC: vorige box is opgelost, box activeren (alleen in PLC-modus) |
| `Commands/Start`    | PLC/spelleider: box activeren (alleen in PLC-modus)      |
| `Commands/Reset` | Terug naar INACTIEF                                         |
| `Commands/Hint`  | Volgende hint van de huidige puzzel op het LCD (max. 3)     |

```json
{ "metrics": [{ "name": "Commands/Start", "datatype": 11, "booleanValue": true }] }
```

**Rebirth vragen** (NCMD):

```json
{ "metrics": [{ "name": "Node Control/Rebirth", "datatype": 11, "booleanValue": true }] }
```

## Bestanden

| Bestand / map        | Wat doet het                                                                |
| -------------------- | --------------------------------------------------------------------------- |
| `main.py`            | Startpunt: venster + spel + Sparkplug-node                                  |
| `config.py`          | Instellingen, metric-namen, beheercodes, boxnummer                         |
| `node.py`            | MQTT, births, commando's van de PLC, Stand/Modus/Opgelost-data              |
| `plc_sim.py`         | PLC-simulator om te testen zonder echte Beckhoff-PLC                        |
| `gpio_io.py`         | Detecteert of er een echte Pi (RPi.GPIO) is                                 |
| `system_info.py`     | Hardware-info voor de NBIRTH                                                |
| `codebox/`           | De puzzels van box 3 (case 3) in Python + simulatievenster                  |
| `wokwi/`             | Originele code van case 3 (Pico/Wokwi, MicroPython + `diagram.json`)       |
| `core/`              | Sparkplug B-bibliotheek van [Eclipse Tahu](https://github.com/eclipse/tahu) |
| `.env`               | Je eigen logingegevens (niet in git!)                                       |

## Verschil met de Sparkplug B-demo

Dit project is gebouwd op de **Sparkplug-B-Python-demo**. De structuur is dezelfde gebleven:
`main.py` start alles, `config.py` bevat de instellingen, `node.py` doet MQTT + Sparkplug, `core/` is de
Tahu-bibliotheek en alle berichten zijn nog altijd **JSON**. Daarbovenop zijn de Code Box en het
simulatievenster toegevoegd.

**Ongewijzigd uit de demo:** `core/` (alle bestanden), `system_info.py`, `requirements.txt`.

**Aangepast:**

| Bestand          | Demo                                                    | Code Box                                                                                                                                                                    |
| ---------------- | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `main.py`        | GPIO instellen, node starten, wachten op Ctrl+C          | Simulatievenster + spel (`codebox/game.py`) + node, elk in een eigen thread; optie `--offline`                                                                              |
| `config.py`      | Groep `SchoolLab`, node `Python Raspberry Pi`, GPIO-pinnen `Inputs/a-d` en `Outputs/e-h`, keepalive 60 s, `.env` verplicht bij het opstarten | Groep `SchoolLab`, node `Box <BOX_NR>` (uit `.env`), metric-namen (`Stand`, `Modus`, `Commands/...`), beheercodes, keepalive 15 s; `.env` wordt pas gecontroleerd als je met de broker verbindt |
| `node.py`        | Births met `Inputs/...`/`Outputs/...`; een DCMD zet een uitgang | Births met `Stand`, `Modus` en `Commands/...`; een DCMD wordt doorgegeven aan het spel en bevestigd met `false`. Extra: offline-modus, status in het venster, opnieuw verbinden, zelf een NDEATH sturen bij netjes stoppen, juiste tijdstempel per metric, `publish_stand`, `publish_mode`, `publish_opgelost` |
| `gpio_io.py`     | Volledige GPIO-laag + simulatieconsole (`a`-`d` typen)   | Alleen nog detectie of er een echte Pi is; de simulatie gebeurt in `codebox/sim_gui.py`                                                                                     |
| `.env.example`   | Host, poort, gebruiker, wachtwoord                       | Ook `BOX_NR` (1 t/m 4)                                                                                                                                                      |
| `.vscode/settings.json` | Alleen `core/` als zoekpad                        | Ook de `.venv` als standaard-interpreter                                                                                                                                    |

**Nieuw (niet in de demo):** `codebox/` (puzzels, spelverloop, simulatievenster), `wokwi/` (originele
Wokwi-code), `plc_sim.py` (PLC-simulator), `.vscode/launch.json` (F5-configuraties), `STAPPENPLAN.md` en `AFSPRAKEN_BOXEN.md`.

## Nog te doen voor de echte Pi

- Hardware-drivers voor de Pi (MAX7219 via SPI, LCD via I2C, ADS1115 voor de potmeters en de weerstandsmeting,
  keypad, drukknop en RGB-leds via GPIO) als een "board" met dezelfde functies als `codebox/sim_gui.py`
  (zie de uitleg bovenaan `codebox/hw.py`). De drivers en pinnen van case 3 bestaan al: `wokwi/drivers.py`,
  `wokwi/hardware.py` en `wokwi/instellingen.py`; de Pi-versie (`pi_hw.py`) staat op de branch `main`.
- Puzzel 3 gebruikt nu de simulatie (keypad). De echte meting met de ADS1115 staat in `wokwi/puzzel3.py` (functie `meet`).
- Standaard Sparkplug-hosts (zoals Ignition) verwachten binaire protobuf. Deze demo gebruikt JSON.
