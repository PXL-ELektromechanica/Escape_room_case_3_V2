# ============================================================
#  ESCAPE ROOM BOX 3  -  spelverloop (puzzels van case 3, zie wokwi/main.py)
#     Puzzel 1 RGB-kleurmatch   (3 potmeters, 2 RGB-leds, status-led)
#     Puzzel 2 Dotmatrix timing (matrix 4x 8x8, drukknop)
#     Puzzel 3 Weerstand        (netwerk bouwen; elk juist netwerk = 1 cijfer)
#  Na puzzel 3 toont de box de code (4 7 2 1) voor het keypad van de volgende box.
#
#  Verloop:
#     INACTIEF  --(*1234#, of in PLC-modus: Commands/Activeer of
#                  Commands/Start van de PLC)-->               SPEL
#     SPEL      --(puzzel 3 opgelost)--> EIND (+ in PLC-modus: "Opgelost" = true
#                  naar de PLC, die activeert de volgende box)
#     SPEL      --(*0000# of Commands/Reset)-->                INACTIEF
#     INACTIEF / SPEL --(*7777#)--> TESTMENU --(puzzel klaar)--> INACTIEF
#  PLC    = de box praat alleen met de PLC, nooit rechtstreeks met een andere box.
#  LOKAAL = de box werkt op zichzelf: start alleen met *1234#, negeert
#           Activeer/Start van de PLC en meldt "Opgelost" niet.
#  Beheercodes: zie config.py en hw.handle_code().
# ============================================================
import time

from codebox.compat import (sleep_ms, ticks_ms, ticks_diff, reset_requested, start_requested,
                            activate_requested, ResetGame)
from codebox import hw, settings
from codebox import puzzel1, puzzel2, puzzel3
import config

PUZZLES = {1: puzzel1, 2: puzzel2, 3: puzzel3}

# ---------- Status voor de broker ----------
active = 0                 # Stand: 1 = box actief (spel bezig), 0 = INACTIEF
opgelost = False           # True = alle puzzels opgelost, gemeld aan de PLC
on_active_change = None    # wordt door main.py ingevuld
on_opgelost_change = None  # wordt door main.py ingevuld: "Opgelost" naar de PLC sturen


def set_active(value):
    global active
    if value != active:
        active = value
        if on_active_change:
            on_active_change(value)


def set_opgelost(value):
    global opgelost
    if value != opgelost:
        opgelost = value
        if on_opgelost_change:
            on_opgelost_change(value)


# ---------- Schermen ----------
def inactive_screen():
    """Wacht tot de box geactiveerd wordt. Keert terug bij een start via de broker;
    *1234# gooit hw.StartGame."""
    hw.context = hw.INACTIEF
    set_active(0)
    set_opgelost(False)
    start_requested.clear()
    activate_requested.clear()
    t0 = ticks_ms()
    while True:
        # LOKAAL: de box werkt op zichzelf, alleen *1234# start het spel
        if activate_requested.is_set():          # vorige box is opgelost
            activate_requested.clear()
            if settings.mode == settings.PLC:
                return
            hw.message("Activeer genegeerd", "modus = LOKAAL")
        if start_requested.is_set():
            start_requested.clear()
            if settings.mode == settings.PLC:
                return
            hw.message("Start genegeerd", "modus = LOKAAL")
        hw.poll()
        if settings.mode == settings.LOKAAL:
            opts = ["Modus: LOKAAL", "*code# = start"]
        else:
            opts = ["Modus: PLC", "Wacht op PLC..."]
        i = (ticks_diff(ticks_ms(), t0) // 2000) % len(opts)
        hw.lcd_lines("Box INACTIEF", opts[i])
        sleep_ms(10)


def skipped(n):
    """*8888#: de puzzel telt als opgelost; meteen door naar de volgende (zoals in case 3)."""
    hw.all_off()
    hw.lcd_lines("Puzzel %d" % n, "opgelost", force=True)
    hw.tone(800, 100)
    sleep_ms(1200)


def play_puzzle(n):
    """Speel puzzel n. Geeft True terug als hij met *8888# overgeslagen is."""
    try:
        PUZZLES[n].run()
        return False
    except hw.SkipPuzzle:
        skipped(n)
        return True


def between_screen(done, nxt):
    """Na een opgeloste puzzel: wacht op # voor de volgende. *8888# hier = ook verder."""
    try:
        hw.wait_continue("Puzzel %d klaar" % done, "# voor puzzel %d" % nxt)
    except hw.SkipPuzzle:
        pass


def play_game():
    set_active(1)
    set_opgelost(False)
    hw.context = hw.PUZZEL
    hw.TEST_MODE = False

    for n in PUZZLES:
        skipped_it = play_puzzle(n)
        if n < len(PUZZLES) and not skipped_it:
            between_screen(n, n + 1)

    hw.context = hw.EIND
    linked = settings.mode == settings.PLC    # LOKAAL: niets melden aan de PLC
    line1 = "Code: %s" % " ".join(puzzel3.CODE)
    if linked and not config.IS_LAST_BOX:
        line2 = "Ga naar box %d" % (config.BOX_NR + 1)
    else:
        line2 = "Alles opgelost!"             # laatste box of LOKAAL
    hw.lcd_lines(line1, line2, force=True)
    if linked:
        set_opgelost(True)            # PLC krijgt "Opgelost" en activeert de volgende box
    hw.play(hw.SOUND_END)
    while True:                       # wacht op *0000# of een reset van de spelleider
        hw.poll()
        hw.lcd_lines(line1, line2)
        sleep_ms(10)


def test_menu():
    """Kies 1 puzzel (1-3) om apart te spelen. # of 10 s niets = terug."""
    hw.context = hw.TEST
    set_active(0)                     # een test is geen echt spel
    t0 = ticks_ms()
    while True:
        k = hw.keypad.get()
        if k is not None:
            t0 = ticks_ms()
        if k in ("1", "2", "3"):
            break
        if k == "#" or ticks_diff(ticks_ms(), t0) >= config.ADMIN_TIMEOUT_MS:
            return
        hw.lcd_lines("TEST: kies 1-3", "# = terug")
        sleep_ms(10)

    n = int(k)
    hw.context = hw.PUZZEL
    hw.TEST_MODE = True
    hw.lcd_lines("Test: puzzel %d" % n, "", force=True)
    sleep_ms(1200)
    play_puzzle(n)
    hw.TEST_MODE = False
    hw.all_off()
    hw.lcd_lines("Test klaar", "", force=True)
    sleep_ms(1500)


def run_forever():
    """Het hele spelverloop; beheercodes en commando's sturen de overgangen."""
    state = "INACTIEF"
    while True:
        try:
            hw.reset_state()
            if state == "INACTIEF":
                inactive_screen()          # keert terug bij een start via de broker
                state = "SPEL"
            elif state == "SPEL":
                play_game()                # stopt alleen via een uitzondering
            elif state == "TEST":
                test_menu()
                state = "INACTIEF"
        except hw.StartGame:
            state = "SPEL"
        except hw.OpenTestMenu:
            state = "TEST"
        except ResetGame:
            reset_requested.clear()
            hw.reset_state()
            hw.lcd_lines("RESET", "naar INACTIEF", force=True)
            time.sleep(1.5)       # gewone sleep: een 2de reset hier mag niets breken
            state = "INACTIEF"
