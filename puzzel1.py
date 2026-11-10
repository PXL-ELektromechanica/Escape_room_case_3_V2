# =====================================================================
#  ESCAPE ROOM BOX - PUZZEL 1: RGB-kleurmatch
#  Draai aan de potmeters tot de speler-led dezelfde kleur heeft als de referentie-led.
#  Instellingen: P1_... in instellingen.py
# =====================================================================
import time
import random
from instellingen import *
from hardware import lcd, POTS, REF, SPELER, STATUS
from hulp import speel, zet_led, alles_uit, wacht_ms


def lees_pots():
    """Gemiddelde van P1_METINGEN metingen per potmeter, in %."""
    return [
        sum(p.read_u16() for _ in range(P1_METINGEN)) / P1_METINGEN * 100 / 65535
        for p in POTS
    ]


def afstand(a, b):
    """Grootste afwijking van één kleurkanaal."""
    return max(abs(x - y) for x, y in zip(a, b))


def nieuwe_kleur(ronde):
    """Genereer een willekeurige, voldoende heldere RGB-kleur voor deze ronde."""
    doel = (0, 0, 0)
    while max(doel) < P1_MIN_HELDERHEID:  # te donkere kleuren overslaan
        doel = (random.randint(0, 100), random.randint(0, 100), random.randint(0, 100))

    zet_led(REF, doel)
    STATUS.value(0)
    lcd.toon(0, "RGB-match R%d/%d" % (ronde, P1_RONDES))
    lcd.toon(1, "Draai de knoppen")
    print("Ronde", ronde, "- doelkleur (R,G,B):", doel)
    return doel


def speel_ronde(ronde):
    """Eén ronde: keert terug zodra de kleur lang genoeg binnen de marge blijft."""
    doel = nieuwe_kleur(ronde)

    stabiel_sinds = None
    laatste_flits = time.ticks_ms()
    laatste_print = laatste_flits
    laatste_lcd = time.ticks_ms() - 1000
    flits_aan = False

    while True:
        speler = lees_pots()
        zet_led(SPELER, speler)

        d = afstand(speler, doel)
        nu = time.ticks_ms()

        # Winvoorwaarde: kleur moet P1_HOUD_MS stabiel kloppen
        if d <= P1_TOL:
            if stabiel_sinds is None:
                stabiel_sinds = nu
            elif time.ticks_diff(nu, stabiel_sinds) >= P1_HOUD_MS:
                return
        else:
            stabiel_sinds = None

        # Warm/koud-feedback: hoe verder ernaast, hoe trager de status-led knippert
        if P1_FEEDBACK:
            if d <= P1_TOL:
                STATUS.value(1)
            else:
                interval = 100 + int(d * 10)
                if time.ticks_diff(nu, laatste_flits) >= interval:
                    flits_aan = not flits_aan
                    STATUS.value(flits_aan)
                    laatste_flits = nu

        # LCD bijwerken
        if time.ticks_diff(nu, laatste_lcd) >= 250:
            lcd.toon(0, "R%d/%d Afw:%3d%%" % (ronde, P1_RONDES, int(d)))
            lcd.toon(1, "Bijna! Houd vast" if d <= P1_TOL else "Draai de knoppen")
            laatste_lcd = nu

        # Debug in de seriële monitor
        if time.ticks_diff(nu, laatste_print) >= 500:
            print("Ronde:", ronde, "| speler:", [int(x) for x in speler],
                  "| afwijking:", int(d), "%")
            laatste_print = nu

        wacht_ms(10)


def start():
    """Speel puzzel 1 tot hij opgelost is."""
    alles_uit()

    for ronde in range(1, P1_RONDES + 1):
        speel_ronde(ronde)
        STATUS.value(1)
        print("Ronde", ronde, "opgelost!")

        if ronde < P1_RONDES:
            lcd.toon(0, "Ronde %d klaar!" % ronde)
            lcd.toon(1, "Volgende kleur")
            toon = GELUID_RONDE[min(ronde, len(GELUID_RONDE)) - 1]   # de toon stijgt per ronde
            speel([(toon, 180)], VOLUME_ZACHT)
            wacht_ms(1200)

    lcd.toon(0, "*** OPGELOST ***")
    lcd.toon(1, "Rondes voltooid")
    print("OPGELOST! Puzzel 1 voltooid.")
    speel(GELUID_OPGELOST)
