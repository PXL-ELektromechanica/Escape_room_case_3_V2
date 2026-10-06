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
 
 
def _require(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            "Omgevingsvariabele " + name + " ontbreekt. "
            "Kopieer .env.example naar .env en vul de waarden in."
        )
    return value
 
 
MQTT_HOST = _require("MQTT_HOST")
MQTT_PORT = int(os.getenv("MQTT_PORT", "8883"))
MQTT_USERNAME = _require("MQTT_USERNAME")
MQTT_PASSWORD = _require("MQTT_PASSWORD")
MQTT_KEEPALIVE = 60

# ============================================================
# SPARKPLUG
# ============================================================

GROUP_ID = "SchoolLab"
NODE_NAME = "Python Raspberry Pi"
DEVICE_NAME = "IO"

# ============================================================
# GPIO (BCM-nummering): metric-naam -> pin
# ============================================================

INPUTS = {
    "Inputs/a": 17,
    "Inputs/b": 18,
    "Inputs/c": 22,
    "Inputs/d": 23,
}

OUTPUTS = {
    "Outputs/e": 24,
    "Outputs/f": 25,
    "Outputs/g": 5,
    "Outputs/h": 6,
}

DEBOUNCE_MS = 50