# =====================================================================
#  ESCAPE ROOM BOX - HOOFDPROGRAMMA
#    puzzel 1: RGB-kleurmatch
#    puzzel 2: dotmatrix timing
#    puzzel 3: weerstand bepalen
#
#  Codes op het keypad (altijd beginnen met * en afsluiten met #):
#    *1234#  doos actief zetten, het spel start
#    *9999#  wisselen tussen LOKAAL en PLC (wordt onthouden, ook na een herstart)
#    *0000#  terug naar inactief (vanaf het eindscherm)
#    *7777#  testmenu: één puzzel apart spelen
#    CODE_NOODRESET (geheim, zie instellingen.py): op ELK moment terug naar inactief,
#            ook midden in een puzzel of het testmenu (via MQTT: Commando/Reset)
#  Na elke puzzel op # drukken voor de volgende.
#
#  Draait op de Raspberry Pi 4B (python3 main.py) en als simulatie op een Pico W in Wokwi.
#  Bestanden:
#    main.py          dit bestand: inactief, spel, testmenu, eindscherm
#    instellingen.py  ALLE instellingen (codes, pinnen, puzzels, kleuren, geluid)
#    drivers.py       LCD, ADS1115, MAX7219-dotmatrix
#    hardware.py      aanmaken van pinnen en apparaten (Pi 4B of Pico)
#    pi_hw.py         Pi 4B: Pin/PWM/I2C/SPI via RPi.GPIO, smbus2, spidev (+ simulatie op Windows)
#    gui_sim.py       simulatievenster (tkinter) als er geen Pi-hardware is
#    compat.py        Pi 4B: time.sleep_ms, ticks_ms, ... zoals in MicroPython
#    hulp.py          keypad, geluid, leds, matrix
#    codes.py         code intikken, modus LOKAAL/PLC
#    communicatie.py  MQTT met Sparkplug B (topics en metrics staan daar uitgelegd)
#    node.py          Pi 4B: Sparkplug B-node (paho-mqtt + core/ van Eclipse Tahu)
#    node_pico.py     Pico W: zelfde Sparkplug B-topics met umqtt (alleen Wokwi)
#    config.py        Pi 4B: broker-gegevens uit .env (gaan voor op instellingen.py)
#    puzzel1.py, puzzel2.py, puzzel3.py   de puzzels (elk met start())
# =====================================================================
import compat  # eerst: maakt time.sleep_ms enz. beschikbaar op de Pi
import time
import random
from instellingen import *
import hardware
from hardware import lcd, matrix
from hulp import wacht_toets, wacht_op_toets, speel, vul, alles_uit, NoodReset, wacht_keypad_los
from codes import lees_code, laad_modus, wissel_modus
import communicatie
import puzzel1
import puzzel2
import puzzel3

PUZZELS = (puzzel1, puzzel2, puzzel3)


def matrix_test():
    """Testpatroon: een L linksonder, daarboven stippen (1, 2, 3, 4 per module van links naar rechts)."""
    lcd.toon(0, "Matrix-test")
    lcd.toon(1, "L = linksonder")
    matrix.fill(0)
    for y in range(8):
        matrix.pixel(0, y, 1)
    for x in range(KOLS):
        matrix.pixel(x, 7, 1)
    for module in range(MATRIX_MODULES):
        for k in range(module + 1):
            matrix.pixel(8 * module + 2 * k + 1, 0, 1)
    matrix.write()
    time.sleep_ms(1750)
    lcd.toon(0, "Stippen boven L:")
    lcd.toon(1, "1-2-3-4 L naar R")
    time.sleep_ms(1750)
    vul(0)


def nieuwe_seed():
    """Seed uit tijd + stand van de potmeters, zodat elke start andere kleuren en zones geeft."""
    random.seed(time.ticks_us() ^ int(sum(puzzel1.lees_pots()) * 1000))


def start_communicatie():
    """Verbind met WiFi en MQTT en toon het resultaat op de LCD."""
    if not MQTT_AAN:
        return
    lcd.toon(0, "MQTT verbinden..")
    lcd.toon(1, BOX_ID)
    lcd.toon(1, "Verbonden" if communicatie.verbind() else "Offline: lokaal")
    time.sleep_ms(1000)


def tussenscherm(klaar, volgende):
    """Na een puzzel: wacht op # voor de volgende."""
    lcd.toon(0, "Puzzel %d klaar" % klaar)
    lcd.toon(1, "# voor puzzel %d" % volgende)
    wacht_op_toets("#")


