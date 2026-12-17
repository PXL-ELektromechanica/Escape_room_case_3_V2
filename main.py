<<<<<<< HEAD
#!/usr/bin/python
"""Startpunt: escape room box 3 (puzzels van case 3) als Sparkplug B-node.

    python main.py             met de MQTT-broker uit .env
    python main.py --offline   zonder broker, berichten verschijnen in de console

Er opent een venster dat de hardware van box 3 nabootst (LCD, matrix 4x 8x8, keypad,
drukknop, potmeters R/G/B, 2 RGB-leds, status-led, buzzer) met bovenaan de spelleider-knoppen.

Beheercodes op het keypad (* cijfers #): zie STAPPENPLAN.md of config.py.

Het boxnummer (1-4) staat in .env (BOX_NR). De naam op de broker is dan "Box 1", "Box 2", ...
De box praat alleen met de PLC, nooit rechtstreeks met een andere box.
Is puzzel 3 opgelost (in PLC-modus), dan meldt de box "Opgelost" = true (DDATA) en
activeert de PLC de volgende box.
In LOKAAL-modus werkt de box op zichzelf: alleen *1234# start hem.
Zie AFSPRAKEN_BOXEN.md voor de afspraak met de PLC.

Commando's van de PLC (DCMD), topic: spBv1.0/SchoolLab/DCMD/Box 3/IO
    { "metrics": [{ "name": "Commands/Activeer", "datatype": 11, "booleanValue": true }] }   vorige box opgelost
    { "metrics": [{ "name": "Commands/Start", "datatype": 11, "booleanValue": true }] }      PLC
    { "metrics": [{ "name": "Commands/Reset", "datatype": 11, "booleanValue": true }] }
    { "metrics": [{ "name": "Commands/Hint",  "datatype": 11, "booleanValue": true }] }

Rebirth vragen (NCMD), topic: spBv1.0/SchoolLab/NCMD/Box 3
    { "metrics": [{ "name": "Node Control/Rebirth", "datatype": 11, "booleanValue": true }] }
"""
import argparse
import threading

import config  # zet ./core/ op het zoekpad, importeer dit altijd eerst
from node import SparkplugNode
from codebox import compat, game, hw, settings
from codebox.sim_gui import SimBoard, SimWindow


def main():
    parser = argparse.ArgumentParser(description="Escape room box Sparkplug B-node")
    parser.add_argument("--offline", action="store_true",
                        help="niet verbinden met een broker, berichten in de console tonen")
    args = parser.parse_args()

    board = SimBoard()
    hw.init(board)

    signals = {
        config.METRIC_ACTIVEER: compat.activate_requested,
        config.METRIC_START: compat.start_requested,
        config.METRIC_RESET: compat.reset_requested,
        config.METRIC_HINT: compat.hint_requested,
    }

    def command(name):
        """Commando van de broker of van een knop in het venster."""
        window.log(name.split("/")[-1] + " ontvangen")
        signals[name].set()

    window = SimWindow(board, on_command=command)
    window.set_mode(settings.mode)

    node = SparkplugNode(
        get_stand=lambda: game.active,
        get_mode=lambda: settings.mode,
        on_command=command,
        on_status=window.set_mqtt_status,
        offline=args.offline,
        get_opgelost=lambda: game.opgelost,
    )

    def active_changed(value):
        window.set_stand(value)
        window.log("Stand -> %d" % value)
        node.publish_stand(value)

    def mode_changed(mode):
        window.set_mode(mode)
        window.log("Modus -> " + mode)
        node.publish_mode(mode)

    def opgelost_changed(value):
        if value:
            window.log("Opgelost -> PLC" + ("" if config.IS_LAST_BOX else " activeert de volgende box"))
        node.publish_opgelost(value)

    game.on_active_change = active_changed
    game.on_opgelost_change = opgelost_changed
    hw.on_mode_change = mode_changed

    # Verbinden kan even duren: niet in de GUI-thread
    threading.Thread(target=node.start, daemon=True).start()
    # Het spel zelf (INACTIEF -> puzzels 1-3 -> eindcode)
    threading.Thread(target=game.run_forever, daemon=True).start()

    print("Box %d draait. Sluit het venster om te stoppen." % config.BOX_NR)
    try:
        window.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()
        print("Gestopt.")


if __name__ == "__main__":
    main()
=======
# =====================================================================
#  ESCAPE ROOM BOX - HOOFDPROGRAMMA
#    puzzel 1: RGB-kleurmatch
#    puzzel 2: dotmatrix timing
#    puzzel 3: weerstand bepalen
#
#  Codes op het keypad (altijd beginnen met * en afsluiten met #):
#    *1234#  doos actief zetten, het spel start
#    *9999#  wisselen tussen LOKAAL en PLC (wordt onthouden, ook na een herstart)
#    *0000#  OP ELK MOMENT terug naar inactief, ook midden in een puzzel (via MQTT: Commando/Reset)
#    *7777#  OP ELK MOMENT naar het testmenu: één puzzel apart spelen (# = terug)
#    *8888#  TIJDENS EEN PUZZEL: telt als opgelost, meteen door naar de volgende puzzel
#  Bij het intikken toont de LCD een blokje per cijfer; de code zelf blijft verborgen.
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
#    sim_geluid.py    buzzergeluid in de simulatie (Windows)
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
from hulp import (wacht_toets, wacht_op_toets, speel, vul, alles_uit, wacht_keypad_los,
                  wacht_ms, code_toets, code_vergeten, in_puzzel, Reset, NaarTestmenu, PuzzelOverslaan)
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
    """Na een puzzel: wacht op # voor de volgende (intussen werken de codes ook)."""
    lcd.toon(0, "Puzzel %d klaar" % klaar)
    lcd.toon(1, "# voor puzzel %d" % volgende)
    wacht_op_toets("#")


