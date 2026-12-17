# Afspraak tussen de 4 boxen en de PLC (MQTT / Sparkplug B)

Dit document is voor **alle groepen** die een box maken, en voor wie de **PLC (Beckhoff)** programmeert.

De boxen praten **nooit rechtstreeks met elkaar**. Alles loopt via de PLC:

```
Box 1 ──DDATA "Opgelost"──▶          ──DCMD "Commands/Activeer"──▶ Box 2
Box 2 ──DDATA "Opgelost"──▶   PLC    ──DCMD "Commands/Activeer"──▶ Box 3
Box 3 ──DDATA "Opgelost"──▶ (hoofd)  ──DCMD "Commands/Activeer"──▶ Box 4
Box 4 ──DDATA "Opgelost"──▶          ──▶ escape voltooid
```

De PLC houdt bij welke box online en actief is, en beslist wanneer de volgende box start.
In welke taal of op welk toestel een box draait, maakt niet uit (Python, Node-RED, ...).
Alle berichten zijn **JSON**.

## 1. Broker

| Instelling | Waarde                                                        |
| ---------- | ------------------------------------------------------------- |
| Host       | `broker.emqx.io` (test) of jullie eigen EMQX-deployment       |
| Poort      | `8883` (MQTT over TLS) of `8084` (WebSocket over TLS, `/mqtt`) |
| Groep      | `SchoolLab`                                                   |

## 2. Namen

Elke box heeft een vaste naam (= Sparkplug *node*) en device `IO`:

| Box   | Node-naam | Box stuurt naar de PLC op            | Box ontvangt van de PLC op          |
| ----- | --------- | ------------------------------------ | ----------------------------------- |
| Box 1 | `Box 1`   | `spBv1.0/SchoolLab/DDATA/Box 1/IO`   | `spBv1.0/SchoolLab/DCMD/Box 1/IO`   |
| Box 2 | `Box 2`   | `spBv1.0/SchoolLab/DDATA/Box 2/IO`   | `spBv1.0/SchoolLab/DCMD/Box 2/IO`   |
| Box 3 | `Box 3`   | `spBv1.0/SchoolLab/DDATA/Box 3/IO`   | `spBv1.0/SchoolLab/DCMD/Box 3/IO`   |
| Box 4 | `Box 4`   | `spBv1.0/SchoolLab/DDATA/Box 4/IO`   | `spBv1.0/SchoolLab/DCMD/Box 4/IO`   |

De spatie in `Box 1` hoort erbij.

## 3. Wat elke box moet doen

Een box publiceert **alleen op zijn eigen topics** en abonneert zich **alleen op zijn eigen** DCMD/NCMD.

### A. Opstarten: NBIRTH + DBIRTH

- **NBIRTH** op `spBv1.0/SchoolLab/NBIRTH/Box <n>`
- **DBIRTH** op `spBv1.0/SchoolLab/DBIRTH/Box <n>/IO` met `Stand`, `Modus` en `Opgelost`:

```json
{ "timestamp": "1794320083078", "metrics": [
    { "name": "Stand",    "datatype": 3,  "intValue": 0 },
    { "name": "Modus",    "datatype": 12, "stringValue": "PLC" },
    { "name": "Opgelost", "datatype": 11, "booleanValue": false }
] }
```

### B. Melden of je box actief is

Stuur bij elke wijziging een DDATA op `spBv1.0/SchoolLab/DDATA/Box <n>/IO`:

```json
{ "timestamp": "1794320083078", "metrics": [{ "name": "Stand", "datatype": 3, "intValue": 1 }] }
```

`Stand` = `1` als je box actief is, `0` als hij INACTIEF is. `timestamp` = UTC epoch in milliseconden.

### C. Melden dat je box opgelost is

Als de spelers jouw box hebben opgelost, stuur je **één keer**, met **QoS 1**, een DDATA op je **eigen** topic
`spBv1.0/SchoolLab/DDATA/Box <n>/IO`:

```json
{ "timestamp": "1794320083078", "metrics": [{ "name": "Opgelost", "datatype": 11, "booleanValue": true }] }
```

Bij een reset of een nieuw spel stuur je `Opgelost` = `false`.
Je stuurt **niets** naar de volgende box: dat doet de PLC.

### D. Luisteren naar de PLC

Abonneer je op je eigen commando-topic, bv. voor box 2: `spBv1.0/SchoolLab/DCMD/Box 2/#`.
Komt dit bericht binnen, dan wordt je box **actief** (je spel start):

```json
{ "metrics": [{ "name": "Commands/Activeer", "datatype": 11, "booleanValue": true }] }
```

- Reageer alleen als `booleanValue` **true** is.
- Een box die al actief is, mag het bericht negeren.
- In **LOKAAL**-modus negeert de box `Commands/Activeer` en `Commands/Start` (zie deel 6).

