# =====================================================================
#  PUZZEL 2: dotmatrix timing  (overgenomen uit case 3, zie wokwi/puzzel2.py)
#  De veilige zone is een HOLLE RECHTHOEK van leds; de opening (binnenkant) is
#  de zone. Een led loopt van links naar rechts over de middelste rij. Druk op
#  de drukknop als hij in de opening staat. 5 keer na elkaar raken = opgelost.
#  Elke ronde wordt de zone kleiner en de led sneller. Knop inhouden = herstart.
# =====================================================================
import random

from codebox.compat import sleep_ms, ticks_ms, ticks_diff, ticks_add
from codebox import hw

AANTAL_SUCCES = 5      # zo vaak na elkaar raken om te winnen
KANSEN = 3             # levens per ronde: een gemiste doorgang of foute druk kost er één
KANS_PAUZE_MS = 400    # na het verliezen van een leven kost een foute druk geen tweede leven
STAP_START_MS = 80     # tijd per stap van de bewegende led bij de eerste poging
STAP_VERSNEL_MS = 15   # zoveel ms sneller na elke geslaagde poging
STAP_MIN_MS = 25       # snelste stap
ZONE_START = 5         # aantal leds in de zone bij de eerste poging
ZONE_MIN = 1           # kleinste zone
ZONE_KRIMP = 1         # zone wordt zoveel leds kleiner na elke geslaagde poging
ZONE_MIN_KOL = 4       # eerste kolom waar de rechthoek (met rand) mag staan
ZONE_HOOGTE = 3        # hoogte van de holle rechthoek in pixels, inclusief rand (minimaal 3)
UITLEG_MS = 1500       # duur van elk uitlegscherm
HOUD_MAX_MS = 1000     # knop langer ingehouden = valsspelen: puzzel herstart

GELUID_RAAK = [(784, 120), (1047, 160)]
GELUID_KANS_KWIJT = (330, 120)
GELUID_INGEHOUDEN = [(294, 120), (294, 120), (587, 240), (440, 240), (415, 120),
                     (392, 240), (349, 240), (294, 120), (349, 120), (392, 120)]

KOLS, RIJEN = hw.KOLS, hw.RIJEN
px = hw.pixels

HINTS = hw.Hints([
    ("Druk als de led", "in het vak staat"),
    ("Kort drukken,", "niet inhouden!"),
    ("Druk net voor", "de led erin komt"),
])


class KnopIngehouden(Exception):
    """De speler houdt de knop langer dan HOUD_MAX_MS in: telt als mislukt."""


def wacht(ms):
    """Wacht ms milliseconden; intussen werken de beheercodes en hints."""
    einde = ticks_add(ticks_ms(), ms)
    while ticks_diff(einde, ticks_ms()) > 0:
        hw.poll(HINTS)
        sleep_ms(10)


def wacht_los():
    """Wacht tot de knop los is. Te lang ingehouden = KnopIngehouden."""
    begin = ticks_ms()
    while hw.knop():
        if ticks_diff(ticks_ms(), begin) > HOUD_MAX_MS:
            raise KnopIngehouden()
        sleep_ms(10)
    sleep_ms(30)


# Smiley van 8x8 pixels (# = aan), midden op de matrix
GEZICHT_OPEN = ("..####..", ".#....#.", "#.#..#.#", "#......#",
                "#.#..#.#", "#..##..#", ".#....#.", "..####..")
GEZICHT_KNIPOOG = ("..####..", ".#....#.", "#.#.##.#", "#......#",
                   "#.#..#.#", "#.####.#", ".#....#.", "..####..")


def toon_gezicht(gezicht):
    x0 = (KOLS - 8) // 2
    px.fill(0)
    for y, rij in enumerate(gezicht):
        for x, t in enumerate(rij):
            if t == "#":
                px.pixel(x0 + x, y, 1)
    px.write()


def straf_ingehouden():
    """Knop ingehouden: knipogend gezicht, deuntje en wachten tot de knop los is."""
    hw.buzz_off()
    hw.lcd_lines("Niet inhouden!", "Terug naar 0/%d" % AANTAL_SUCCES, force=True)
    toon_gezicht(GEZICHT_OPEN)
    sleep_ms(400)
    toon_gezicht(GEZICHT_KNIPOOG)
    hw.play(GELUID_INGEHOUDEN)
    sleep_ms(300)
    hw.fill_matrix(False)
    if hw.knop():
        hw.lcd_lines("Niet inhouden!", "Laat de knop los", force=True)
        while hw.knop():
            sleep_ms(10)
    sleep_ms(500)


def wacht_stap(ms):
    """Wacht ms milliseconden; True zodra de knop wordt ingedrukt."""
    einde = ticks_add(ticks_ms(), ms)
    while ticks_diff(einde, ticks_ms()) > 0:
        if hw.knop():
            return True
        hw.poll(HINTS)
        sleep_ms(2)
    return False


def stap_ms(succes):
    return max(STAP_MIN_MS, STAP_START_MS - succes * STAP_VERSNEL_MS)


def zone_lengte(nr):
    return max(ZONE_MIN, ZONE_START - nr * ZONE_KRIMP)


def nieuwe_zones():
    """Nieuwe volgorde van zones (telkens op een andere rij, steeds kleiner)."""
    zones = []
    vorige_rij = -1
    while len(zones) < AANTAL_SUCCES:
        rij = random.randint(0, RIJEN - ZONE_HOOGTE)
        if rij == vorige_rij:
            continue
        lengte = zone_lengte(len(zones))
        x0 = random.randint(ZONE_MIN_KOL + 1, KOLS - 1 - lengte)
        zones.append((rij, tuple(range(x0, x0 + lengte))))
        vorige_rij = rij
    return zones


