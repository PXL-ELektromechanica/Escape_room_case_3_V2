<<<<<<< HEAD
"""Alle instellingen op één plek."""
import os
import sys
from dotenv import load_dotenv
=======
"""MQTT- en Sparkplug-instellingen voor de Raspberry Pi (gewone Python, niet voor Wokwi).

De standaardwaarden komen uit instellingen.py. Staat er een bestand .env naast dit
bestand (kopie van .env.example), dan gaan de waarden daarin voor. Zo blijven een
gebruikersnaam en wachtwoord van een echte broker buiten git.
"""
import os
import sys

import instellingen as inst
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

# ============================================================
# PADEN
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = os.path.join(BASE_DIR, "core")  # hier staat sparkplug_b.py van tahu

if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

# .env laden vanaf de plek van dit bestand (niet vanaf de huidige map)
<<<<<<< HEAD
load_dotenv(os.path.join(BASE_DIR, ".env"))
=======
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:
    pass
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

# ============================================================
# MQTT
# ============================================================
<<<<<<< HEAD
# De gevoelige waarden staan in het bestand .env (niet in git).
# Kopieer .env.example naar .env en vul je gegevens in.
# In offline-modus (python main.py --offline) is .env niet nodig.

MQTT_HOST = os.getenv("MQTT_HOST")
MQTT_PORT = int(os.getenv("MQTT_PORT", "8883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")

# WILL / offline-alarm: de broker stuurt de NDEATH (WILL) als hij ongeveer 1,5 x keepalive
# niets meer hoort. Gemeten op broker.emqx.io (box bevroren):
#   keepalive 20 s -> NDEATH na 43 s,   keepalive 15 s -> NDEATH na 33 s
# Daarom 15 s: zo ligt het offline-alarm het dichtst bij de gevraagde 30 s.
MQTT_KEEPALIVE = 15


def check_mqtt_settings():
    missing = [n for n in ("MQTT_HOST", "MQTT_USERNAME", "MQTT_PASSWORD") if not os.getenv(n)]
    if missing:
        raise RuntimeError(
            "Ontbrekend in .env: " + ", ".join(missing) + ". "
            "Kopieer .env.example naar .env en vul de waarden in, "
            "of start zonder broker met: python main.py --offline"
        )
=======


def _ja(waarde):
    return str(waarde).strip().lower() in ("1", "true", "ja", "yes", "on")


MQTT_HOST = os.getenv("MQTT_HOST") or inst.MQTT_BROKER
MQTT_PORT = int(os.getenv("MQTT_PORT") or inst.MQTT_POORT)
MQTT_TLS = _ja(os.getenv("MQTT_TLS")) if os.getenv("MQTT_TLS") else inst.MQTT_TLS
MQTT_USERNAME = os.getenv("MQTT_USERNAME") or inst.MQTT_GEBRUIKER
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD") or inst.MQTT_WACHTWOORD
MQTT_KEEPALIVE = inst.MQTT_KEEPALIVE
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

# ============================================================
# SPARKPLUG
# ============================================================

<<<<<<< HEAD
GROUP_ID = "SchoolLab"
DEVICE_NAME = "IO"

# ============================================================
# BOXEN (escaperoom met 4 boxen na elkaar)
# ============================================================
# Elke Pi krijgt in .env zijn eigen nummer: dit is box 3  (BOX_NR=3, 1 t/m 4)
# De boxen praten NIET met elkaar, alleen met de PLC (Beckhoff):
#   box opgelost -> DDATA "Opgelost" = true -> PLC -> DCMD "Commands/Activeer" naar de volgende box.
# Zie AFSPRAKEN_BOXEN.md.

AANTAL_BOXEN = 4
BOX_NR = int(os.getenv("BOX_NR", "3"))
NODE_NAME = "Box %d" % BOX_NR                                    # bv. "Box 3"
IS_LAST_BOX = BOX_NR >= AANTAL_BOXEN

# Metric-namen
METRIC_STAND = "Stand"              # 1 = box actief (spel bezig), 0 = INACTIEF
METRIC_MODE = "Modus"               # "LOKAAL" of "PLC"
METRIC_OPGELOST = "Opgelost"        # True = eindcode juist (melding aan de PLC, alleen in PLC-modus)
METRIC_ACTIVEER = "Commands/Activeer"  # PLC: True = deze box activeren omdat de vorige opgelost is (alleen in PLC-modus)
METRIC_START = "Commands/Start"     # spelleider/PLC: True = box activeren (alleen in PLC-modus)
METRIC_RESET = "Commands/Reset"     # spelleider/PLC: True = terug naar INACTIEF
METRIC_HINT = "Commands/Hint"       # spelleider/PLC: True = volgende hint op het LCD

# ============================================================
# BEHEERCODES (keypad: * cijfers #)
# ============================================================

CODE_START = "1234"                 # box actief zetten = spel starten
CODE_RESET = "0000"                 # terug naar INACTIEF
CODE_SKIP = "8888"                  # huidige puzzel overslaan (telt als opgelost)
CODE_TEST = "7777"                  # testmenu: 1 puzzel apart spelen
CODE_MODE = "9999"                  # wisselen tussen LOKAAL en PLC
ADMIN_TIMEOUT_MS = 10000            # beheermenu sluit na 10 s zonder toets

# Bestand waarin de gekozen modus (LOKAAL/PLC) onthouden wordt
SETTINGS_FILE = os.path.join(BASE_DIR, "instellingen_box%d.json" % BOX_NR)
=======
GROUP_ID = os.getenv("SPB_GROEP") or inst.SPB_GROEP
NODE_NAME = os.getenv("BOX_ID") or inst.BOX_ID
DEVICE_NAME = inst.SPB_DEVICE
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
