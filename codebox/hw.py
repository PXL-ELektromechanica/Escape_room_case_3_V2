# Gedeelde hardware en hulpfuncties voor alle puzzels (case 3: RGB-match, timing, weerstand)
#
# De hardware-objecten worden ingevuld door init(board). Een "board" is bv. de
# simulatie in sim_gui.py; later kan er een Raspberry Pi-versie bij komen met
# echte drivers (MAX7219 via spidev, LCD via smbus, ADS1115 voor de potmeters).
# De originele code (Pico/Wokwi) staat in de map wokwi/.
#
# Elk board moet deze attributen hebben (zelfde gedrag als in MicroPython):
#   matrix      .clear(), .fill(on), .write_row(row, [4 bytes])   4 x 8x8 = 32 x 8 pixels
#   lcd         .put(col, row, text)
#   pots        tuple van 3 objecten met .read_u16()  (0..65535)   = potmeters R, G, B
#   led         oproepbaar: led(0) / led(1)                        = status-led
#   ref_led     .set(r, g, b) in % (0..100)                       = referentie-led (puzzel 1 en 3)
#   speler_led  .set(r, g, b) in % (0..100)                       = speler-led (puzzel 1)
#   knop        .value() -> 1 = ingedrukt (externe pull-down)      = drukknop (puzzel 2)
#   keypad      .get() -> toets of None (elke aanslag precies één keer)
#   buzzer      .freq(hz), .duty_u16(v)
#
# Beheermenu: druk * op het keypad, typ de cijfers en sluit af met #  (bv. * 1 2 3 4 #).
# Wat elke code doet en waar ze werkt, staat in handle_code() hieronder.
import config
from codebox import settings
from codebox.compat import (sleep_ms, ticks_ms, ticks_diff, ticks_add,
                            ResetGame, hint_requested)

matrix = lcd = pots = led = keypad = buzzer = None
ref_led = speler_led = knop_hw = None

KOLS = 32                  # breedte van de matrix in pixels (4 modules van 8)
RIJEN = 8                  # hoogte van de matrix in pixels

# Kleuren van de RGB-leds (in %)
UIT = (0, 0, 0)
ROOD = (100, 0, 0)
ORANJE = (100, 35, 0)
GROEN = (0, 100, 0)


def init(board):
    global matrix, lcd, pots, led, keypad, buzzer, ref_led, speler_led, knop_hw
    matrix = board.matrix
    lcd = board.lcd
    pots = board.pots
    led = board.led
    keypad = board.keypad
    buzzer = board.buzzer
    ref_led = board.ref_led
    speler_led = board.speler_led
    knop_hw = board.knop
    buzzer.duty_u16(0)


def reset_state():
    """Alles terug naar beginstand (bij een nieuw spel, reset of testmenu)."""
    global _hint_until
    _hint_until = None
    _last[0] = ""
    _last[1] = ""
    for h in Hints.all:
        h.used = 0
    hint_requested.clear()
    all_off()


# ---------- Leds, drukknop en matrix (pixels) ----------
def set_rgb(rgb_led, values):
    """RGB-led op kleur zetten, waarden in % (0..100), bv. set_rgb(ref_led, GROEN)."""
    rgb_led.set(*values)


def knop():
    """True zolang de drukknop ingedrukt is."""
    return knop_hw.value() == 1


class Pixels:
    """Tekenen per pixel op de 32 x 8 matrix (zoals de MAX7219-driver van case 3):
    pixel(x, y, aan), fill(aan) en daarna write() om het te tonen."""

    def __init__(self):
        self.buf = [[0] * KOLS for _ in range(RIJEN)]

    def fill(self, on):
        v = 1 if on else 0
        for y in range(RIJEN):
            self.buf[y] = [v] * KOLS

    def pixel(self, x, y, on):
        if 0 <= x < KOLS and 0 <= y < RIJEN:
            self.buf[y][x] = 1 if on else 0

    def write(self):
        for y in range(RIJEN):
            row = self.buf[y]
            vals = [0, 0, 0, 0]
            for x in range(KOLS):
                if row[x]:
                    vals[x >> 3] |= 0x80 >> (x & 7)      # meest linkse kolom = bit 7
            matrix.write_row(y, vals)


pixels = Pixels()


def fill_matrix(on):
    """Alle pixels aan of uit en meteen tonen."""
    pixels.fill(on)
    pixels.write()


def flash_matrix(times=3):
    """Alle pixels knipperen."""
    for _ in range(times):
        fill_matrix(True)
        sleep_ms(150)
        fill_matrix(False)
        sleep_ms(120)


def all_off():
    """Alle leds, de matrix en de buzzer uit."""
    buzz_off()
    led(0)
    set_rgb(ref_led, UIT)
    set_rgb(speler_led, UIT)
    fill_matrix(False)


def play(notes, volume=20000):
    """Speel tonen (frequentie in Hz, duur in ms) en wacht tot ze klaar zijn."""
    for f, d in notes:
        buzzer.freq(f)
        buzzer.duty_u16(volume)
        try:
            sleep_ms(d)
        finally:
            buzz_off()
        sleep_ms(40)


# Geluiden van case 3 (frequentie in Hz, duur in ms)
SOUND_FAIL = [(220, 300)]
SOUND_SOLVED = [(523, 150), (659, 150), (784, 150), (1047, 400)]
SOUND_END = [(523, 150), (659, 150), (784, 150), (1047, 150), (1319, 500)]


