# Stappenplan box 3: opstarten, testen en aanpassen

## A. Eenmalig: klaarzetten op een nieuwe pc

Op deze pc is dit al gebeurd. Op een andere pc (of na een nieuwe clone) doe je het één keer.

1. Installeer **Python**, **VS Code** (met de extensie *Python*) en **GitHub Desktop**.
2. Clone in GitHub Desktop de repository **Escape_room_case_1**.
3. Open in VS Code: **File → Open Folder… → `Documents\GitHub\Escape_room_case_1`**.
4. Open een terminal (**Terminal → New Terminal**) en typ één voor één:
   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   copy .env.example .env
   ```
5. Open `.env` en vul de broker in. Voor de publieke testbroker:
   ```
   MQTT_HOST=broker.emqx.io
   MQTT_PORT=8883
   MQTT_USERNAME=Test
   MQTT_PASSWORD=iets
   BOX_NR=3
   ```
   (`broker.emqx.io` vraagt geen login, maar de velden mogen niet leeg zijn.)
   `BOX_NR` is het nummer van deze box: **3**. De naam op de broker wordt dan `Box 3`. Gebruik dezelfde broker als de andere boxen en de PLC.

## B. Elke keer: opstarten en testen

### 1. Box 3 starten

1. Open in VS Code de map **Escape_room_case_1**.
2. Druk op **Ctrl+Shift+D** (Run and Debug).
3. Kies bovenaan in de keuzelijst:
   - **Box 3 (met broker uit .env)**: echt via de broker, of
   - **Box 3 (offline, zonder broker)**: berichten alleen in de terminal.
4. Druk op **F5**. Het venster van box 3 opent.
   Rechtsboven moet staan: `MQTT: verbonden met broker.emqx.io`.

Stoppen: venster sluiten, of in VS Code op het rode vierkantje ■ klikken.

### 2. MQTTX openen (de spelleider)

1. Ga naar **mqttx.app/web-client**.
2. Eerste keer: klik **Try public broker** (wss, poort **8084**, path `/mqtt`).
   Daarna staat de verbinding in de lijst: klik erop en **Connect**.
3. **+ New Subscription** → topic `spBv1.0/SchoolLab/#` → **Confirm**.

Laadt `mqttx.app` niet (op het schoolnetwerk vindt de DNS dit adres niet)? Gebruik dan de
**HiveMQ-webclient** (www.hivemq.com/demos/websocket-client): host `broker.emqx.io`, poort `8084`, SSL aan.
Of installeer MQTTX als programma via github.com/emqx/MQTTX/releases.

**Geen echte PLC?** Start ook de **PLC-simulator** (`plc_sim.py`, of in VS Code **PLC-simulator (met broker)**).
Die doet wat de Beckhoff-PLC moet doen: `Opgelost` van een box doorsturen als `Commands/Activeer` naar de volgende box.

### 3. Testen

| Test                | Wat je doet                                                                 | Wat je moet zien                                         |
| ------------------- | --------------------------------------------------------------------------- | -------------------------------------------------------- |
| Opstarten           | Box 3 starten                                                               | LCD "Box INACTIEF"; in MQTTX **NBIRTH** + **DBIRTH** met `Stand` = 0 |
| Starten (LOKAAL)    | Keypad: `*1234#`                                                            | Spel start, **DDATA** `Stand` = 1                        |
| Starten (PLC)       | Eerst `*9999#` (modus PLC), dan in MQTTX `Commands/Start` publiceren        | **DDATA** `Modus` = "PLC", daarna spel start en `Stand` = 1 |
| Hint                | In MQTTX `Commands/Hint` publiceren (of knop **Hint**)                      | Hint op het LCD (max. 3 per puzzel)                      |
| Puzzel overslaan    | Keypad: `*8888#`                                                            | "Overgeslagen!" en het cijfer van die puzzel             |
| Testmenu            | Keypad: `*7777#`, dan `1`-`3` (puzzel)                                       | Alleen die puzzel; daarna terug naar INACTIEF            |
| Reset               | Keypad `*0000#`, of in MQTTX `Commands/Reset` (of knop **Reset**)           | "RESET naar INACTIEF", **DDATA** `Stand` = 0             |
| Offline-alarm (WILL)| In VS Code op ■ klikken (hard stoppen)                                      | **NDEATH** in MQTTX                                      |
| Geluid              | Vinkje **Geluid** in het venster                                            | Buzzer hoorbaar via je luidsprekers                      |
| Geactiveerd door de PLC | In MQTTX `Commands/Activeer` publiceren (of knop **Activeer (vorige box)**) | Spel start in PLC; in LOKAAL "Activeer genegeerd" |
| Opgelost melden     | Modus PLC, box oplossen (of 3x `*8888#`)                                    | In MQTTX een **DDATA** op `.../DDATA/Box 3/IO` met `Opgelost` = true (géén DCMD naar box 4) |
| Opgelost in LOKAAL  | Modus LOKAAL, box oplossen                                                  | LCD "Escape voltooid!", **geen** `Opgelost` in MQTTX     |
| PLC + box 3 + box 4 | Ctrl+Shift+D → **Test: PLC-sim + box 3 + box 4 (met broker)** → F5          | Drie vensters; los box 3 op (modus PLC): de PLC-sim toont "Box 3 opgelost -> Box 4 activeren" en box 4 start |

