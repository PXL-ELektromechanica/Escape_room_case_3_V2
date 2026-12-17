# =====================================================================
#  ESCAPE ROOM BOX - HARDWARE-ADAPTERS VOOR DE RASPBERRY PI 4B
#  De puzzels zijn geschreven met de MicroPython-klassen Pin, PWM, ADC, I2C en SPI.
#  Dit bestand bootst die na met RPi.GPIO, smbus2 en spidev, zodat dezelfde code
#  op de Pi draait. Zonder die bibliotheken (Windows/Mac) start een SIMULATIE:
#  de LCD verschijnt in de console en je bedient de box met het toetsenbord.
# =====================================================================
import threading
import time

from instellingen import *

try:
    import RPi.GPIO as GPIO
    import smbus2
    import spidev
    SIMULATIE = False
except (ImportError, RuntimeError):
    SIMULATIE = True

if not SIMULATIE:
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
else:
    import sim_geluid          # buzzer hoorbaar via de geluidskaart (Windows)


# ---------- Simulatie (alleen zonder Pi) ----------
class _Sim:
    """Toestand van de gesimuleerde hardware."""
    TOETSEN = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("*", "0", "#"))

    def __init__(self):
        self.pins = {}
        self.toets = None           # (rij, kolom) van de ingedrukte toets
        self.knop_tot = 0           # time.monotonic() tot wanneer de knop ingedrukt is (console)
        self.knop = False           # knop ingedrukt (simulatievenster)
        self.ads = [0.0] * 4        # spanning per ADS1115-kanaal (V)
        self.pwm = {}               # pin -> (frequentie, duty_u16) van leds en buzzer
        self.matrix = [[0] * 8 for _ in range(8)]   # matrix[rij][chip] zoals naar de MAX7219 gestuurd

    def lees(self, nr):
        if nr == PIN_KNOP:
            return 1 if self.knop or time.monotonic() < self.knop_tot else 0
        if nr in PIN_KEYPAD_KOLOMMEN and self.toets is not None:
            r, c = self.toets
            if PIN_KEYPAD_KOLOMMEN.index(nr) == c and self.pins.get(PIN_KEYPAD_RIJEN[r]):
                return 1
            return 0
        return self.pins.get(nr, 0)

    def druk(self, teken, ms=150):
        for r, rij in enumerate(self.TOETSEN):
            if teken in rij:
                self.toets = (r, rij.index(teken))
                time.sleep(ms / 1000)
                self.toets = None
                time.sleep(0.1)
                return


_sim = _Sim()


def _simulator_console():
    print("[SIM] Typ toetsen van het keypad (bv. *1234#) + Enter.")
    print("[SIM] k = drukknop, k800 = knop 800 ms inhouden, p 50 20 80 = potmeters R G B in %,")
    print("[SIM] r 470 = weerstand (ohm) tussen A en B voor puzzel 3 met echte meting, r = open")
    while True:
        try:
            regel = input().strip().lower()
        except (EOFError, KeyboardInterrupt):
            return
        if not regel:
            continue
        if regel[0] == "k":
            ms = int(regel[1:]) if regel[1:].isdigit() else 120
            _sim.knop_tot = time.monotonic() + ms / 1000
        elif regel[0] == "p":
            delen = regel[1:].split()
            for i, w in enumerate(delen[:3]):
                _sim.ads[PI_POTS_KANALEN[i]] = float(w) / 100 * ADS_VCC
        elif regel[0] == "r":
            w = regel[1:].strip()
            r = float(w) if w else None
            _sim.ads[P3_KANAAL_A] = ADS_VCC if r is None else ADS_VCC * r / (r + P3_RREF)
        else:
            for teken in regel:
                _sim.druk(teken)


def start_simulator():
    """Start de toetsenbord-simulatie in de achtergrond (alleen zonder Pi)."""
    if SIMULATIE:
        threading.Thread(target=_simulator_console, daemon=True).start()


# ---------- Pin, PWM, ADC, I2C, SPI (zelfde gebruik als in MicroPython) ----------
class Pin:
    IN = 0
    OUT = 1
    PULL_DOWN = 1
    PULL_UP = 2

    def __init__(self, nr, modus=IN, pull=None, value=None):
        self.nr = nr
        if SIMULATIE:
            if modus == Pin.OUT:
                _sim.pins[nr] = 1 if value else 0
            return
        if modus == Pin.OUT:
            GPIO.setup(nr, GPIO.OUT, initial=1 if value else 0)
        else:
            pud = {Pin.PULL_DOWN: GPIO.PUD_DOWN, Pin.PULL_UP: GPIO.PUD_UP}.get(pull, GPIO.PUD_OFF)
            GPIO.setup(nr, GPIO.IN, pull_up_down=pud)

    def value(self, v=None):
        if v is None:
            return _sim.lees(self.nr) if SIMULATIE else GPIO.input(self.nr)
        if SIMULATIE:
            _sim.pins[self.nr] = 1 if v else 0
        else:
            GPIO.output(self.nr, 1 if v else 0)