def speel_puzzel(nr):
    """Speel één puzzel van het spel en meld het via MQTT."""
    communicatie.meld_status("puzzel%d" % nr)
    PUZZELS[nr - 1].start()
    communicatie.publiceer("event", "puzzel%d_opgelost" % nr)


def speel_spel():
    """Het volledige spel: puzzel 1, 2 en 3 na elkaar."""
    nieuwe_seed()
    speel_puzzel(1)
    tussenscherm(1, 2)
    speel_puzzel(2)
    tussenscherm(2, 3)
    speel_puzzel(3)

    communicatie.meld_status("opgelost")
    if MQTT_STUUR_CODE:
        communicatie.publiceer("code", P3_CODE)
    time.sleep_ms(2500)


def testmenu():
    """Eén puzzel apart spelen. Toets 1-3 = puzzel, * = terug naar inactief.
    In het testmenu worden geen events of codes via MQTT verstuurd."""
    communicatie.meld_status("test")
    while True:
        alles_uit()
        lcd.toon(0, "TEST: kies 1-3")
        lcd.toon(1, "* = terug")
        toets = wacht_toets()
        if toets == "*":
            return
        if toets in ("1", "2", "3"):
            print("Testmenu: puzzel", toets)
            nieuwe_seed()
            PUZZELS[int(toets) - 1].start()
            time.sleep_ms(1500)
            lcd.toon(0, "Test klaar")
            lcd.toon(1, "# = testmenu")
            wacht_op_toets("#")


def eindscherm():
    """Toont de code; alleen *0000# brengt de doos terug naar inactief."""
    titel = "Code: %s" % " ".join(P3_CODE)
    lcd.toon(0, titel)
    lcd.toon(1, "")
    speel(GELUID_EINDE)
    lees_code(titel, (CODE_RESET,))


def noodreset(bron):
    """Reset op een willekeurig moment: de geheime resetcode (CODE_NOODRESET) op het keypad
    of Commando/Reset via MQTT. Alles stoppen; daarna gaat de lus in main() verder bij inactief."""
    print("Reset via", bron, "- terug naar inactief")
    alles_uit()
    lcd.toon(0, "*** RESET ***")
    lcd.toon(1, "Terug naar start")
    communicatie.publiceer("event", "noodreset")
    speel(GELUID_MODUS, VOLUME_ZACHT)
    wacht_keypad_los()          # de # van de code loslaten, anders telt hij in het volgende scherm
    time.sleep_ms(1200)
    communicatie.neem_noodreset()   # een reset die intussen nog binnenkwam, is al gebeurd


def main():
    modus = laad_modus()
    if MATRIX_TEST:
        matrix_test()
    print("Modus:", modus)
    communicatie.meld_vast("modus", modus)   # eerst bewaren: zo zit de modus al in de eerste DBIRTH
    start_communicatie()

    while True:
        try:
            # Inactief: wachten op een code (via het keypad of als MQTT-commando)
            alles_uit()
            communicatie.meld_status("inactief")
            code = lees_code("%-10s%6s" % ("INACTIEF", modus), (CODE_START, CODE_MODUS, CODE_TEST))

            if code == CODE_MODUS:
                modus = wissel_modus(modus)
                communicatie.meld_vast("modus", modus)
            elif code == CODE_TEST:
                testmenu()
            else:
                speel_spel()
                eindscherm()
        except NoodReset as e:
            noodreset(e)


def afsluiten():
    """Alles uit, netjes afmelden bij de broker (NDEATH) en de pinnen vrijgeven."""
    alles_uit()
    communicatie.stop()
    hardware.opruimen()


def simulatievenster_gebruiken():
    """Simulatie zonder Pi: het tkinter-venster, tenzij ESCAPE_SIM=console of tkinter ontbreekt."""
    import os
    if os.getenv("ESCAPE_SIM", "").lower() == "console":
        return False
    try:
        import tkinter
        return True
    except ImportError:
        return False


if hardware.SIMULATIE and simulatievenster_gebruiken():
    print("Geen Raspberry Pi-hardware gevonden: simulatievenster")
    import gui_sim
    hardware.lcd.afdrukken = False
    gui_sim.start(main, afsluiten)          # spel in een thread, venster in de hoofdthread
else:
    if hardware.SIMULATIE:
        from pi_hw import start_simulator
        print("Geen Raspberry Pi-hardware gevonden: simulatie in de console")
        start_simulator()
    try:
        main()
    except KeyboardInterrupt:
        print("Gestopt.")
    finally:
        afsluiten()
