"""GPIO-laag: zegt of er een echte Raspberry Pi (RPi.GPIO) aanwezig is.

Zonder RPi.GPIO (Windows/Mac) is SIMULATION True.
"""
try:
    import RPi.GPIO as GPIO
    SIMULATION = False
except (ImportError, RuntimeError):
    GPIO = None
    SIMULATION = True
