# =====================================================================
#  ESCAPE ROOM BOX - COMPATIBILITEIT MicroPython <-> gewone Python
#  De puzzels zijn geschreven voor MicroPython (Wokwi, Pico W) en gebruiken
#  time.sleep_ms, time.ticks_ms, ... Die bestaan niet in gewone Python (Raspberry Pi 4B).
#  Dit bestand voegt ze toe aan de time-module. Importeer het als eerste (zie main.py).
# =====================================================================
import sys
import time

MICROPYTHON = sys.implementation.name == "micropython"

if not MICROPYTHON:
    _START = time.monotonic_ns()
    _PERIODE = 1 << 30            # zoals op de Pico lopen de ticks rond (wordt nooit bereikt in de praktijk)

    def _ticks_ms():
        return ((time.monotonic_ns() - _START) // 1000000) % _PERIODE

    def _ticks_us():
        return ((time.monotonic_ns() - _START) // 1000) % _PERIODE

    def _ticks_add(ticks, delta):
        return (ticks + delta) % _PERIODE

    def _ticks_diff(nieuw, oud):
        return ((nieuw - oud + _PERIODE // 2) % _PERIODE) - _PERIODE // 2

    time.sleep_ms = lambda ms: time.sleep(max(0, ms) / 1000)
    time.sleep_us = lambda us: time.sleep(max(0, us) / 1000000)
    time.ticks_ms = _ticks_ms
    time.ticks_us = _ticks_us
    time.ticks_add = _ticks_add
    time.ticks_diff = _ticks_diff
