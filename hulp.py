# =====================================================================
#  ESCAPE ROOM BOX - HULPFUNCTIES: keypad, geluid, leds, matrix
# =====================================================================
import time
from instellingen import *
from hardware import BUZZER, TOETSEN, RIJ_PINNEN, KOL_PINNEN, REF, SPELER, STATUS, matrix, lcd
from communicatie import bijhouden, neem_commando, neem_reset


# ---------- Keypad ----------
def lees_toets():
    """Geeft het teken van de ingedrukte toets terug, of None."""
    for r, rij in enumerate(RIJ_PINNEN):
        rij.value(1)
        for c, kol in enumerate(KOL_PINNEN):
            if kol.value():
                rij.value(0)
                return TOETSEN[r][c]
        rij.value(0)
    return None


def wacht_toets():
    """Wacht op een toetsdruk en geeft het teken terug zodra de toets weer los is.
    Komt er intussen een commando via MQTT binnen, dan wordt die code teruggegeven (bv. "*1234#").
    Een reset via MQTT gooit Reset."""
    while True:
        bijhouden(herverbinden=True)
        if neem_reset():
            raise Reset("mqtt")
        commando = neem_commando()
        if commando:
            return commando
        code_bijwerken()
        toets = lees_toets()
        if toets is not None:
            toets_klik()                         # feedback meteen bij het indrukken
            while lees_toets() is not None:
                piep_bijwerken()
                time.sleep_ms(10)
            wacht_klik_klaar()
            time.sleep_ms(30)
            return toets
        time.sleep_ms(20)


def wacht_op_toets(gewenst):
    """Wacht tot de gewenste toets ingedrukt en weer losgelaten is.
    Intussen kan er een code ingetikt worden (bv. *0000# of *7777#)."""
    while True:
        toets = wacht_toets()
        if len(toets) == 1 and code_toets(toets) is None and toets == gewenst:
            return


# ---------- Codes intikken: overal hetzelfde ----------
# Een code is altijd * + CODE_CIJFERS cijfers + #. Zodra * ingedrukt wordt, toont de tweede
# LCD-regel "Code: " met een blokje per cijfer: de cijfers zelf blijven verborgen.
# Deze codes werken op ELK moment, ook midden in een puzzel:
#   CODE_RESET     -> Reset            (terug naar inactief)
#   CODE_TEST      -> NaarTestmenu     (naar het testmenu)
#   CODE_OVERSLAAN -> PuzzelOverslaan  (huidige puzzel overslaan; alleen tijdens een puzzel)
class Reset(Exception):
    """Terug naar inactief (CODE_RESET op het keypad of Commando/Reset via MQTT)."""


class NaarTestmenu(Exception):
    """CODE_TEST ingetikt: naar het testmenu."""


class PuzzelOverslaan(Exception):
    """CODE_OVERSLAAN ingetikt tijdens een puzzel: die puzzel telt als klaar."""


MASKER = "\xff"                 # vol blokje op de LCD (HD44780): verbergt de cijfers

_invoer = ""                    # code in opbouw, bv. "*25"; "" = geen code bezig
_invoer_tijd = 0                # tijdstip van de laatste toets van de code
_melding_tot = None             # "Foute code" blijft tot dit tijdstip staan
_in_puzzel = False              # True terwijl een puzzel loopt (voor CODE_OVERSLAAN)
_vorige = None                  # vorige toets bij het scannen tijdens een puzzel
_check = 0


def in_puzzel(aan):
    """main.py zet dit aan zolang een puzzel loopt: dan werkt CODE_OVERSLAAN."""
    global _in_puzzel
    _in_puzzel = aan


def _toon_invoer():
    n = len(_invoer) - 1
    if n >= CODE_CIJFERS:
        lcd.overlay(1, "Code: " + MASKER * n + " druk#")
    else:
        lcd.overlay(1, "Code: " + MASKER * n + "_" * (CODE_CIJFERS - n))


def code_bijwerken():
    """Regelmatig oproepen: haalt "Foute code" weg na een tijdje en vergeet een
    code waarvan te lang geen toets meer kwam (CODE_TIMEOUT_MS)."""
    global _invoer, _melding_tot
    nu = time.ticks_ms()
    if _melding_tot is not None and time.ticks_diff(nu, _melding_tot) >= 0:
        _melding_tot = None
        if not _invoer:
            lcd.overlay_uit()
    if _invoer and time.ticks_diff(nu, _invoer_tijd) > CODE_TIMEOUT_MS:
        _invoer = ""
        lcd.overlay_uit()


def code_toets(toets, geldig=()):
    """Verwerk een toets voor het intikken van een code. Geeft terug:
      None  de toets hoort niet bij een code (er is geen * gedrukt): de aanroeper mag hem gebruiken
      ""    de toets is verwerkt als deel van een code (nog niet af, of foute code)
      code  een code uit geldig is volledig ingetikt (bv. "*1234#")
    De algemene codes (CODE_RESET, CODE_TEST, CODE_OVERSLAAN) gooien een uitzondering,
    tenzij ze in geldig staan (dan krijgt de aanroeper ze terug)."""
    global _invoer, _invoer_tijd, _melding_tot
    code_bijwerken()
    if toets == "*":
        _invoer = "*"
    elif not _invoer:
        return None
    elif toets == "#":
        code = _invoer + "#"
        _invoer = ""
        return _code_klaar(code, geldig)
    elif len(_invoer) <= CODE_CIJFERS:          # _invoer bevat ook de *
        _invoer += toets
    else:                                       # alle cijfers staan er al
        speel(GELUID_TOETS_FOUT, VOLUME_ZACHT)
    _invoer_tijd = time.ticks_ms()
    _melding_tot = None
    _toon_invoer()
    return ""