class PWM:
    """Software-PWM van RPi.GPIO met de MicroPython-functies freq() en duty_u16()."""

    def __init__(self, pin, freq=1000):
        self.nr = pin.nr if isinstance(pin, Pin) else pin
        self._freq = freq
        self._duty = 0
        self._pwm = None
        if not SIMULATIE:
            GPIO.setup(self.nr, GPIO.OUT, initial=0)
            self._pwm = GPIO.PWM(self.nr, freq)
            self._pwm.start(0)

    def freq(self, f=None):
        if f is None:
            return self._freq
        self._freq = f
        if self._pwm:
            self._pwm.ChangeFrequency(f)
        else:
            _sim.pwm[self.nr] = (self._freq, self._duty)
            if self.nr == PIN_BUZZER:
                sim_geluid.zet(self._freq, self._duty)

    def duty_u16(self, d=None):
        if d is None:
            return self._duty
        self._duty = d
        if self._pwm:
            self._pwm.ChangeDutyCycle(max(0.0, min(100.0, d * 100 / 65535)))
        else:
            _sim.pwm[self.nr] = (self._freq, self._duty)
            if self.nr == PIN_BUZZER:
                sim_geluid.zet(self._freq, self._duty)


class AdsKanaal:
    """Analoge ingang via een ADS1115-kanaal, met read_u16() zoals een Pico-ADC."""

    def __init__(self, ads, kanaal):
        self.ads, self.kanaal = ads, kanaal

    def read_u16(self):
        v = self.ads.lees(self.kanaal)
        return int(max(0.0, min(1.0, v / ADS_VCC)) * 65535)


class I2C:
    """I2C-bus via smbus2 met de MicroPython-functies die drivers.py gebruikt."""

    def __init__(self, bus=1):
        self.bus = None if SIMULATIE else smbus2.SMBus(bus)

    def writeto(self, addr, data):
        if self.bus:
            self.bus.i2c_rdwr(smbus2.i2c_msg.write(addr, bytes(data)))

    def writeto_mem(self, addr, reg, data):
        if self.bus:
            self.bus.write_i2c_block_data(addr, reg, list(data))
        elif reg == 0x01:                                  # simulatie ADS1115: gekozen kanaal onthouden
            self._sim_kanaal = ((data[0] >> 4) & 0x07) - 4

    def readfrom_mem(self, addr, reg, n):
        if self.bus:
            return bytes(self.bus.read_i2c_block_data(addr, reg, n))
        if reg == 0x01:                                    # simulatie ADS1115: conversie altijd klaar
            return bytes([0x80, 0x00])
        w = int(_sim.ads[getattr(self, "_sim_kanaal", 0)] / 4.096 * 32767)
        return bytes([(w >> 8) & 0xFF, w & 0xFF])


class SPI:
    """SPI via spidev. De chip-select (CE0/CE1) regelt spidev zelf bij elke write()."""

    def __init__(self, bus=0, cs=0, baudrate=1000000):
        self.dev = None
        if not SIMULATIE:
            self.dev = spidev.SpiDev()
            self.dev.open(bus, cs)
            self.dev.max_speed_hz = baudrate
            self.dev.mode = 0

    def write(self, data):
        if self.dev:
            self.dev.writebytes2(bytes(data))
            return
        # Simulatie: de rijen (register 1-8) onthouden zoals de MAX7219-ketting ze zou tonen.
        # Het eerste paar in de data gaat naar de laatste chip in de ketting.
        paren = [(data[i], data[i + 1]) for i in range(0, len(data) - 1, 2)]
        for i, (reg, val) in enumerate(paren):
            chip = len(paren) - 1 - i
            if 1 <= reg <= 8 and chip < len(_sim.matrix[0]):
                _sim.matrix[reg - 1][chip] = val


class GeenPin:
    """Plaatsvervanger voor de CS-pin van de matrix: spidev schakelt CE0 al zelf."""

    def value(self, v=None):
        return 1


class SimLCD:
    """LCD in de console (simulatie): print een regel als hij verandert."""

    def __init__(self, rows=2):
        self.cache = [None] * rows
        self.afdrukken = True       # False in het simulatievenster (daar staat de LCD al)

    def toon(self, rij, tekst):
        if rij >= len(self.cache):
            return
        tekst = (tekst + " " * 16)[:16]
        if self.cache[rij] != tekst:
            self.cache[rij] = tekst
            if self.afdrukken:
                print("[LCD %d] |%s|" % (rij, tekst.replace("\xff", "#")))


def opruimen():
    """Alle pinnen vrijgeven bij het afsluiten."""
    if not SIMULATIE:
        GPIO.cleanup()
