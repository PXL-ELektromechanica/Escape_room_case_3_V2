# Sparkplug B demo (Raspberry Pi)

Kleine demo die een Raspberry Pi als **Sparkplug B-node** laat werken over MQTT (met TLS).
De Pi meldt zich aan met een birth-bericht, stuurt wijzigingen van 4 ingangen door en laat je 4 uitgangen aansturen vanaf een broker of dashboard.
Alle berichten zijn **JSON** (handig om te lezen en te testen).

Geen Pi? Op Windows/Mac draait de demo in **simulatiemodus**.

## Snel starten

```
python -m venv .venv
.venv\Scripts\activate          (Windows)   source .venv/bin/activate   (Pi/Linux)
pip install -r requirements.txt
copy .env.example .env          (Windows)   cp .env.example .env        (Pi/Linux)
```

Open `.env` en vul de gegevens van je MQTT-broker in. Start daarna:

```
python main.py
```

Zie je `Connected with result code 0` en `Publishing Birth`? Dan werkt het.

## Simulatiemodus (zonder Pi)

Zonder `RPi.GPIO` start het script vanzelf in simulatie. Typ `a`, `b`, `c` of `d` + Enter om een ingang aan/uit te zetten. Uitgangen verschijnen in de console, bv. `[SIM] GPIO 24 -> 1`.

## Pinnen

| Metric    | Pin (BCM) | Richting |
| --------- | --------- | -------- |
| Inputs/a  | 17        | ingang   |
| Inputs/b  | 18        | ingang   |
| Inputs/c  | 22        | ingang   |
| Inputs/d  | 23        | ingang   |
| Outputs/e | 24        | uitgang  |
| Outputs/f | 25        | uitgang  |
| Outputs/g | 5         | uitgang  |
| Outputs/h | 6         | uitgang  |

Aanpassen kan in `config.py`.

## Topics

Met groep `SchoolLab` en node `Python Raspberry Pi`:

| Bericht | Topic                                             | Richting     |
| ------- | ------------------------------------------------- | ------------ |
| NBIRTH  | `spBv1.0/SchoolLab/NBIRTH/Python Raspberry Pi`    | Pi -> broker |
| DBIRTH  | `spBv1.0/SchoolLab/DBIRTH/Python Raspberry Pi/IO` | Pi -> broker |
| DDATA   | `spBv1.0/SchoolLab/DDATA/Python Raspberry Pi/IO`  | Pi -> broker |
| NCMD    | `spBv1.0/SchoolLab/NCMD/Python Raspberry Pi`      | broker -> Pi |
| DCMD    | `spBv1.0/SchoolLab/DCMD/Python Raspberry Pi/IO`   | broker -> Pi |

Tip: abonneer je op `spBv1.0/SchoolLab/#` om alles te zien.

## Zelf testen

**Een uitgang aanzetten** (DCMD):

```json
{ "metrics": [{ "name": "Outputs/e", "datatype": 11, "booleanValue": true }] }
```

**Een rebirth vragen** (NCMD):

```json
{
  "metrics": [
    { "name": "Node Control/Rebirth", "datatype": 11, "booleanValue": true }
  ]
}
```

Stuur ze met bv. MQTTX of de online test-client van je broker.

## Bestanden

| Bestand          | Wat doet het                                                                |
| ---------------- | --------------------------------------------------------------------------- |
| `main.py`        | Startpunt                                                                   |
| `config.py`      | Instellingen en pinnen                                                      |
| `node.py`        | MQTT, births, commando's en data                                            |
| `gpio_io.py`     | GPIO (echt of gesimuleerd)                                                  |
| `system_info.py` | Hardware-info voor de NBIRTH                                                |
| `core/`          | Sparkplug B-bibliotheek van [Eclipse Tahu](https://github.com/eclipse/tahu) |
| `.env`           | Je eigen logingegevens (niet in git!)                                       |

## Let op

- Standaard Sparkplug-hosts (zoals Ignition) verwachten binaire protobuf. Deze demo gebruikt JSON, dus die kunnen de berichten niet lezen.
