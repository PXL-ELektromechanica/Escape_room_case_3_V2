# =====================================================================
#  ESCAPE ROOM BOX - PUZZEL 2: dotmatrix timing
#  Een zone = (bovenste rij, kolommen van de opening). De veilige zone is een HOLLE
#  RECHTHOEK van leds die aan staan: de opening (binnenkant) is de veilige zone, de rand
#  zit er 1 pixel omheen. De bewegende led loopt van links naar rechts over de middelste
#  rij van de rechthoek. Raakt hij de rand, dan toont hij als gaatje in de rand.
#  Instellingen: P2_... in instellingen.py
# =====================================================================
import time
import random
from instellingen import *
from hardware import lcd, matrix, KNOP
from hulp import speel, piep, piep_bijwerken, stop_piep, vul, flits_alles, alles_uit


class KnopIngehouden(Exception):
    """De speler houdt de knop langer dan P2_HOUD_MAX_MS in: telt als mislukt."""


def knop():
    return KNOP.value() == 1


def wacht_los():
    """Wacht tot de knop los is (voorkomt dubbele drukken).
    Blijft de knop langer dan P2_HOUD_MAX_MS ingedrukt, dan volgt KnopIngehouden."""
    begin = time.ticks_ms()
    while knop():
        if time.ticks_diff(time.ticks_ms(), begin) > P2_HOUD_MAX_MS:
            raise KnopIngehouden()
        time.sleep_ms(10)
    time.sleep_ms(30)


# Smiley van 8x8 pixels (# = aan), midden op de matrix. Eerst gewoon, dan met een knipoog (Sans-stijl).
GEZICHT_OPEN = ("..####..",
                ".#....#.",
                "#.#..#.#",
                "#......#",
                "#.#..#.#",
                "#..##..#",
                ".#....#.",
                "..####..")

GEZICHT_KNIPOOG = ("..####..",
                   ".#....#.",
                   "#.#.##.#",     # Linkeroog open (#.#.), rechteroog dicht/knipoog (##)
                   "#......#",
                   "#.#..#.#",
                   "#.####.#",     # Bredere/vlakkere glimlach met tanden-effect (####)
                   ".#....#.",
                   "..####..")

def toon_gezicht(gezicht):
    """Teken een 8x8-gezicht in het midden van de matrix."""
    x0 = (KOLS - 8) // 2
    matrix.fill(0)
    for y, rij in enumerate(gezicht):
        for x, teken_ in enumerate(rij):
            if teken_ == "#":
                matrix.pixel(x0 + x, y, 1)
    matrix.write()


def straf_ingehouden():
    """Knop ingehouden: knipogend gezicht, deuntje, uitleg en wachten tot de knop los is."""
    stop_piep()
    lcd.toon(0, "Niet inhouden!")
    lcd.toon(1, "Terug naar 0/%d" % P2_AANTAL_SUCCES)
    toon_gezicht(GEZICHT_OPEN)
    time.sleep_ms(400)
    toon_gezicht(GEZICHT_KNIPOOG)
    speel(GELUID_INGEHOUDEN, VOLUME_ZACHT)
    time.sleep_ms(300)
    vul(0)
    if knop():
        lcd.toon(1, "Laat de knop los")
        while knop():
            time.sleep_ms(10)
    time.sleep_ms(500)


def wacht_stap(ms):
    """Wacht ms milliseconden; geeft True terug zodra de knop wordt ingedrukt."""
    einde = time.ticks_add(time.ticks_ms(), ms)
    while time.ticks_diff(einde, time.ticks_ms()) > 0:
        if knop():
            return True
        piep_bijwerken()
        time.sleep_ms(2)
    return False


def stap_ms(succes):
    """Tijd per stap bij het aantal geslaagde pogingen: wordt steeds sneller."""
    return max(P2_STAP_MIN_MS, P2_STAP_START_MS - succes * P2_STAP_VERSNEL_MS)


def zone_lengte(nr):
    """Lengte van de zone bij geslaagde poging nr (0, 1, 2, ...): wordt steeds kleiner."""
    return max(P2_ZONE_MIN, P2_ZONE_START - nr * P2_ZONE_KRIMP)


def nieuwe_zones():
    """Een nieuwe volgorde van zones (telkens op een andere rij, steeds kleiner)."""
    zones = []
    vorige_rij = -1
    while len(zones) < P2_AANTAL_SUCCES:
        rij = random.randint(0, RIJEN - P2_ZONE_HOOGTE)    # bovenste rij van de rechthoek
        if rij == vorige_rij:
            continue
        lengte = zone_lengte(len(zones))
        # linkerrand minstens op P2_ZONE_MIN_KOL, rechterrand binnen de matrix
        x0 = random.randint(P2_ZONE_MIN_KOL + 1, KOLS - 1 - lengte)
        zones.append((rij, tuple(range(x0, x0 + lengte))))
        vorige_rij = rij
    return zones


def rij_led(zone):
    """De rij waarop de bewegende led loopt (het midden van de rechthoek)."""
    return zone[0] + P2_ZONE_HOOGTE // 2


def teken(zone, pos=None):
    """Teken de holle rechthoek en (optioneel) de bewegende led op kolom pos."""
    rij, kols = zone
    links, rechts = kols[0] - 1, kols[-1] + 1
    matrix.fill(0)
    for x in range(links, rechts + 1):
        matrix.pixel(x, rij, 1)                          # bovenrand
        matrix.pixel(x, rij + P2_ZONE_HOOGTE - 1, 1)     # onderrand
    for y in range(rij, rij + P2_ZONE_HOOGTE):
        matrix.pixel(links, y, 1)                        # linkerrand
        matrix.pixel(rechts, y, 1)                       # rechterrand
    if pos is not None:
        # op de rand (die al brandt) wordt de led een gaatje, anders is hij niet te zien
        op_rand = pos in (links, rechts)
        matrix.pixel(pos, rij_led(zone), 0 if op_rand else 1)
    matrix.write()


