"""Vervangt de MicroPython-tijdfuncties uit `time` zodat de puzzelcode bijna ongewijzigd blijft.

sleep_ms() controleert ook of de spelleider een reset heeft gevraagd: elke puzzel-lus
roept sleep_ms() aan, dus een reset wordt overal binnen enkele milliseconden opgepikt.
"""
import threading
import time

_T0 = time.monotonic()

# Signalen van de spelleider (Sparkplug DCMD of de knoppen in het venster)
reset_requested = threading.Event()     # terug naar INACTIEF
start_requested = threading.Event()     # box activeren door de PLC (alleen in PLC-modus)
activate_requested = threading.Event()  # box activeren door de PLC omdat de vorige box opgelost is (alleen in PLC-modus)
hint_requested = threading.Event()      # volgende hint tonen


class ResetGame(Exception):
    """Wordt opgegooid in sleep_ms() wanneer een reset gevraagd is."""


def ticks_ms():
    return int((time.monotonic() - _T0) * 1000)


def ticks_us():
    return int((time.monotonic() - _T0) * 1_000_000)


def ticks_diff(a, b):
    return a - b


def ticks_add(a, b):
    return a + b


def check_reset():
    if reset_requested.is_set():
        raise ResetGame


def sleep_ms(ms):
    end = time.monotonic() + ms / 1000
    while True:
        check_reset()
        left = end - time.monotonic()
        if left <= 0:
            return
        time.sleep(min(left, 0.02))


def sleep_us(us):
    sleep_ms(us / 1000)
