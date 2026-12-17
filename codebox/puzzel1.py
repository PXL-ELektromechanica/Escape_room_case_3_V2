# =====================================================================
#  PUZZEL 1: RGB-kleurmatch  (overgenomen uit case 3, zie wokwi/puzzel1.py)
#  Draai aan de potmeters R, G en B tot de speler-led dezelfde kleur heeft
#  als de referentie-led. 3 rondes; de kleur moet 1 s stabiel kloppen.
# =====================================================================
import random

from codebox.compat import sleep_ms, ticks_ms, ticks_diff
from codebox import hw

RONDES = 3                # aantal rondes
TOL = 10                  # marge per kanaal in % (±10%)
HOUD_MS = 1000            # zo lang moet de kleur stabiel kloppen (ms)
FEEDBACK = True           # warm/koud via de status-led; False = moeilijkere versie
MIN_HELDERHEID = 60       # minstens één kanaal van de doelkleur is zo fel (in %)
METINGEN = 3              # metingen per potmeter (gemiddelde)
GELUID_RONDE = (659, 784) # toon na ronde 1, 2, ... (stijgt)

HINTS = hw.Hints([
    ("Draai R, G en B", "tot beide gelijk"),
    ("Status-led knipt", "sneller = beter"),
    ("Led brandt vast?", "Hou 1 s stil"),
])


def lees_pots():
    """Gemiddelde van METINGEN metingen per potmeter, in %."""
    return [sum(p.read_u16() for _ in range(METINGEN)) / METINGEN * 100 / 65535
            for p in hw.pots]


def afstand(a, b):
    """Grootste afwijking van één kleurkanaal."""
    return max(abs(x - y) for x, y in zip(a, b))


def nieuwe_kleur(ronde):
    """Willekeurige, voldoende heldere doelkleur voor deze ronde."""
    doel = (0, 0, 0)
    while max(doel) < MIN_HELDERHEID:          # te donkere kleuren overslaan
        doel = (random.randint(0, 100), random.randint(0, 100), random.randint(0, 100))
    hw.set_rgb(hw.ref_led, doel)
    hw.led(0)
    hw.lcd_lines("RGB-match R%d/%d" % (ronde, RONDES), "Draai de knoppen", force=True)
    print("Ronde", ronde, "- doelkleur (R,G,B):", doel)
    return doel


def speel_ronde(ronde):
    """Eén ronde: keert terug zodra de kleur lang genoeg binnen de marge blijft."""
    doel = nieuwe_kleur(ronde)
    stabiel_sinds = None
    laatste_flits = ticks_ms()
    laatste_lcd = ticks_ms() - 1000
    flits_aan = False

    while True:
        hw.poll(HINTS)                         # beheercodes (*...#) en hints
        speler = lees_pots()
        hw.set_rgb(hw.speler_led, speler)
        d = afstand(speler, doel)
        nu = ticks_ms()

        # Winvoorwaarde: kleur moet HOUD_MS stabiel kloppen
        if d <= TOL:
            if stabiel_sinds is None:
                stabiel_sinds = nu
            elif ticks_diff(nu, stabiel_sinds) >= HOUD_MS:
                return
        else:
            stabiel_sinds = None

        # Warm/koud: hoe verder ernaast, hoe trager de status-led knippert
        if FEEDBACK:
            if d <= TOL:
                hw.led(1)
            else:
                interval = 100 + int(d * 10)
                if ticks_diff(nu, laatste_flits) >= interval:
                    flits_aan = not flits_aan
                    hw.led(flits_aan)
                    laatste_flits = nu

        if ticks_diff(nu, laatste_lcd) >= 250:
            hw.lcd_lines("R%d/%d Afw:%3d%%" % (ronde, RONDES, int(d)),
                         "Bijna! Houd vast" if d <= TOL else "Draai de knoppen")
            laatste_lcd = nu

        sleep_ms(10)


def run():
    """Speel puzzel 1 tot hij opgelost is."""
    hw.all_off()
    for ronde in range(1, RONDES + 1):
        speel_ronde(ronde)
        hw.led(1)
        print("Ronde", ronde, "opgelost!")
        if ronde < RONDES:
            hw.lcd_lines("Ronde %d klaar!" % ronde, "Volgende kleur", force=True)
            hw.play([(GELUID_RONDE[min(ronde, len(GELUID_RONDE)) - 1], 180)])
            sleep_ms(1200)

    hw.lcd_lines("*** OPGELOST ***", "Rondes voltooid", force=True)
    hw.play(hw.SOUND_SOLVED)
