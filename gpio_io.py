"""GPIO-laag: echte RPi.GPIO op de Pi, een simulatie op Windows/andere systemen."""
import threading

import config

try:
    import RPi.GPIO as GPIO
    SIMULATION = False
except (ImportError, RuntimeError):
    SIMULATION = True

    class GPIO:
        BCM = BOARD = 0
        IN = 1
        OUT = 0
        LOW = 0
        HIGH = 1
        PUD_DOWN = PUD_UP = PUD_OFF = 0
        BOTH = RISING = FALLING = 0

        _pins = {}
        _callbacks = {}

        @classmethod
        def setmode(cls, mode):
            pass

        @classmethod
        def setwarnings(cls, flag):
            pass

        @classmethod
        def setup(cls, pin, direction, pull_up_down=None, initial=0):
            cls._pins.setdefault(pin, initial)

        @classmethod
        def input(cls, pin):
            return cls._pins.get(pin, 0)

        @classmethod
        def output(cls, pin, value):
            cls._pins[pin] = 1 if value else 0
            print("[SIM] GPIO", pin, "->", cls._pins[pin])

        @classmethod
        def add_event_detect(cls, pin, edge, callback=None, bouncetime=0):
            cls._callbacks[pin] = callback

        @classmethod
        def cleanup(cls, *args):
            pass

        @classmethod
        def simulate_toggle(cls, pin):
            cls._pins[pin] = 0 if cls._pins.get(pin, 0) else 1
            print("[SIM] input", pin, "->", cls._pins[pin])
            callback = cls._callbacks.get(pin)
            if callback:
                callback(pin)


def setup_pins():
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    for pin in config.INPUTS.values():
        GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

    for pin in config.OUTPUTS.values():
        GPIO.setup(pin, GPIO.OUT)


def read(pin):
    """Geef de huidige stand van een pin als bool (werkt voor in- en uitgangen)."""
    return bool(GPIO.input(pin))


def write(pin, value):
    GPIO.output(pin, value)


def watch_inputs(callback):
    """Roep callback(metric_naam, pin) aan bij elke wijziging van een ingang."""
    for name, pin in config.INPUTS.items():
        GPIO.add_event_detect(
            pin,
            GPIO.BOTH,
            callback=lambda channel, n=name: callback(n, channel),
            bouncetime=config.DEBOUNCE_MS,
        )


def cleanup():
    GPIO.cleanup()


# ============================================================
# Simulatie: ingangen togglen via het toetsenbord (alleen zonder Pi)
# ============================================================

def _simulator_console():
    # "Inputs/a" -> toets "a"
    keys = {name[-1].lower(): pin for name, pin in config.INPUTS.items()}
    print("[SIM] Typ " + ", ".join(sorted(keys)) + " + Enter om een ingang te togglen")
    while True:
        try:
            key = input().strip().lower()
        except EOFError:
            return
        if key in keys:
            GPIO.simulate_toggle(keys[key])


def start_simulator_console():
    threading.Thread(target=_simulator_console, daemon=True).start()