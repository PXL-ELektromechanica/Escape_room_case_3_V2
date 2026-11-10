"""MQTT- en Sparkplug-instellingen voor de Raspberry Pi (gewone Python, niet voor Wokwi).

De standaardwaarden komen uit instellingen.py. Staat er een bestand .env naast dit
bestand (kopie van .env.example), dan gaan de waarden daarin voor. Zo blijven een
gebruikersnaam en wachtwoord van een echte broker buiten git.
"""
import os
import sys

import instellingen as inst

# ============================================================
# PADEN
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = os.path.join(BASE_DIR, "core")  # hier staat sparkplug_b.py van tahu

if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

# .env laden vanaf de plek van dit bestand (niet vanaf de huidige map)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:
    pass

# ============================================================
# MQTT
# ============================================================


def _ja(waarde):
    return str(waarde).strip().lower() in ("1", "true", "ja", "yes", "on")


MQTT_HOST = os.getenv("MQTT_HOST") or inst.MQTT_BROKER
MQTT_PORT = int(os.getenv("MQTT_PORT") or inst.MQTT_POORT)
MQTT_TLS = _ja(os.getenv("MQTT_TLS")) if os.getenv("MQTT_TLS") else inst.MQTT_TLS
MQTT_USERNAME = os.getenv("MQTT_USERNAME") or inst.MQTT_GEBRUIKER
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD") or inst.MQTT_WACHTWOORD
MQTT_KEEPALIVE = inst.MQTT_KEEPALIVE

# ============================================================
# SPARKPLUG
# ============================================================

GROUP_ID = os.getenv("SPB_GROEP") or inst.SPB_GROEP
NODE_NAME = os.getenv("BOX_ID") or inst.BOX_ID
DEVICE_NAME = inst.SPB_DEVICE
