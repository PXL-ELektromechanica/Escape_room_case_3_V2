"""Instellingen die onthouden worden na een herstart (nu: de modus LOKAAL/PLC)."""
import json

import config

LOKAAL = "LOKAAL"     # box starten met de beheercode op het keypad
PLC = "PLC"           # box starten via de broker (Commands/Start); de code werkt als noodstart


def _load():
    try:
        with open(config.SETTINGS_FILE, encoding="utf-8") as f:
            value = json.load(f).get("modus", LOKAAL)
        return value if value in (LOKAAL, PLC) else LOKAAL
    except (OSError, ValueError):
        return LOKAAL


mode = _load()


def toggle_mode():
    """Wissel tussen LOKAAL en PLC en sla de keuze op."""
    global mode
    mode = PLC if mode == LOKAAL else LOKAAL
    try:
        with open(config.SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump({"modus": mode}, f)
    except OSError as e:
        print("Kon de modus niet opslaan:", e)
    return mode