def rij_led(zone):
    return zone[0] + ZONE_HOOGTE // 2


def teken(zone, pos=None):
    """Holle rechthoek en (optioneel) de bewegende led op kolom pos."""
    rij, kols = zone
    links, rechts = kols[0] - 1, kols[-1] + 1
    px.fill(0)
    for x in range(links, rechts + 1):
        px.pixel(x, rij, 1)
        px.pixel(x, rij + ZONE_HOOGTE - 1, 1)
    for y in range(rij, rij + ZONE_HOOGTE):
        px.pixel(links, y, 1)
        px.pixel(rechts, y, 1)
    if pos is not None:
        op_rand = pos in (links, rechts)        # op de rand wordt de led een gaatje
        px.pixel(pos, rij_led(zone), 0 if op_rand else 1)
    px.write()


def flits_zone(zone, keer=2):
    rij, kols = zone
    for _ in range(keer):
        px.fill(0)
        for y in range(rij, rij + ZONE_HOOGTE):
            for x in range(kols[0] - 1, kols[-1] + 2):
                px.pixel(x, y, 1)
        px.write()
        sleep_ms(150)
        hw.fill_matrix(False)
        sleep_ms(120)


def kans_kwijt_piep():
    hw.buzz_on(GELUID_KANS_KWIJT[0])


def poging(zone, ms_per_stap, kansen, kop):
    """Eén poging met de gedeelde levens. Geeft (geraakt, kansen) terug.
    kop = bovenste LCD-regel (stand van de reeks)."""
    rij, kols = zone
    wacht_los()
    teken(zone)
    wacht(800)

    pos = 0
    laatste_verlies = None
    piep_tot = None
    while True:
        teken(zone, pos)
        if wacht_stap(ms_per_stap):
            if pos not in kols and laatste_verlies is not None and \
                    ticks_diff(ticks_ms(), laatste_verlies) < KANS_PAUZE_MS:
                wacht_los()                        # vlak na een verloren leven: niet nog eens
                pos = (pos + 1) % KOLS
                continue
            hw.buzz_off()
            wacht_los()
            if pos in kols:
                return True, kansen
            kansen -= 1                            # foute druk
            if kansen <= 0:
                return False, 0
            hw.lcd_lines(kop, "Kansen over: %d" % kansen)
            hw.tone(*GELUID_KANS_KWIJT)
            sleep_ms(480)
            teken(zone)
            wacht(500)
            pos = 0
            laatste_verlies = None
            continue

        if piep_tot is not None and ticks_diff(ticks_ms(), piep_tot) >= 0:
            hw.buzz_off()
            piep_tot = None

        if pos == kols[-1]:                        # led verlaat de zone zonder druk
            kansen -= 1
            if kansen <= 0:
                hw.buzz_off()
                return False, 0
            laatste_verlies = ticks_ms()
            kans_kwijt_piep()
            piep_tot = ticks_add(ticks_ms(), GELUID_KANS_KWIJT[1])
            hw.lcd_lines(kop, "Kansen over: %d" % kansen)

        pos = (pos + 1) % KOLS


def uitleg():
    hw.lcd_lines("Puzzel 2: Timing", "Stop de led", force=True)
    wacht(UITLEG_MS)
    hw.lcd_lines("in de rechthoek", "Druk op de knop!", force=True)
    wacht(UITLEG_MS)


def opgelost(laatste_zone):
    hw.lcd_lines("*** OPGELOST ***", "%dx na elkaar" % AANTAL_SUCCES, force=True)
    flits_zone(laatste_zone, keer=1)
    for _ in range(3):
        hw.fill_matrix(True)
        sleep_ms(150)
        hw.fill_matrix(False)
        sleep_ms(100)
    hw.fill_matrix(True)
    hw.play(hw.SOUND_SOLVED)
    hw.fill_matrix(False)


def run():
    """Speel puzzel 2 tot hij opgelost is."""
    hw.all_off()
    uitleg()

    succes = 0
    zones = nieuwe_zones()
    kansen = KANSEN

    while succes < AANTAL_SUCCES:
        kop = "Raak:%d/%d Zone:%d" % (succes, AANTAL_SUCCES, zone_lengte(succes))
        hw.lcd_lines(kop, "Kansen over: %d" % kansen)
        try:
            geraakt, kansen = poging(zones[succes], stap_ms(succes), kansen, kop)
        except KnopIngehouden:
            straf_ingehouden()
            succes, kansen, zones = 0, KANSEN, nieuwe_zones()
            continue

        if geraakt:
            succes += 1
            kansen = KANSEN
            if succes < AANTAL_SUCCES:
                hw.lcd_lines("Raak! %d/%d" % (succes, AANTAL_SUCCES), "Kleiner+sneller", force=True)
                hw.play(GELUID_RAAK)
                flits_zone(zones[succes - 1])
                sleep_ms(300)
        else:
            succes, kansen, zones = 0, KANSEN, nieuwe_zones()
            hw.lcd_lines("Mis! Terug: 0/%d" % AANTAL_SUCCES, "Kansen op!", force=True)
            hw.play(hw.SOUND_FAIL)
            hw.flash_matrix()
            sleep_ms(400)

    opgelost(zones[-1])
