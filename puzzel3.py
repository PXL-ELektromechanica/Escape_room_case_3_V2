# =====================================================================
#  ESCAPE ROOM BOX - PUZZEL 3: de weerstand bepalen
#  Bouw een netwerk met de gevraagde weerstand; elk juist netwerk onthult een cijfer.
#  Simulatie (Wokwi kan geen weerstandsnetwerken meten):
#    toets 1-8 = weerstand in/uit het netwerk, 9 = serie/parallel, 0 = alles wissen
#    de dotmatrix toont het netwerk: 8 blokjes = de weerstanden (vol = gekozen,
#    hol = niet gekozen), daaronder 1 lijn = serie en 2 lijnen = parallel.
#  Echte meting: ADS1115 (kanaal P3_KANAAL_A = punt A, P3_KANAAL_REF = 3V3) + referentieweerstand P3_RREF.
#  Instellingen: P3_... in instellingen.py
# =====================================================================
import time
import random
from instellingen import *
from hardware import i2c, lcd, matrix, REF, P3_SIM
from drivers import ADS1115
from hulp import speel, zet_led, alles_uit, toets_klik, piep_bijwerken, nieuwe_toets, wacht_ms

toestand = {"aan": [False] * 8, "serie": True, "ads": None}


def meet():
    """Totale weerstand tussen A en B in ohm. None = open, 0.0 = kortsluiting."""
    if P3_SIM:
        gekozen = [w for w, a in zip(P3_WEERSTANDEN, toestand["aan"]) if a]
        if not gekozen:
            return None
        if toestand["serie"]:
            return float(sum(gekozen))
        return 1 / sum(1 / w for w in gekozen)

    ads = toestand["ads"]
    v = sum(ads.lees(P3_KANAAL_A) for _ in range(4)) / 4      # spanning op punt A
    if P3_KANAAL_REF is None:
        vref = ADS_VCC                                          # Pi: geen kanaal vrij, vaste voedingsspanning
    else:                                                       # 3V3-voeding (verhouding, dus onafhankelijk van Vcc)
        vref = sum(ads.lees(P3_KANAAL_REF) for _ in range(4)) / 4
    if vref < 1.0:
        return None
    x = v / vref
    if x > 0.985:
        return None                                 # open: niets aangesloten
    if x < 0.005:
        return 0.0                                  # kortsluiting
    return P3_RREF * x / (1 - x)


def kandidaten():
    """Doelwaarden die met 2 of 3 weerstanden van de set te maken zijn, behalve
    waarden die al (binnen de tolerantie) overeenkomen met een enkele weerstand."""
    lijst = []
    for mask in range(1, 1 << len(P3_WEERSTANDEN)):
        sel = [w for i, w in enumerate(P3_WEERSTANDEN) if mask >> i & 1]
        if not 2 <= len(sel) <= 3:
            continue
        for r in (float(sum(sel)), 1 / sum(1 / w for w in sel)):
            if not P3_DOEL_MIN <= r <= P3_DOEL_MAX:
                continue
            if any(abs(w - r) <= P3_TOL / 100 * r for w in P3_WEERSTANDEN):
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
    return onthuld + "_" * (len(P3_CODE) - len(onthuld))


def toon_netwerk():
    """Simulatie: laat het gekozen netwerk zien op de matrix."""
    matrix.fill(0)
    for i in range(8):
        x0 = 4 * i                                   # blokje van 3 x 4 pixels per weerstand
        for dx in range(3):
            for y in range(4):
                if toestand["aan"][i] or dx in (0, 2) or y in (0, 3):
                    matrix.pixel(x0 + dx, y, 1)
    for x in range(KOLS):
        matrix.pixel(x, 6 if toestand["serie"] else 7, 1)  # serie: 1 lijn
        if not toestand["serie"]:
            matrix.pixel(x, 5, 1)                          # parallel: 2 lijnen
    matrix.write()


def verwerk_toetsen():
    """Simulatie: een nieuwe toetsdruk past het netwerk aan."""
    piep_bijwerken()                       # klik van de vorige toetsdruk op tijd uitzetten
    toets, code_bezig = nieuwe_toets()     # houdt ook de geheime resetcode in de gaten
    if code_bezig:                         # na een *: mogelijk de resetcode, dus geen weerstand wisselen
        return
    if not (P3_SIM and toets):
        return
    toets_klik()
    if toets in "12345678":
        i = int(toets) - 1
        toestand["aan"][i] = not toestand["aan"][i]
    elif toets == "9":
        toestand["serie"] = not toestand["serie"]
    elif toets == "0":
        toestand["aan"] = [False] * 8
    toon_netwerk()


