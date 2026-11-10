# Escape Room Box (Raspberry Pi 4B + Sparkplug B)

Escape room box met drie puzzels die via **MQTT met Sparkplug B** met de andere boxen praat.
De MQTT-communicatie is gebaseerd op de Sparkplug B-demo (paho-mqtt + Eclipse Tahu in `core/`, JSON-payloads).

- Puzzel 1: RGB-kleurmatch (3 potmeters, 2 RGB-leds)
- Puzzel 2: dotmatrix timing (MAX7219 4x 8x8, drukknop)
- Puzzel 3: weerstand bepalen (ADS1115, referentieweerstand)

Dezelfde code draait op:

| Waar                   | Waarvoor          | Hoe                                                     |
| ---------------------- | ----------------- | ------------------------------------------------------- |
| **Raspberry Pi 4B**    | het echte project | `python3 main.py`                                       |
| Windows/Mac            | spelen en testen  | `python main.py` of F5 in VS Code (simulatievenster)    |
| Pico W in **Wokwi**    | simulatie         | project in `wokwi/` (zie onder)                         |

## Keypad-codes

| Code     | Waar                     | Wat                                                    |
| -------- | ------------------------ | ------------------------------------------------------ |
| `*1234#` | inactief                 | doos actief zetten, het spel start                     |
| `*9999#` | inactief                 | wisselen tussen LOKAAL en PLC (onthouden in modus.txt) |
| `*0000#` | **overal**               | terug naar inactief, ook midden in een puzzel          |
| `*7777#` | **overal**               | naar het testmenu (`1`-`3` = puzzel, `#` = terug)      |
| `*8888#` | **tijdens een puzzel**   | puzzel telt als opgelost, meteen naar de volgende      |

Zodra je `*` drukt, toont de tweede LCD-regel `Code: ` met een **blokje per cijfer**: de code zelf blijft verborgen.
Dat werkt overal, ook midden in een puzzel; de puzzeltekst komt terug zodra de code af is.
Een code vervalt als er 8 s geen toets meer komt (`CODE_TIMEOUT_MS`). In puzzel 3 (simulatie) tellen de cijfers na een `*` niet als weerstand.
Toetsen die je indrukt terwijl een melodie speelt, worden niet gelezen: tik de code dan opnieuw.

Via MQTT: `Commando/Reset` doet hetzelfde als `*0000#` (zie hieronder). De box stuurt `Event` = `reset` na een reset. Na `*8888#` stuurt hij `puzzelN_opgelost`, net als bij een gewoon opgeloste puzzel, en start hij meteen de volgende puzzel (zonder `#` op het tussenscherm; ook in het testmenu). Na puzzel 3 volgt het eindscherm.

Alle codes en instellingen staan in `instellingen.py`.

## Raspberry Pi 4B installeren

