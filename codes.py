# =====================================================================
#  ESCAPE ROOM BOX - CODES EN MODUS (LOKAAL / PLC)
#  Het intikken zelf (met verborgen cijfers op de LCD) zit in hulp.code_toets().
# =====================================================================
import time
from instellingen import *
from hardware import lcd
from hulp import wacht_toets, speel, code_toets

if MICROPYTHON:
    _MODUS_PAD = MODUS_BESTAND
else:                                    # Pi: naast main.py, ook als je het script vanuit een andere map start
    import os
    _MODUS_PAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), MODUS_BESTAND)


def lees_code(titel, geldig):
    """Laat een code (*cijfers#) intikken tot er een geldige is; geeft die code terug.
    Tijdens het intikken toont de tweede LCD-regel "Code: " met een blokje per cijfer.
    De codes die overal werken (reset, testmenu) gooien hun uitzondering (zie hulp.py).
    Een toets zonder * ervoor geeft een tip en een lage toon."""
    tip = None
    while True:
        lcd.toon(0, titel)
        lcd.toon(1, tip or "Druk * en code")   # tijdens het intikken staat de code hierover
        tip = None
        toets = wacht_toets()
        if len(toets) > 1:                      # volledige code via MQTT
            if toets in geldig:
                speel(GELUID_CODE_OK, VOLUME_ZACHT)
                return toets
            continue                            # commando past niet bij dit scherm
        code = code_toets(toets, geldig)
        if code:
            return code
        if code is None:                        # cijfer of # zonder * ervoor
            tip = "Begin met *"
            speel(GELUID_TOETS_FOUT, VOLUME_ZACHT)


def laad_modus():
    """Leest de opgeslagen modus (LOKAAL of PLC); standaard LOKAAL."""
    try:
        with open(_MODUS_PAD) as f:
            m = f.read().strip()
        if m in ("LOKAAL", "PLC"):
            return m
    except OSError:
        pass
    return "LOKAAL"


def bewaar_modus(m):
    try:
        with open(_MODUS_PAD, "w") as f:
            f.write(m)
    except OSError:
        print("Modus kon niet worden opgeslagen")


def wissel_modus(modus):
    """Wisselt LOKAAL <-> PLC, slaat de keuze op en geeft de nieuwe modus terug."""
    modus = "PLC" if modus == "LOKAAL" else "LOKAAL"
    bewaar_modus(modus)
    print("Modus:", modus)
    lcd.toon(0, "Modus: %s" % modus)
    lcd.toon(1, "Opgeslagen")
    speel(GELUID_MODUS, VOLUME_ZACHT)
    time.sleep_ms(1500)
    return modus