def uitleg():
    """Uitleg in 2 schermen, daarna start de puzzel vanzelf."""
    lcd.toon(0, "Puzzel 3: Ohm")
    if P3_SIM:
        lcd.toon(1, "Toets 1-8=weerst")
        toestand["aan"] = [False] * 8
        toestand["serie"] = True
        toon_netwerk()
        wacht_ms(P3_UITLEG_MS)
        lcd.toon(0, "9=serie/parallel")
        lcd.toon(1, "0=alles wissen")
    else:
        lcd.toon(1, "Bouw een netwerk")
        toestand["ads"] = ADS1115(i2c, P3_ADS_ADRES)
        wacht_ms(P3_UITLEG_MS)
        lcd.toon(0, "tussen A en B")
        lcd.toon(1, "met weerstanden")
    wacht_ms(P3_UITLEG_MS)


def zoek_waarde(nr, doel):
    """Wacht tot het netwerk de doelwaarde P3_HOUD_MS lang binnen de tolerantie houdt."""
    rs = None                      # gefilterde meting
    stabiel_sinds = None
    was_buiten = False             # pas tellen nadat de waarde eerst buiten de marge is geweest
    laatste_flits = time.ticks_ms()
    flits_aan = False
    laatste_lcd = time.ticks_ms() - 1000
    laatste_print = time.ticks_ms()

    while True:
        verwerk_toetsen()

        r = meet()
        if r is None:
            rs = None
        elif rs is None or r == 0.0:
            rs = r
        else:
            rs = 0.6 * rs + 0.4 * r        # lichte uitmiddeling tegen flikkeren

        nu = time.ticks_ms()
        binnen = False

        # Feedback met de referentie-led: groen = juist, oranje = binnen 20%, rood = ver ernaast
        if rs is None:
            tekst = "Open" if P3_SIM else "Niets verbonden"
            zet_led(REF, UIT)
        elif rs < 5:
            tekst = "Kortsluiting" if P3_SIM else "Kortsluiting!"
            if time.ticks_diff(nu, laatste_flits) >= 150:
                flits_aan = not flits_aan
                laatste_flits = nu
            zet_led(REF, ROOD if flits_aan else UIT)
        else:
            fout = abs(rs - doel) / doel * 100
            binnen = fout <= P3_TOL
            tekst = ("Nu:%d%s" if P3_SIM else "Nu:%d Ohm%s") % (round(rs), " OK" if binnen else "")
            zet_led(REF, GROEN if binnen else ORANJE if fout <= 20 else ROOD)

        # Stabiliteit: binnen de marge en P3_HOUD_MS blijven staan
        if binnen:
            if was_buiten:
                if stabiel_sinds is None:
                    stabiel_sinds = nu
                elif time.ticks_diff(nu, stabiel_sinds) >= P3_HOUD_MS:
                    return
        else:
            stabiel_sinds = None
            was_buiten = True

        if time.ticks_diff(nu, laatste_lcd) >= 250:
            # spatie voor "Ohm", anders lijkt de O op een 0; voortgang rechts uitgelijnd
            lcd.toon(0, "%-13s%d/%d" % ("Doel:%d Ohm" % doel, nr + 1, len(P3_CODE)))
            if P3_SIM:   # tweede regel: meting + SER(ie) of PAR(allel)
                lcd.toon(1, "%-12s%s" % (tekst, " SER" if toestand["serie"] else " PAR"))
            else:
                lcd.toon(1, tekst)
            laatste_lcd = nu

        if time.ticks_diff(nu, laatste_print) >= 500:
            print("doel:", doel, "| gemeten:", None if rs is None else round(rs, 1))
            laatste_print = nu

        wacht_ms(30)


def start():
    """Speel puzzel 3 tot alle cijfers van de code onthuld zijn."""
    alles_uit()
    uitleg()

    doelen = kies_doelen(len(P3_CODE))
    print("Doelwaarden:", doelen)

    onthuld = ""
    for nr, doel in enumerate(doelen):
        zoek_waarde(nr, doel)

        # Cijfer onthuld
        onthuld += P3_CODE[nr]
        zet_led(REF, GROEN)
        lcd.toon(0, "JUIST! Cijfer %d" % (nr + 1))
        lcd.toon(1, "Code: %s" % code_tekst(onthuld))
        speel(GELUID_JUIST)
        wacht_ms(1800)
        zet_led(REF, UIT)

    zet_led(REF, GROEN)
    lcd.toon(0, "Puzzel 3 klaar!")
    lcd.toon(1, "Code: %s" % " ".join(P3_CODE))
    print("OPGELOST! Code:", P3_CODE)
    speel(GELUID_OPGELOST)