**Een commando publiceren in MQTTX** (onderaan, formaat **JSON**):

- Topic: `spBv1.0/SchoolLab/DCMD/Box 3/IO`
- Payload (vervang `Start` door `Activeer`, `Reset` of `Hint`):
  ```json
  { "metrics": [{ "name": "Commands/Start", "datatype": 11, "booleanValue": true }] }
  ```

**Beheercodes** (keypad: `*`, cijfers, `#`; na 10 s zonder toets sluit het menu):

| Code     | Wat doet het                                  | Waar werkt het                          |
| -------- | --------------------------------------------- | --------------------------------------- |
| `*1234#` | Box actief zetten = spel starten              | INACTIEF-scherm (ook noodstart in PLC-modus) |
| `*0000#` | Reset: terug naar INACTIEF                    | Tijdens elke puzzel en op het eindscherm |
| `*8888#` | Huidige puzzel overslaan (telt als opgelost)  | Tijdens elke puzzel                     |
| `*7777#` | Testmenu: 1 puzzel apart spelen               | INACTIEF-scherm en tijdens elke puzzel  |
| `*9999#` | Wisselen tussen LOKAAL en PLC                 | INACTIEF-scherm (keuze wordt onthouden) |

**Offline-melding (NDEATH) testen**

De NDEATH zie je **niet** in de terminal van de box (die is dan al weg), maar in **MQTTX**
onder `spBv1.0/SchoolLab/NDEATH/Box 3`. Zet in MQTTX de lijst op **Received** zodat je hem makkelijk vindt.

| Test                     | Wat je doet                                                   | Wanneer komt de NDEATH       |
| ------------------------ | ------------------------------------------------------------- | ---------------------------- |
| Netjes afsluiten         | Het venster sluiten met het kruisje                   | Meteen (de box stuurt hem zelf) |
| Hard stoppen             | In VS Code op het rode vierkantje ■ klikken                    | Meteen (de broker stuurt de WILL) |
| Stil wegvallen (30 s)    | In VS Code op **pauze** ⏸ klikken (F6) en wachten              | Na ongeveer **33 s** (de WILL) |

Bij de pauze-test lijkt de box nog verbonden, maar hij stuurt geen teken van leven meer, net zoals bij
een weggevallen wifi. Klik daarna op ■ om te stoppen.
Wil je echt de wifi uitzetten, kijk dan in MQTTX op een **ander toestel** (bv. je gsm via mqttx.app/web-client),
want anders verliest MQTTX zelf ook de verbinding.

**Bediening van het venster**

| Onderdeel            | In het venster                 | Toetsenbord |
| -------------------- | ------------------------------ | ----------- |
| Drukknop (puzzel 2)  | rode knop DRUK                 | spatie      |
| Keypad               | 0-9 \* #                       | 0-9, \*, #  |
| Potmeters R/G/B      | schuifregelaars (puzzel 1)     |             |
| RGB-leds, status-led | gekleurde bollen rechts        |             |

Snel testen: `*8888#` slaat een puzzel over. Puzzel 3 in de simulatie: `1`-`8` = weerstand aan/uit,
`9` = serie/parallel, `0` = wissen. Na puzzel 3 verschijnt de code `4 7 2 1`.

## C. Dingen aanpassen: waar staat wat?

