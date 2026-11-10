# =====================================================================
#  ESCAPE ROOM BOX - CODES EN MODUS (LOKAAL / PLC)
# =====================================================================
import time
from instellingen import *
from hardware import lcd
from hulp import wacht_toets, speel

if MICROPYTHON:
    _MODUS_PAD = MODUS_BESTAND
else:                                    # Pi: naast main.py, ook als je het script vanuit een andere map start
    import os
    _MODUS_PAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), MODUS_BESTAND)


def invoer_tekst(invoer):
    """Tweede LCD-regel tijdens het intikken, bv. "Code: *12__" en als alles er staat "Code:*1234 druk#"."""
    cijfers = invoer[1:]
    if len(cijfers) >= CODE_CIJFERS:
        return "Code:*%s druk#" % cijfers
    return "Code: *" + cijfers + "_" * (CODE_CIJFERS - len(cijfers))


def lees_code(titel, geldig):
    """Laat een code (*cijfers#) intikken tot er een geldige is; geeft die code terug.
    Elke toetsdruk geeft feedback: een klik en de invoer op de LCD. Een toets die niet past
    (cijfer zonder * ervoor, te veel cijfers) geeft een tip en een lage toon."""
    invoer = ""
    tip = None
    while True:
        lcd.toon(0, titel)
        if tip:
            lcd.toon(1, tip)
        else:
            lcd.toon(1, invoer_tekst(invoer) if invoer else "Druk * en code")
        tip = None
        toets = wacht_toets()
        if len(toets) > 1:                      # volledige code via MQTT
            if toets in geldig:
                speel(GELUID_CODE_OK, VOLUME_ZACHT)
                return toets
            continue                            # commando past niet bij dit scherm
        if toets == "*":
            invoer = "*"
        elif not invoer:                        # een code begint altijd met *
            tip = "Begin met *"
            speel(GELUID_TOETS_FOUT, VOLUME_ZACHT)
        elif toets == "#":
            code = invoer + "#"
            invoer = ""
            if code in geldig:
                speel(GELUID_CODE_OK, VOLUME_ZACHT)
                return code
            lcd.toon(1, "Foute code")
            speel(GELUID_FOUT, VOLUME_ZACHT)
            time.sleep_ms(700)
        elif len(invoer) <= CODE_CIJFERS:       # invoer bevat ook de *
            invoer += toets
        else:                                   # alle cijfers staan er al
            tip = "Sluit af met #"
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