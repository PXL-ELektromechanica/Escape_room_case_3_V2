# =====================================================================
#  PUZZEL 3: de weerstand bepalen  (overgenomen uit case 3, zie wokwi/puzzel3.py)
#  Bouw een netwerk met de gevraagde weerstand; elk juist netwerk onthult een
#  cijfer van de code voor de volgende box.
#  Simulatie: toets 1-8 = weerstand in/uit het netwerk, 9 = serie/parallel,
#  0 = alles wissen. De matrix toont het netwerk: 8 blokjes = de weerstanden
#  (vol = gekozen, hol = niet gekozen), daaronder 1 lijn = serie, 2 lijnen = parallel.
#  (De echte meting met de ADS1115 zit in wokwi/puzzel3.py; deze versie is de simulatie.)
# =====================================================================
import random

from codebox.compat import sleep_ms, ticks_ms, ticks_diff
from codebox import hw

CODE = "4721"             # code voor het keypad van de volgende box
TOL = 5                   # tolerantie in %
HOUD_MS = 2000            # zo lang moet de waarde stabiel kloppen (ms)
WEERSTANDEN = (100, 220, 330, 330, 470, 470, 680, 1000)   # de set van de spelers (ohm)
DOEL_MIN = 60             # kleinste doelwaarde (ohm)
DOEL_MAX = 1500           # grootste doelwaarde (ohm)
UITLEG_MS = 1750          # duur van elk uitlegscherm
GELUID_JUIST = [(784, 120), (1047, 200)]

KOLS = hw.KOLS
px = hw.pixels

HINTS = hw.Hints([
    ("1-8: weerst. aan", "9=SER/PAR 0=wis"),
    ("Serie: optellen", "R = R1 + R2"),
    ("Parallel=kleiner", "1/R = 1/R1+1/R2"),
])

toestand = {"aan": [False] * 8, "serie": True}


def meet():
    """Totale weerstand van het gekozen netwerk in ohm. None = open."""
    gekozen = [w for w, a in zip(WEERSTANDEN, toestand["aan"]) if a]
    if not gekozen:
        return None
    if toestand["serie"]:
        return float(sum(gekozen))
    return 1 / sum(1 / w for w in gekozen)


def kandidaten():
    """Doelwaarden die met 2 of 3 weerstanden van de set te maken zijn, behalve
    waarden die al (binnen de tolerantie) overeenkomen met één enkele weerstand."""
    lijst = []
    for mask in range(1, 1 << len(WEERSTANDEN)):
        sel = [w for i, w in enumerate(WEERSTANDEN) if mask >> i & 1]
        if not 2 <= len(sel) <= 3:
            continue
        for r in (float(sum(sel)), 1 / sum(1 / w for w in sel)):
            if not DOEL_MIN <= r <= DOEL_MAX:
                continue
            if any(abs(w - r) <= TOL / 100 * r for w in WEERSTANDEN):
                continue
            lijst.append(round(r))
    return lijst


def kies_doelen(aantal):
    """Kies aantal doelwaarden die onderling minstens 10% verschillen."""
    opties = kandidaten()
    doelen = []
    while len(doelen) < aantal:
        r = random.choice(opties)
        if all(abs(r - d) > 0.10 * max(r, d) for d in doelen):
            doelen.append(r)
    return doelen


def code_tekst(onthuld):
    return onthuld + "_" * (len(CODE) - len(onthuld))


def toon_netwerk():
    """Laat het gekozen netwerk zien op de matrix."""
    px.fill(0)
    for i in range(8):
        x0 = 4 * i                                   # blokje van 3 x 4 pixels per weerstand
        for dx in range(3):
            for y in range(4):
                if toestand["aan"][i] or dx in (0, 2) or y in (0, 3):
                    px.pixel(x0 + dx, y, 1)
    for x in range(KOLS):
        px.pixel(x, 6 if toestand["serie"] else 7, 1)   # serie: 1 lijn
        if not toestand["serie"]:
            px.pixel(x, 5, 1)                           # parallel: 2 lijnen
    px.write()