# ---------- Waar zijn we? (bepaalt welke beheercodes werken) ----------
INACTIEF = "INACTIEF"     # box wacht op activatie
PUZZEL = "PUZZEL"         # een puzzel (of de eindcode) is bezig
EIND = "EIND"             # eindscherm "Code juist!"
TEST = "TEST"             # keuzescherm van het testmenu

context = INACTIEF
TEST_MODE = False          # True tijdens een puzzel uit het testmenu


# ---------- Geluid ----------
def buzz_on(freq):
    buzzer.freq(freq)
    buzzer.duty_u16(20000)


def buzz_off():
    buzzer.duty_u16(0)


def tone(freq, ms):
    buzz_on(freq)
    try:
        sleep_ms(ms)
    finally:
        buzz_off()


def melody_round():
    for f, d in ((523, 120), (659, 120), (784, 200)):
        tone(f, d); sleep_ms(20)


def melody_final():
    for f, d in ((523, 150), (659, 150), (784, 150), (1047, 300), (784, 150), (1047, 400)):
        tone(f, d); sleep_ms(20)


# ---------- LCD (met hint-overlay) ----------
_last = ["", ""]
_hint_until = None


def _write(a, b):
    a = "{:<16}".format(a[:16])
    b = "{:<16}".format(b[:16])
    if a != _last[0]:
        lcd.put(0, 0, a); _last[0] = a
    if b != _last[1]:
        lcd.put(0, 1, b); _last[1] = b


def lcd_lines(a, b, force=False):
    """Schrijf twee regels. Tijdens een hint wordt niets overschreven (tenzij force)."""
    global _hint_until
    if _hint_until is not None:
        if force or ticks_diff(ticks_ms(), _hint_until) >= 0:
            _hint_until = None
            _last[0] = ""
            _last[1] = ""
        else:
            return
    _write(a, b)


def message(a, b, ms=1300):
    """Toon even een melding en zet daarna het vorige scherm terug."""
    saved = list(_last)
    _write(a, b)
    sleep_ms(ms)
    _write(saved[0], saved[1])


# ---------- Uitzonderingen die het spelverloop sturen (zie game.py) ----------
class SkipPuzzle(Exception):
    """*8888#: huidige puzzel overslaan."""


class StartGame(Exception):
    """*1234#: box actief zetten."""


class OpenTestMenu(Exception):
    """*7777#: naar het testmenu."""


# ---------- Hints (via de broker: Commands/Hint, max 3 per puzzel) ----------
class Hints:
    all = []               # om bij een reset alle tellers terug op 0 te zetten

    def __init__(self, texts):
        self.texts = texts
        self.used = 0
        Hints.all.append(self)


def show_hint(h):
    global _hint_until
    if h.used >= len(h.texts):
        _write("Geen hints meer", "(max. 3)")
        _hint_until = ticks_add(ticks_ms(), 2000)
    else:
        a, b = h.texts[h.used]
        h.used += 1
        _write(a, b)
        _hint_until = ticks_add(ticks_ms(), 4500)


# ---------- Beheermenu ----------
def admin_menu():
    """Lees '* cijfers #'. Geeft de cijfers terug, of None na 10 s zonder toets."""
    global _hint_until
    saved = list(_last)
    _hint_until = None
    buzz_off()
    led(0)
    entry = ""
    last_key = ticks_ms()
    try:
        while True:
            _write("Beheercode:", "*" + entry + "_")
            k = keypad.get()
            now = ticks_ms()
            if k is not None:
                last_key = now
                if k == "#":
                    return entry
                if k == "*":
                    entry = ""
                elif len(entry) < 8:
                    entry += k
            if ticks_diff(now, last_key) >= config.ADMIN_TIMEOUT_MS:
                return None
            sleep_ms(10)
    finally:
        _write(saved[0], saved[1])


def handle_code(code):
    """Voer een beheercode uit. Gooit een uitzondering als het spelverloop moet veranderen."""
    if code is None:
        message("Beheermenu", "gesloten", 900)
        return
    if code == config.CODE_START:
        if context == INACTIEF:
            raise StartGame
    elif code == config.CODE_RESET:
        if context in (PUZZEL, EIND):
            raise ResetGame
    elif code == config.CODE_SKIP:
        if context == PUZZEL:
            raise SkipPuzzle
    elif code == config.CODE_TEST:
        if context in (INACTIEF, PUZZEL):
            raise OpenTestMenu
    elif code == config.CODE_MODE:
        if context == INACTIEF:
            new = settings.toggle_mode()
            if on_mode_change:
                on_mode_change(new)
            message("Modus gewijzigd", "Nu: " + new)
            return
    else:
        message("Onbekende code", "*" + code + "#")
        return
    message("Code werkt hier", "niet")


on_mode_change = None      # wordt door main.py ingevuld


def poll(hints=None):
    """Leest het keypad. '*' opent het beheermenu; andere toetsen worden teruggegeven.

    Een hint-commando van de spelleider wordt hier ook getoond (als de puzzel hints heeft).
    """
    if hint_requested.is_set():
        hint_requested.clear()
        if hints is not None:
            show_hint(hints)
    k = keypad.get()
    if k == "*":
        handle_code(admin_menu())
        return None
    return k


def wait_continue(l1, l2, l2alt=None):
    """Wacht tot er op # wordt gedrukt. Regel 2 mag een lijst zijn: die wisselt af."""
    if isinstance(l2, (list, tuple)):
        opts = list(l2)
    else:
        opts = [l2] + ([l2alt] if l2alt is not None else [])
    t0 = ticks_ms()
    while True:
        if poll() == "#":
            return
        i = (ticks_diff(ticks_ms(), t0) // 1500) % len(opts)
        lcd_lines(l1, opts[i])
        sleep_ms(10)