```
sudo raspi-config        -> Interface Options -> I2C: aan, SPI: aan
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

Zie je `MQTT: connected with result code 0` en `MQTT: publishing birth`? Dan werkt de communicatie.

Starten bij het opstarten van de Pi kan bv. met een systemd-service of `crontab -e` → `@reboot`.

## Pinnen Raspberry Pi 4B (BCM-nummers)

| Onderdeel                  | GPIO (BCM)     | Fysieke pin       |
| -------------------------- | -------------- | ----------------- |
| I2C SDA (LCD + ADS1115)    | 2              | 3                 |
| I2C SCL (LCD + ADS1115)    | 3              | 5                 |
| Matrix DIN (SPI0 MOSI)     | 10             | 19                |
| Matrix CLK (SPI0 SCLK)     | 11             | 23                |
| Matrix CS (SPI0 CE0)       | 8              | 24                |
| Buzzer (passief)           | 18             | 12                |
| Keypad R1-R4               | 5, 6, 13, 19   | 29, 31, 33, 35    |
| Keypad C1-C3               | 26, 16, 20     | 37, 36, 38        |
| Referentie-led R, G, B     | 17, 27, 22     | 11, 13, 15        |
| Speler-led R, G, B         | 23, 24, 25     | 16, 18, 22        |
| Status-led                 | 4              | 7                 |
| Drukknop (pull-down 10k)   | 21             | 40                |

ADS1115 (I2C-adres 0x48, gevoed met 3V3):

| Kanaal | Aansluiting                         |
| ------ | ----------------------------------- |
| A0     | potmeter R (puzzel 1)               |
| A1     | potmeter G (puzzel 1)               |
| A2     | potmeter B (puzzel 1)               |
| A3     | punt A van het meetnetwerk (puzzel 3) |

LCD 16x2 met I2C-rugje op adres 0x27. De Pi heeft geen analoge ingangen, daarom lopen de potmeters via de ADS1115.
Alle pinnen zijn aan te passen in `instellingen.py` (blok `else:` onder "Pinnen").

**Let op:** de GPIO's van de Pi zijn 3,3 V. Voed de potmeters, de drukknop en het meetnetwerk met 3V3, niet met 5 V.

## MQTT / Sparkplug B

Standaard: broker `test.mosquitto.org`, poort 1883, zonder login (instellingen in `instellingen.py`).
Een andere broker (bv. EMQX met TLS)? Kopieer `.env.example` naar `.env` en vul de gegevens in; `.env` komt niet in git.

Met groep `PXL_EscapeRoom`, box `box2` en device `Puzzels`:

| Bericht | Topic                                           | Richting     |
| ------- | ----------------------------------------------- | ------------ |
| NBIRTH  | `spBv1.0/PXL_EscapeRoom/NBIRTH/box2`            | box → broker |
| DBIRTH  | `spBv1.0/PXL_EscapeRoom/DBIRTH/box2/Puzzels`    | box → broker |
| DDATA   | `spBv1.0/PXL_EscapeRoom/DDATA/box2/Puzzels`     | box → broker |
| NDEATH  | `spBv1.0/PXL_EscapeRoom/NDEATH/box2`            | broker (last will) |
| NCMD    | `spBv1.0/PXL_EscapeRoom/NCMD/box2`              | broker → box |
| DCMD    | `spBv1.0/PXL_EscapeRoom/DCMD/box2/Puzzels`      | broker → box |

Metrics van het device `Puzzels`:

| Metric           | Type    | Inhoud                                                   |
| ---------------- | ------- | -------------------------------------------------------- |
| `Status`         | String  | inactief, puzzel1, puzzel2, puzzel3, opgelost, test      |
| `Modus`          | String  | LOKAAL of PLC                                            |
| `Event`          | String  | puzzelN_opgelost (ook na `*8888#`), reset, commando_geweigerd |
| `Code`           | String  | code van puzzel 3 (als `MQTT_STUUR_CODE = True`)         |
| `Commando/Start` | Boolean | `true` sturen via DCMD = `*1234#`                        |
| `Commando/Reset` | Boolean | `true` via DCMD = op elk moment terug naar inactief (ook midden in een puzzel) |
| `Commando`       | String  | `start`, `reset` of `status` via DCMD                    |
| `Afzender`       | String  | in een DCMD: wie het commando stuurt (zie hieronder)     |

De box volgt ook de `Status` van de andere boxen in dezelfde groep (DBIRTH/DDATA/NDEATH).
Tip: abonneer je op `spBv1.0/PXL_EscapeRoom/#` om alles te zien.

### LOKAAL of PLC: wie mag commando's sturen?

Elk commando (DCMD) kan een metric `Afzender` hebben. Andere boxen zetten daar hun naam in (bv. `"box3"`).
Een commando **zonder** `Afzender`, of met `"PLC"`, komt van de **PLC**.

| Modus van de box (`*9999#`) | Commando van de PLC              | Commando van een andere box |
| --------------------------- | -------------------------------- | --------------------------- |
| **LOKAAL**                  | geweigerd (`Event` = `commando_geweigerd`) | uitgevoerd          |
| **PLC**                     | uitgevoerd                       | uitgevoerd                  |

`Commando` = `status` en de NCMD-rebirth werken altijd: die veranderen niets aan het spel.

**Box starten na het oplossen:** na puzzel 3 stuurt de box `Commando/Start` (met `Afzender` = zijn eigen naam)
naar `VOLGENDE_BOX` in `instellingen.py` (standaard `box3`; `""` = niemand). Die box start dan ook als hij op LOKAAL staat.

**Spel starten op afstand** (DCMD) als PLC (werkt alleen in de modus PLC):

```json
{ "metrics": [{ "name": "Commando/Start", "datatype": 11, "booleanValue": true }] }
```

Als andere box (werkt ook op LOKAAL), bv. vanuit MQTTX om dat te testen:

```json
{ "metrics": [
  { "name": "Commando/Start", "datatype": 11, "booleanValue": true },
  { "name": "Afzender", "datatype": 12, "stringValue": "box3" }
] }
```

**Op elk moment resetten naar inactief** (DCMD, zelfde topic; voeg op LOKAAL ook `Afzender` toe):

```json
{ "metrics": [{ "name": "Commando/Reset", "datatype": 11, "booleanValue": true }] }
```

**Rebirth vragen** (NCMD):

```json
{ "metrics": [{ "name": "Node Control/Rebirth", "datatype": 11, "booleanValue": true }] }
```

Standaard Sparkplug-hosts (zoals Ignition) verwachten binaire protobuf; deze box gebruikt JSON, net als de demo.

## Simulatie op Windows/Mac

