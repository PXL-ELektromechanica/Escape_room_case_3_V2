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
