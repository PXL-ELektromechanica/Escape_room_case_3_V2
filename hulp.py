# =====================================================================
#  ESCAPE ROOM BOX - HULPFUNCTIES: keypad, geluid, leds, matrix
# =====================================================================
import time
from instellingen import *
from hardware import BUZZER, TOETSEN, RIJ_PINNEN, KOL_PINNEN, REF, SPELER, STATUS, matrix
from communicatie import bijhouden, neem_commando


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
            return toets
        time.sleep_ms(20)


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