Zonder `RPi.GPIO` start het script vanzelf in simulatie, in een **simulatievenster** (tkinter, zit al in Python).

### In Visual Studio Code

1. Installeer Python 3 (vink "tcl/tk" aan, staat standaard aan) en de extensie *Python* van Microsoft.
2. Open deze map en maak de omgeving in de terminal:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Druk **F5** en kies *Escape room: simulatievenster* (staat in `.vscode/launch.json`).

### Het venster

![Simulatievenster](img/simulatievenster.png)

- **LCD**, **dotmatrix**, **RGB-leds**, **status-led** en **buzzer** tonen wat de echte box zou tonen.
  De matrix wordt gelezen uit wat naar de MAX7219 gestuurd wordt, dus ook de instellingen `MATRIX_...` voor de oriëntatie tellen mee.
- **Keypad**: klikken, of de toetsen `0`-`9`, `*` en `#` op je toetsenbord.
- **Potmeters** R, G, B: de schuifregelaars (puzzel 1).
- **Drukknop**: klikken of de **spatiebalk** (puzzel 2); ingedrukt houden telt als inhouden.
- Puzzel 3 werkt in simulatie met het keypad: `1`-`8` = weerstand in/uit, `9` = serie/parallel, `0` = alles wissen.
- Onderaan: de MQTT-verbinding, de eigen status en die van de andere boxen. De Sparkplug-berichten gaan echt naar de broker.

Op Windows hoor je de **buzzer** via de luidsprekers (vinkje *Geluid* om uit te zetten, of `ESCAPE_GELUID=0`).
Op Mac/Linux blijft het stil; het venster toont dan alleen de toonhoogte.

### Alleen de console

Start met de omgevingsvariabele `ESCAPE_SIM=console` (of kies in VS Code *Escape room: simulatie in de console*).
De LCD verschijnt dan als tekst. Typ + Enter:

| Invoer        | Wat                                                  |
| ------------- | ---------------------------------------------------- |
| `*1234#`      | toetsen van het keypad                               |
| `k`           | drukknop (puzzel 2); `k1500` = 1,5 s inhouden        |
| `p 50 20 80`  | potmeters R G B in % (puzzel 1)                      |
| `1`-`9`, `0`  | puzzel 3: weerstanden kiezen (simulatiemodus)        |

## Simulatie in Wokwi (Pico W)

1. Open een nieuw MicroPython-project voor de Pico W op [wokwi.com](https://wokwi.com) (of het origineel uit `wokwi/wokwi-project.txt`).
2. Vervang `diagram.json` door `wokwi/diagram.json`.
3. Voeg deze bestanden toe: `main.py`, `compat.py`, `instellingen.py`, `drivers.py`, `hardware.py`, `hulp.py`, `codes.py`, `communicatie.py`, `node_pico.py`, `puzzel1.py`, `puzzel2.py`, `puzzel3.py`.
   (`node.py`, `config.py`, `pi_hw.py`, `gui_sim.py`, `sim_geluid.py`, `system_info.py` en `core/` zijn niet nodig in Wokwi.)

In Wokwi gebruikt de box de Pico-pinnen en WiFi `Wokwi-GUEST`, met dezelfde Sparkplug B-topics.

## Bestanden

| Bestand                        | Wat doet het                                                    |
| ------------------------------ | --------------------------------------------------------------- |
| `main.py`                      | startpunt: inactief, spel, testmenu, eindscherm                 |
| `instellingen.py`              | alle instellingen (codes, MQTT, pinnen Pi en Pico, puzzels)     |
| `puzzel1.py` … `puzzel3.py`    | de puzzels                                                      |
| `hulp.py`, `codes.py`          | keypad, geluid, leds, matrix; codes en modus                    |
| `hardware.py`, `drivers.py`    | pinnen en apparaten; drivers LCD, ADS1115, MAX7219              |
| `pi_hw.py`, `compat.py`        | Pi 4B: MicroPython-klassen nagebootst (+ simulatie)             |
| `gui_sim.py`, `sim_geluid.py` | simulatievenster (tkinter) en buzzergeluid voor Windows/Mac    |
| `communicatie.py`              | Sparkplug B: wat de box stuurt en ontvangt                      |
| `node.py`, `config.py`         | Pi 4B: Sparkplug B-node (uit de demo), broker-gegevens uit .env |
| `node_pico.py`                 | Pico W/Wokwi: zelfde Sparkplug B-node met umqtt                 |
| `system_info.py`               | hardware-info voor de NBIRTH                                    |
| `core/`                        | Sparkplug B-bibliotheek van [Eclipse Tahu](https://github.com/eclipse/tahu) |
| `wokwi/`                       | Wokwi-schema van de simulatie                                   |