def verwerk_toets(k):
    """Een toets past het netwerk aan."""
    if k is None or k not in "0123456789":
        return
    if k in "12345678":
        i = int(k) - 1
        toestand["aan"][i] = not toestand["aan"][i]
    elif k == "9":
        toestand["serie"] = not toestand["serie"]
    elif k == "0":
        toestand["aan"] = [False] * 8
    toon_netwerk()


def wacht(ms):
    """Wacht ms milliseconden; intussen werken de beheercodes en hints."""
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        hw.poll(HINTS)
        sleep_ms(10)


def uitleg():
    toestand["aan"] = [False] * 8
    toestand["serie"] = True
    hw.lcd_lines("Puzzel 3: Ohm", "Toets 1-8=weerst", force=True)
    toon_netwerk()
    wacht(UITLEG_MS)
    hw.lcd_lines("9=serie/parallel", "0=alles wissen", force=True)
    wacht(UITLEG_MS)


def zoek_waarde(nr, doel):
    """Wacht tot het netwerk de doelwaarde HOUD_MS lang binnen de tolerantie houdt."""
    rs = None
    stabiel_sinds = None
    was_buiten = False             # pas tellen nadat de waarde eerst buiten de marge was
    laatste_lcd = ticks_ms() - 1000

    while True:
        verwerk_toets(hw.poll(HINTS))      # * opent het beheermenu, cijfers = netwerk

        r = meet()
        if r is None:
            rs = None
        elif rs is None:
            rs = r
        else:
            rs = 0.6 * rs + 0.4 * r        # lichte uitmiddeling tegen flikkeren

        nu = ticks_ms()
        binnen = False
        # Referentie-led: groen = juist, oranje = binnen 20%, rood = ver ernaast
        if rs is None:
            tekst = "Open"
            hw.set_rgb(hw.ref_led, hw.UIT)
        else:
            fout = abs(rs - doel) / doel * 100
            binnen = fout <= TOL
            tekst = "Nu:%d%s" % (round(rs), " OK" if binnen else "")
            hw.set_rgb(hw.ref_led, hw.GROEN if binnen else hw.ORANJE if fout <= 20 else hw.ROOD)

        if binnen:
            if was_buiten:
                if stabiel_sinds is None:
                    stabiel_sinds = nu
                elif ticks_diff(nu, stabiel_sinds) >= HOUD_MS:
                    return
        else:
            stabiel_sinds = None
            was_buiten = True

        if ticks_diff(nu, laatste_lcd) >= 250:
            hw.lcd_lines("%-13s%d/%d" % ("Doel:%d Ohm" % doel, nr + 1, len(CODE)),
                         "%-12s%s" % (tekst, " SER" if toestand["serie"] else " PAR"))
            laatste_lcd = nu

        sleep_ms(30)


def run():
    """Speel puzzel 3 tot alle cijfers van de code onthuld zijn."""
    hw.all_off()
    uitleg()

    doelen = kies_doelen(len(CODE))
    print("Doelwaarden:", doelen)

    onthuld = ""
    for nr, doel in enumerate(doelen):
        zoek_waarde(nr, doel)
        onthuld += CODE[nr]
        hw.set_rgb(hw.ref_led, hw.GROEN)
        hw.lcd_lines("JUIST! Cijfer %d" % (nr + 1), "Code: %s" % code_tekst(onthuld), force=True)
        hw.play(GELUID_JUIST)
        wacht(1800)
        hw.set_rgb(hw.ref_led, hw.UIT)

    hw.set_rgb(hw.ref_led, hw.GROEN)
    hw.lcd_lines("Puzzel 3 klaar!", "Code: %s" % " ".join(CODE), force=True)
    hw.play(hw.SOUND_SOLVED)
