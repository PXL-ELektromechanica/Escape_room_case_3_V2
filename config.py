"""Alle instellingen op één plek."""
import os
import sys
from dotenv import load_dotenv

# ============================================================
# PADEN
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = os.path.join(BASE_DIR, "core")  # hier staat sparkplug_b.py van tahu

if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

# .env laden vanaf de plek van dit bestand (niet vanaf de huidige map)
load_dotenv(os.path.join(BASE_DIR, ".env"))

# ============================================================
# MQTT
# ============================================================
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

# ============================================================
# SPARKPLUG
# ============================================================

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