def speel_een_puzzel(nr):
    """Start puzzel nr. Met CODE_OVERSLAAN telt hij meteen als opgelost.
    Geeft False terug als hij gewoon opgelost is, True als hij met de code overgeslagen is
    (dan gaat het spel meteen door naar de volgende puzzel, zonder tussenscherm)."""
    in_puzzel(True)
    try:
        PUZZELS[nr - 1].start()
        return False
    except PuzzelOverslaan:
        print("Puzzel", nr, "overgeslagen: telt als opgelost")
        alles_uit()
        lcd.toon(0, "Puzzel %d" % nr)
        lcd.toon(1, "opgelost")
        wacht_keypad_los()
        time.sleep_ms(1200)
        return True
    finally:
        in_puzzel(False)


def speel_puzzel(nr):
    """Speel één puzzel van het spel en meld het via MQTT (ook overslaan telt als opgelost).
    Geeft True terug als hij overgeslagen is."""
    communicatie.meld_status("puzzel%d" % nr)
    overgeslagen = speel_een_puzzel(nr)
    communicatie.publiceer("event", "puzzel%d_opgelost" % nr)
    return overgeslagen


def speel_spel():
    """Het volledige spel: puzzel 1, 2 en 3 na elkaar.
    Na een opgeloste puzzel wacht de doos op #; na *8888# gaat hij meteen door."""
    nieuwe_seed()
    for nr in range(1, len(PUZZELS) + 1):
        overgeslagen = speel_puzzel(nr)
        if nr < len(PUZZELS) and not overgeslagen:
            tussenscherm(nr, nr + 1)

    communicatie.meld_status("opgelost")
    if MQTT_STUUR_CODE:
        communicatie.publiceer("code", P3_CODE)
    communicatie.start_volgende_box()          # VOLGENDE_BOX in instellingen.py
    wacht_ms(2500)            # intussen werken de codes (bv. *0000#) ook


def testmenu():
    """Eén puzzel apart spelen. Toets 1-3 = puzzel, # = terug naar inactief.
    De codes werken ook hier: *8888# telt de testpuzzel als opgelost en start de volgende,
    *0000# = reset. In het testmenu worden geen events of codes via MQTT verstuurd."""
    communicatie.meld_status("test")
    while True:
        try:
            alles_uit()
            lcd.toon(0, "TEST: kies 1-3")
            lcd.toon(1, "# = terug")
            toets = wacht_toets()
            if len(toets) > 1 or code_toets(toets) is not None:
                continue                        # MQTT-commando of een code in opbouw
            if toets == "#":
                return
            if toets in ("1", "2", "3"):
                nr = int(toets)
                nieuwe_seed()
                while True:
                    print("Testmenu: puzzel", nr)
                    if speel_een_puzzel(nr) and nr < len(PUZZELS):
                        nr += 1                 # overgeslagen: meteen de volgende puzzel
                        continue
                    break
                wacht_ms(1500)
                lcd.toon(0, "Test klaar")
                lcd.toon(1, "# = testmenu")
                wacht_op_toets("#")
        except NaarTestmenu:
            communicatie.meld_status("test")    # *7777# in het testmenu: opnieuw kiezen


def eindscherm():
    """Toont de code; *0000# brengt de doos terug naar inactief."""
    titel = "Code: %s" % " ".join(P3_CODE)
    lcd.toon(0, titel)
    lcd.toon(1, "")
    speel(GELUID_EINDE)
    lees_code(titel, (CODE_RESET,))


def reset_scherm(bron):
    """Reset op een willekeurig moment: *0000# op het keypad of Commando/Reset via MQTT.
    Alles stoppen; daarna gaat de lus in main() verder bij inactief."""
    print("Reset via", bron, "- terug naar inactief")
    code_vergeten()
    alles_uit()
    lcd.toon(0, "*** RESET ***")
    lcd.toon(1, "Terug naar start")
    communicatie.publiceer("event", "reset")
    speel(GELUID_MODUS, VOLUME_ZACHT)
    wacht_keypad_los()          # de # van de code loslaten, anders telt hij in het volgende scherm
    time.sleep_ms(1200)
    communicatie.neem_reset()   # een reset die intussen nog binnenkwam, is al gebeurd


def main():
    modus = laad_modus()
    if MATRIX_TEST:
        matrix_test()
    print("Modus:", modus)
    communicatie.meld_vast("modus", modus)   # eerst bewaren: zo zit de modus al in de eerste DBIRTH
    start_communicatie()

    naar_test = False
    while True:
        try:
            if naar_test:                     # *7777# ergens in het spel ingetikt
                naar_test = False
                testmenu()
                continue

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
        except Reset as e:
            reset_scherm(e)
        except NaarTestmenu:
            print("Code testmenu: naar het testmenu")
            code_vergeten()
            wacht_keypad_los()
            naar_test = True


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
    hardware.lcd_ruw.afdrukken = False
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
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