def _code_klaar(code, geldig):
    global _melding_tot
    if code in geldig:
        lcd.overlay_uit()
        speel(GELUID_CODE_OK, VOLUME_ZACHT)
        return code
    if code == CODE_RESET:
        lcd.overlay_uit()
        raise Reset("keypad")
    if code == CODE_TEST:
        lcd.overlay_uit()
        speel(GELUID_CODE_OK, VOLUME_ZACHT)
        raise NaarTestmenu()
    if code == CODE_OVERSLAAN and _in_puzzel:
        lcd.overlay_uit()
        speel(GELUID_CODE_OK, VOLUME_ZACHT)
        raise PuzzelOverslaan()
    lcd.overlay(1, "Foute code")
    _melding_tot = time.ticks_add(time.ticks_ms(), 900)
    speel(GELUID_FOUT, VOLUME_ZACHT)
    return ""


def nieuwe_toets():
    """Scant het keypad zonder te wachten (ten hoogste om de 30 ms, dat ontdendert ook).
    Geeft (toets, hoort_bij_code) terug bij een NIEUWE toetsdruk, anders (None, False).
    Toetsen van een code gaan naar code_toets() en krijgen een klik."""
    global _vorige, _check
    nu = time.ticks_ms()
    if time.ticks_diff(nu, _check) < 30:
        return None, False
    _check = nu
    toets = lees_toets()
    if toets == _vorige:
        return None, False
    _vorige = toets
    if toets is None:
        return None, False
    hoort_bij_code = code_toets(toets) is not None
    if hoort_bij_code:
        toets_klik()
    return toets, hoort_bij_code


def controleer_codes():
    """Regelmatig oproepen in de puzzels (gebeurt vanzelf in wacht_ms): leest codes op het
    keypad en een reset via MQTT. Op de Pico worden hier ook de MQTT-berichten opgehaald."""
    bijhouden()
    if neem_reset():
        raise Reset("mqtt")
    nieuwe_toets()
    code_bijwerken()
    piep_bijwerken()


def wacht_ms(ms):
    """Zoals time.sleep_ms(), maar blijft intussen codes lezen (zie controleer_codes).
    Gebruik dit in de puzzels in plaats van time.sleep_ms()."""
    if ms <= 10:
        controleer_codes()
        time.sleep_ms(ms)
        return
    einde = time.ticks_add(time.ticks_ms(), ms)
    while True:
        rest = time.ticks_diff(einde, time.ticks_ms())
        if rest <= 0:
            return
        controleer_codes()
        time.sleep_ms(min(10, rest))


def code_vergeten():
    """Een half ingetikte code wissen (bv. na een reset)."""
    global _invoer, _melding_tot
    _invoer = ""
    _melding_tot = None
    lcd.overlay_uit()


def wacht_keypad_los():
    """Wacht tot er geen toets meer ingedrukt is (bv. de # van een code)."""
    global _vorige
    while lees_toets() is not None:
        time.sleep_ms(10)
    _vorige = None


# ---------- Geluid ----------
_piep_tot = None


def speel(noten, volume=VOLUME_HARD):
    """Speel tonen (frequentie in Hz, duur in ms) en wacht tot ze klaar zijn."""
    for freq, ms in noten:
        BUZZER.freq(freq)
        BUZZER.duty_u16(volume)
        time.sleep_ms(ms)
        BUZZER.duty_u16(0)
        time.sleep_ms(40)


def piep(freq, ms, volume=VOLUME_ZACHT):
    """Start een toon zonder te wachten; piep_bijwerken() zet hem na ms weer uit."""
    global _piep_tot
    BUZZER.freq(freq)
    BUZZER.duty_u16(volume)
    _piep_tot = time.ticks_add(time.ticks_ms(), ms)


def piep_bijwerken():
    """Zet een piep van piep() uit zodra zijn tijd om is (regelmatig oproepen)."""
    if _piep_tot is not None and time.ticks_diff(time.ticks_ms(), _piep_tot) >= 0:
        stop_piep()


def stop_piep():
    global _piep_tot
    BUZZER.duty_u16(0)
    _piep_tot = None


def toets_klik():
    """Korte klik als feedback bij een toetsdruk (zonder te wachten)."""
    if TOETS_FEEDBACK:
        piep(GELUID_TOETS[0], GELUID_TOETS[1], VOLUME_TOETS)


def wacht_klik_klaar():
    """Laat een lopende klik uitklinken (max. de duur van GELUID_TOETS)."""
    while _piep_tot is not None:
        piep_bijwerken()
        time.sleep_ms(2)


# ---------- Leds en matrix ----------
def zet_led(led, waarden):
    """Zet RGB-leds op basis van percentages (0..100)."""
    for pwm, w in zip(led, waarden):
        pwm.duty_u16(int(w * 65535 / 100))


def vul(aan):
    """Zet alle pixels van de matrix aan (1) of uit (0)."""
    matrix.fill(aan)
    matrix.write()


def flits_alles(keer=3):
    """Alle pixels knipperen."""
    for _ in range(keer):
        vul(1)
        time.sleep_ms(150)
        vul(0)
        time.sleep_ms(120)


def alles_uit():
    """Zet alle leds, de matrix en de buzzer uit."""
    zet_led(REF, UIT)
    zet_led(SPELER, UIT)
    STATUS.value(0)
    vul(0)
    stop_piep()