| Wat wil je veranderen?                                  | Bestand                         | Waar                                       |
| ------------------------------------------------------- | ------------------------------- | ------------------------------------------ |
| Beheercodes (`1234`, `0000`, ...), timeout beheermenu   | `config.py`                     | `CODE_...`, `ADMIN_TIMEOUT_MS`             |
| Wat elke beheercode doet en waar ze werkt               | `codebox/hw.py`                 | `handle_code()`                            |
| INACTIEF-scherm, spelverloop, testmenu                  | `codebox/game.py`               | `inactive_screen()`, `play_game()`, `test_menu()` |
| Wat je ziet na overslaan (`*8888#`)                     | `codebox/game.py`               | `skipped()`                                |
| Code voor de volgende box (`4721`)                      | `codebox/puzzel3.py`            | `CODE = "4721"`                            |
| Volume / klank van het geluid in de simulatie           | `codebox/sim_gui.py`            | `_ToonSpeler.VOLUME`                       |
| Puzzel 1 (RGB-match): rondes, marge, hints              | `codebox/puzzel1.py`            | `RONDES`, `TOL`, `HOUD_MS`, `HINTS`        |
| Puzzel 2 (timing): aantal keer raak, levens, snelheid   | `codebox/puzzel2.py`            | `AANTAL_SUCCES`, `KANSEN`, `STAP_...`, `ZONE_...` |
| Puzzel 3 (weerstand): weerstanden, tolerantie           | `codebox/puzzel3.py`            | `WEERSTANDEN`, `TOL`, `DOEL_MIN/MAX`       |
| LCD-teksten                                             | de puzzelbestanden / `game.py`  | zoek op `lcd_lines(`                       |
| Broker (host, poort, login)                             | `.env`                          |                                            |
| Groepsnaam, nodenaam, devicenaam (= de topics)          | `config.py`                     | `GROUP_ID`, `NODE_NAME`, `DEVICE_NAME`     |
| Offline-alarmtijd (WILL)                                | `config.py`                     | `MQTT_KEEPALIVE` (15 s = alarm na ±33 s)   |
| Namen van metrics (`Stand`, `Modus`, `Commands/...`)    | `config.py`                     | `METRIC_...`                               |
| Wat er in de births zit / reactie op commando's         | `node.py`                       | `publish_births()`, `_handle_device_command()` |
| Uitzicht van het venster                                | `codebox/sim_gui.py`            |                                            |

Verander je `GROUP_ID`, `NODE_NAME` of `DEVICE_NAME`, pas dan ook je topics in MQTTX aan.

### Voorbeeld: een extra metric versturen

1. In `node.py`, in `publish_births()`, bij de DBIRTH:
   ```python
   add(payload, "Box/Temperatuur", MetricDataType.Float, 21.5)
   ```
2. Waar de waarde verandert:
   ```python
   node.publish_data("Box/Temperatuur", MetricDataType.Float, 22.0)
   ```
   (`from sparkplug_b import MetricDataType` bovenaan het bestand.)

Datatypes die je het meest nodig hebt: `Boolean` (11), `Int32` (3), `Float` (9), `String` (12).

Wil je dat het spel zelf iets meldt (bv. "puzzel 2 opgelost")? Kijk hoe `Stand` het doet:
`game.set_active()` roept `game.on_active_change` aan, en `main.py` koppelt die aan
`node.publish_stand()`. Op dezelfde manier kan je een eigen seintje toevoegen.

### Na het aanpassen

1. Opnieuw starten met **F5** en testen (zie B.3).
2. In **GitHub Desktop**: korte samenvatting invullen → **Commit to main** → **Push origin**.
3. **Nooit** je wachtwoord in `.env.example` of in code zetten, alleen in `.env`.

## D. Problemen oplossen

| Melding / probleem                                  | Oplossing                                                                  |
| --------------------------------------------------- | -------------------------------------------------------------------------- |
| Configuratie niet zichtbaar in Run and Debug         | Verkeerde map open: open `Escape_room_case_1`                              |
| `can't open file ... main.py`                        | Terminal staat in de verkeerde map: `cd Documents\GitHub\Escape_room_case_1` |
| `No module named 'paho'`                             | Verkeerde Python: gebruik `.venv\Scripts\python` of F5                     |
| `Ontbrekend in .env: ...`                            | `.env` aanvullen (zie A.5)                                                 |
| `geweigerd (code 4/5)`                               | Gebruiker of wachtwoord fout (eigen EMQX-deployment)                       |
| `geen verbinding (host/poort/login?)`                | Host of poort in `.env` nakijken                                           |
| MQTTX blijft op *reconnecting*                       | Bij `wss://` hoort poort **8084**, bij `mqtts://` poort **8883**           |
| Onleesbaar NCMD-bericht met "Node Control/Rebirth"   | Komt van een ander programma op de publieke broker, mag je negeren         |