### E. Aanbevolen

- **WILL / offline-alarm**: stel een Last Will in op `spBv1.0/SchoolLab/NDEATH/Box <n>` met keepalive 15 s.
  De broker meldt je box dan offline na ongeveer 30-35 s zonder contact (gemeten: 33 s op broker.emqx.io).
  Sluit je box netjes af, publiceer dan zelf eerst die NDEATH: bij een nette afmelding stuurt de broker de WILL niet.
- Bevestig een ontvangen commando met een DDATA waarin hetzelfde commando op `false` staat.

## 4. Wat de PLC (Beckhoff) doet

### A. Abonneren

| Topic                              | Waarom                                     |
| ---------------------------------- | ------------------------------------------ |
| `spBv1.0/SchoolLab/NBIRTH/+`       | box komt online                            |
| `spBv1.0/SchoolLab/NDEATH/+`       | box is offline (WILL of nette afmelding)   |
| `spBv1.0/SchoolLab/DBIRTH/+/IO`    | begintoestand van een box                  |
| `spBv1.0/SchoolLab/DDATA/+/IO`     | `Stand`, `Modus` en `Opgelost` van een box |

Het derde stuk van het topic is het soort bericht, het vierde de box (bv. `Box 2`).

### B. Bijhouden

Per box: **online** (NBIRTH/NDEATH), **Stand** (0/1), **Modus** (`LOKAAL`/`PLC`) en **Opgelost**.

### C. Doorsturen

Komt er een **DDATA** binnen van `Box n` met `Opgelost` = `true` (en stond die nog op `false`), dan publiceert de
PLC met **QoS 1** op `spBv1.0/SchoolLab/DCMD/Box <n+1>/IO`:

```json
{ "timestamp": 1794320083078, "metrics": [{ "name": "Commands/Activeer", "timestamp": 1794320083078, "datatype": 11, "booleanValue": true }] }
```

- `Box 4` opgelost = de escape is voltooid; er gaat niets meer naar een volgende box.
- Reageer **niet** op `Opgelost` = `true` in een DBIRTH (dat is een herstart van de box, geen nieuwe oplossing).

### D. Zelf sturen (spelleider / PLC)

Dezelfde JSON als hierboven, met een andere `name`, op `spBv1.0/SchoolLab/DCMD/Box <n>/IO`:
`Commands/Start`, `Commands/Reset` of `Commands/Hint`.

In TwinCAT kan dit met `FB_IotMqttClient` (bibliotheek `Tc3_IotBase`) voor MQTT en de JSON-functieblokken uit
`Tc3_JsonXml`.

## 5. Commando's (van de PLC naar een box)

| Metric              | Wanneer                              | Wat er gebeurt                                   |
| ------------------- | ------------------------------------ | ------------------------------------------------ |
| `Commands/Activeer` | vorige box meldde `Opgelost` = true  | Box wordt actief, alleen in PLC-modus            |
| `Commands/Start`    | spelleider/PLC start het spel        | Box wordt actief, alleen in PLC-modus            |
| `Commands/Reset`    | spelleider                           | Alleen **deze** box terug naar INACTIEF          |
| `Commands/Hint`     | spelleider                           | Volgende hint tonen (als je box hints heeft)     |

Alle commando's hebben `"datatype": 11` (Boolean) en `"booleanValue": true`.
`Commands/Start` en `Commands/Activeer` blijven bewust apart: zo zie je in de logs of een box gestart is door de
spelleider of door de vorige box.

## 6. LOKAAL en PLC

- **PLC**: de box werkt samen met de PLC zoals hierboven. Box 1 start met `Commands/Start` (of `*1234#` als noodstart).
- **LOKAAL**: de box werkt op zichzelf. Hij start alleen met `*1234#`, negeert `Commands/Activeer` en
  `Commands/Start`, en meldt `Opgelost` niet aan de PLC. `Stand` en `Modus` worden wel gemeld, zodat de PLC
  ziet dat de box lokaal draait.

## 7. Zelf testen

**Zonder echte PLC**: start `plc_sim.py` (of in VS Code: **Test: PLC-sim + box 1 + box 2 (met broker)**).
Die doet wat de PLC hierboven moet doen en toont per box online / Stand / Modus / Opgelost.

**Met MQTTX** (of de HiveMQ-webclient):

1. Abonneer je op `spBv1.0/SchoolLab/#`. Dan zie je alles van alle boxen en de PLC.
2. Activeer je eigen box: publiceer het Activeer-bericht op je eigen DCMD-topic.
3. Los je box op en kijk of er een DDATA met `Opgelost` = `true` verschijnt op je eigen DDATA-topic.
