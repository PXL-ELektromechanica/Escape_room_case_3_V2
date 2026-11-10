# =====================================================================
#  ESCAPE ROOM BOX - HULPFUNCTIES: keypad, geluid, leds, matrix
# =====================================================================
import time
from instellingen import *
from hardware import BUZZER, TOETSEN, RIJ_PINNEN, KOL_PINNEN, REF, SPELER, STATUS, matrix
from communicatie import bijhouden, neem_commando, neem_noodreset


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
    Komt er intussen een commando via MQTT binnen, dan wordt die code teruggegeven (bv. "*1234#")."""
    while True:
        bijhouden(herverbinden=True)
        if neem_noodreset():
            raise NoodReset("mqtt")
        commando = neem_commando()
        if commando:
            return commando
        toets = lees_toets()
        if toets is not None:
            toets_klik()                         # feedback meteen bij het indrukken
            while lees_toets() is not None:
                piep_bijwerken()
                time.sleep_ms(10)
            wacht_klik_klaar()
            time.sleep_ms(30)
            volg_reset(toets)
            return toets
        time.sleep_ms(20)


# ---------- Geheime resetcode (CODE_NOODRESET) ----------
class NoodReset(Exception):
    """De geheime resetcode is ingetikt: main.py zet de doos terug op inactief."""


_reset_invoer = ""           # code in opbouw, bv. "*25"; "" = geen code bezig
_reset_vorige = None         # vorige toets bij het scannen tijdens een puzzel
_reset_check = 0
_reset_tijd = 0             # tijdstip van de laatste toets van de code in opbouw


def volg_reset(toets):
    """Geef elke nieuwe toetsdruk door. Gooit NoodReset zodra CODE_NOODRESET volledig is.
    Geeft True terug als de toets bij een code in opbouw hoort (dus na een *)."""
    global _reset_invoer, _reset_tijd
    if not CODE_NOODRESET or toets is None or len(toets) != 1:
        return False
    nu = time.ticks_ms()
    if _reset_invoer and time.ticks_diff(nu, _reset_tijd) > CODE_NOODRESET_MS:
        _reset_invoer = ""                         # te lang gewacht: code vergeten
    _reset_tijd = nu
    if toets == "*":
        _reset_invoer = "*"
        return True
    if not _reset_invoer:
        return False
    if toets == "#":
        code = _reset_invoer + "#"
        _reset_invoer = ""
        if code == CODE_NOODRESET:
            print("Geheime resetcode: terug naar inactief")
            raise NoodReset("keypad")
        return True
    if len(_reset_invoer) < len(CODE_NOODRESET) - 1:
        _reset_invoer += toets
    else:
        _reset_invoer = "!" * len(CODE_NOODRESET)   # te veel cijfers: deze code kan niet meer kloppen
    return True


def nieuwe_toets():
    """Scant het keypad zonder te wachten (ten hoogste om de 30 ms, dat ontdendert ook).
    Geeft (toets, hoort_bij_code) terug bij een NIEUWE toetsdruk, anders (None, False).
    Elke nieuwe toets gaat naar volg_reset(), die NoodReset kan gooien."""
    global _reset_vorige, _reset_check
    nu = time.ticks_ms()
    if time.ticks_diff(nu, _reset_check) < 30:
        return None, False
    _reset_check = nu
    toets = lees_toets()
    if toets == _reset_vorige:
        return None, False
    _reset_vorige = toets
    if toets is None:
        return None, False
    return toets, volg_reset(toets)


def controleer_reset():
    """Regelmatig oproepen in de lussen van de puzzels die het keypad niet zelf gebruiken:
    kijkt stil (zonder klik) of de geheime resetcode ingetikt wordt, en of er via MQTT een
    reset binnenkwam. Op de Pico worden hier ook de MQTT-berichten opgehaald."""
    bijhouden()
    if neem_noodreset():
        raise NoodReset("mqtt")
    if CODE_NOODRESET:
        nieuwe_toets()


def wacht_ms(ms):
    """Zoals time.sleep_ms(), maar blijft intussen letten op een reset (keypad of MQTT).
    Gebruik dit in de puzzels in plaats van time.sleep_ms()."""
    if ms <= 10:
        controleer_reset()
        time.sleep_ms(ms)
        return
    einde = time.ticks_add(time.ticks_ms(), ms)
    while True:
        rest = time.ticks_diff(einde, time.ticks_ms())
        if rest <= 0:
            return
        controleer_reset()
        time.sleep_ms(min(10, rest))


def wacht_keypad_los():
    """Wacht tot er geen toets meer ingedrukt is (bv. de # van de resetcode)."""
    global _reset_vorige
    while lees_toets() is not None:
        time.sleep_ms(10)
    _reset_vorige = None


def wacht_op_toets(gewenst):
    """Wacht tot de gewenste toets ingedrukt en weer losgelaten is."""
    while wacht_toets() != gewenst:
        pass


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