def flits_zone(zone, keer=2):
    """De rechthoek vult zich en knippert als massief blok: geraakt."""
    rij, kols = zone
    for _ in range(keer):
        matrix.fill(0)
        for y in range(rij, rij + P2_ZONE_HOOGTE):
            for x in range(kols[0] - 1, kols[-1] + 2):
                matrix.pixel(x, y, 1)
        matrix.write()
        time.sleep_ms(150)
        vul(0)
        time.sleep_ms(120)


def poging(zone, ms_per_stap, kansen):
    """Eén poging met de gedeelde levens ('kansen'). Geeft (geraakt, kansen) terug.
    Een doorgang zonder drukken OF een foute druk kost een kans.
    Bij 0 kansen is de reeks mislukt."""
    rij, kols = zone
    wacht_los()
    teken(zone)
    time.sleep_ms(800)  # zone even tonen voor de led start

    pos = 0
    laatste_verlies = None  # tijdstip waarop het laatste leven verloren ging
    while True:
        teken(zone, pos)
        if wacht_stap(ms_per_stap):
            if pos not in kols and laatste_verlies is not None and \
                    time.ticks_diff(time.ticks_ms(), laatste_verlies) < P2_KANS_PAUZE_MS:
                # druk vlak na een verloren leven (bv. net uit de zone): geen tweede leven kwijt
                wacht_los()
                pos = (pos + 1) % KOLS
                continue
            stop_piep()
            wacht_los()
            if pos in kols:
                return True, kansen
            # foute druk: kost een kans, zelfde zone opnieuw
            kansen -= 1
            if kansen <= 0:
                return False, 0
            piep(*GELUID_KANS_KWIJT)
            lcd.toon(1, "Kansen over: %d" % kansen)
            time.sleep_ms(GELUID_KANS_KWIJT[1])
            stop_piep()
            time.sleep_ms(480)
            teken(zone)
            time.sleep_ms(500)
            pos = 0
            laatste_verlies = None  # led start opnieuw, nieuwe tel
            continue

        # de led verlaat de zone zonder druk: kost een kans
        if pos == kols[-1]:
            kansen -= 1
            if kansen <= 0:
                stop_piep()
                return False, 0
            laatste_verlies = time.ticks_ms()
            piep(*GELUID_KANS_KWIJT)
            lcd.toon(1, "Kansen over: %d" % kansen)

        pos = (pos + 1) % KOLS


def uitleg():
    """Uitleg in 2 schermen, daarna start de puzzel vanzelf."""
    lcd.toon(0, "Puzzel 2: Timing")
    lcd.toon(1, "Stop de led")
    time.sleep_ms(P2_UITLEG_MS)
    lcd.toon(0, "in de rechthoek")
    lcd.toon(1, "Druk op de knop!")
    time.sleep_ms(P2_UITLEG_MS)


def opgelost(laatste_zone):
    lcd.toon(0, "*** OPGELOST ***")
    lcd.toon(1, "%dx na elkaar" % P2_AANTAL_SUCCES)
    print("OPGELOST! Puzzel 2 voltooid.")

    flits_zone(laatste_zone, keer=1)
    for _ in range(3):
        vul(1)
        time.sleep_ms(150)
        vul(0)
        time.sleep_ms(100)
    vul(1)
    speel(GELUID_OPGELOST)


def start():
    """Speel puzzel 2 tot hij opgelost is."""
    alles_uit()
    uitleg()

    succes = 0
    zones = nieuwe_zones()
    kansen = P2_KANSEN

    while succes < P2_AANTAL_SUCCES:
        lcd.toon(0, "Raak:%d/%d Zone:%d" % (succes, P2_AANTAL_SUCCES, zone_lengte(succes)))
        lcd.toon(1, "Kansen over: %d" % kansen)
        try:
            geraakt, kansen = poging(zones[succes], stap_ms(succes), kansen)
        except KnopIngehouden:
            print("Knop ingehouden: puzzel 2 herstart")
            straf_ingehouden()
            succes = 0
            kansen = P2_KANSEN
            zones = nieuwe_zones()
            continue
        print("Poging", succes + 1, "- stap:", stap_ms(succes), "ms - kansen:", kansen,
              "- geraakt:", geraakt)

        if geraakt:
            succes += 1
            kansen = P2_KANSEN  # nieuwe ronde: levens weer vol
            if succes < P2_AANTAL_SUCCES:
                lcd.toon(0, "Raak! %d/%d" % (succes, P2_AANTAL_SUCCES))
                lcd.toon(1, "Kleiner+sneller")
                speel(GELUID_RAAK)
                flits_zone(zones[succes - 1])
                time.sleep_ms(300)
        else:
            succes = 0
            kansen = P2_KANSEN       # levens weer vol bij een nieuwe reeks
            zones = nieuwe_zones()   # nieuwe volgorde, zodat patronen niet uit het hoofd te leren zijn
            lcd.toon(0, "Mis! Terug: 0/%d" % P2_AANTAL_SUCCES)
            lcd.toon(1, "Kansen op!")
            speel(GELUID_FOUT, VOLUME_ZACHT)
            flits_alles()
            time.sleep_ms(400)

    opgelost(zones[-1])