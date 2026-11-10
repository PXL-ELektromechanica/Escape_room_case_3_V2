# =====================================================================
#  ESCAPE ROOM BOX - COMMUNICATIE via MQTT met Sparkplug B
#  Gebaseerd op de Sparkplug B-demo: de box is een Sparkplug-node, alle payloads zijn JSON.
#    Raspberry Pi 4B: node.py      (paho-mqtt + Eclipse Tahu in core/, zoals de demo)
#    Pico W (Wokwi):  node_pico.py (umqtt, zelfde topics en JSON)
#  Lukt MQTT niet, dan werkt de box gewoon lokaal verder.
#  Instellingen: MQTT_..., SPB_..., WIFI_... en BOX_ID in instellingen.py
#
#  Topics (<groep> = SPB_GROEP, <box> = BOX_ID, <dev> = SPB_DEVICE):
#    Deze box stuurt:
#      spBv1.0/<groep>/NBIRTH/<box>         bij (her)verbinden: Node Control + Parameters
#      spBv1.0/<groep>/DBIRTH/<box>/<dev>   bij (her)verbinden: alle spelmetrics (huidige waarden)
#      spBv1.0/<groep>/DDATA/<box>/<dev>    bij een wijziging:
#        Status  (String)  inactief, puzzel1, puzzel2, puzzel3, opgelost, test
#        Modus   (String)  LOKAAL of PLC
#        Event   (String)  puzzel1_opgelost, puzzel2_opgelost, puzzel3_opgelost (ook na *8888#), reset,
#                          commando_geweigerd (PLC-commando terwijl de box op LOKAAL staat)
#        Code    (String)  de code van puzzel 3 (als MQTT_STUUR_CODE = True)
#      spBv1.0/<groep>/NDEATH/<box>         automatisch (last will) als de box wegvalt
#      spBv1.0/<groep>/DCMD/<VOLGENDE_BOX>/<dev>  na puzzel 3: Commando/Start + Afzender = deze box
#    Deze box luistert naar:
#      spBv1.0/<groep>/DCMD/<box>/<dev>:
#        Commando/Start (Boolean true) = zelfde als *1234# (alleen als de box inactief is)
#        Commando/Reset (Boolean true) = op ELK moment terug naar inactief, ook midden in een puzzel
#                                        (zoals *0000# / CODE_RESET op het keypad)
#        Commando       (String)       "start", "reset" of "status"
#        Afzender       (String)       wie het stuurt: de naam van een andere box (bv. "box3"),
#                                      of "PLC" / leeg = de PLC
#      Modus LOKAAL: start en reset van de PLC worden GEWEIGERD; die van andere boxen worden uitgevoerd.
#      Modus PLC:    start en reset worden altijd uitgevoerd.
#      ("status" en de NCMD-rebirth werken altijd: die veranderen niets aan het spel.)
#      spBv1.0/<groep>/NCMD/<box>:
#        Node Control/Rebirth (Boolean true) = stuur NBIRTH en DBIRTH opnieuw
#      DBIRTH, DDATA en NDEATH van de andere boxen in de groep (zie andere_boxen)
# =====================================================================
from instellingen import *

if MICROPYTHON:
    from node_pico import SparkplugNode
else:
    from node import SparkplugNode

COMMANDO_CODES = {"start": CODE_START}   # "reset" werkt altijd, zie neem_reset()

# onderwerp in de code -> naam van de Sparkplug-metric
METRICS = {"status": "Status", "modus": "Modus", "event": "Event", "code": "Code"}

andere_boxen = {}            # laatst bekende status van de andere boxen, bv. {"box3": "puzzel1"}

_node = None
_bewaard = {"status": "inactief", "modus": "", "event": "", "code": ""}   # huidige waarden voor de DBIRTH
_commando = None             # code die via MQTT binnenkwam en nog niet opgehaald is
_reset_gevraagd = False           # reset-commando via MQTT ontvangen en nog niet afgehandeld


def _toestand():
    """Alle spelmetrics met hun huidige waarde (voor de DBIRTH)."""
    return {METRICS[k]: str(v) for k, v in _bewaard.items()}


def van_plc(afzender):
    """Een commando zonder afzender, of met afzender "PLC", komt van de PLC."""
    return not afzender or afzender.strip().upper() == "PLC"


def commando_toegestaan(afzender):
    """Op LOKAAL voert de box geen commando's van de PLC uit, wel die van andere boxen."""
    return _bewaard.get("modus") != "LOKAAL" or not van_plc(afzender)


def _op_commando(naam, afzender=""):
    """Wordt opgeroepen door de node bij een DCMD: start of reset, met de afzender."""
    global _commando, _reset_gevraagd
    if naam not in ("start", "reset"):
        return
    if not commando_toegestaan(afzender):
        print("MQTT: commando '%s' van de PLC geweigerd: de box staat op LOKAAL" % naam)
        publiceer("event", "commando_geweigerd")
        return
    print("MQTT: commando '%s' van %s" % (naam, afzender or "PLC"))
    if naam == "reset":
        _reset_gevraagd = True
    elif naam in COMMANDO_CODES:
        _commando = COMMANDO_CODES[naam]


def _op_andere_box(box, status):
    if andere_boxen.get(box) != status:
        andere_boxen[box] = status
        print("MQTT:", box, "is nu", status)


def verbonden():
    return _node is not None and _node.verbonden()


def verbind():
    """Verbind met de MQTT-broker en stuur de births. Geeft True terug als het gelukt is."""
    global _node
    if not MQTT_AAN:
        return False
    if _node is None:
        try:
            _node = SparkplugNode(_toestand, _op_commando, _op_andere_box)
        except Exception as e:
            print("MQTT: node kon niet starten:", e)
            return False
    return _node.start()


def publiceer(onderwerp, bericht, retain=False):
    """Stuur een spelmetric als DDATA (bv. publiceer("event", "puzzel1_opgelost")).
    Zonder verbinding gebeurt er niets. retain wordt niet gebruikt: in Sparkplug B
    zit de laatste waarde in de DBIRTH (zie meld_vast)."""
    if onderwerp in _bewaard:
        _bewaard[onderwerp] = bericht        # laatste waarde, ook voor een volgende DBIRTH
    if _node is not None:
        _node.publiceer({METRICS.get(onderwerp, onderwerp): str(bericht)})


def meld_vast(onderwerp, bericht):
    """Waarde die bewaard blijft (bv. status, modus): komt ook in elke nieuwe DBIRTH."""
    _bewaard[onderwerp] = bericht
    publiceer(onderwerp, bericht, retain=True)


def meld_status(status):
    meld_vast("status", status)


def neem_commando():
    """Geeft de code van een ontvangen commando terug (bv. "*1234#") en wist hem, of None."""
    global _commando
    commando = _commando
    _commando = None
    return commando


def start_volgende_box():
    """Na puzzel 3: stuur Commando/Start naar VOLGENDE_BOX (als die ingesteld is)."""
    if not VOLGENDE_BOX or _node is None:
        return False
    gelukt = _node.stuur_commando(VOLGENDE_BOX, "Commando/Start")
    print("MQTT: start gestuurd naar", VOLGENDE_BOX if gelukt else VOLGENDE_BOX + " mislukt (offline)")
    return gelukt


def neem_reset():
    """True als er via MQTT een reset binnenkwam (en wist die melding).
    hulp.py zet dit om in Reset: de doos gaat dan op elk moment terug naar inactief."""
    global _reset_gevraagd
    reset = _reset_gevraagd
    _reset_gevraagd = False
    return reset


def bijhouden(herverbinden=False):
    """Regelmatig oproepen: haalt berichten op en houdt de verbinding levend.
    Met herverbinden=True wordt een verbroken verbinding opnieuw opgezet (Pico; kan even duren,
    dus alleen gebruiken op momenten waarop de box op een toets wacht). De Pi doet dit vanzelf."""
    if _node is not None:
        _node.bijhouden(herverbinden)


def stop():
    """Netjes afmelden (NDEATH) bij het afsluiten."""
    if _node is not None:
        _node.stop()
