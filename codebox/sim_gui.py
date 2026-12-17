"""Simulatie van de hardware van box 3 in een tkinter-venster.

Het spel draait in een eigen thread en schrijft naar de Sim*-objecten hieronder.
Het venster leest die objecten elke 40 ms uit en tekent ze (tkinter mag enkel
vanuit de hoofdthread aangesproken worden).

Bediening met het toetsenbord:
    spatie          = drukknop (puzzel 2; ingedrukt houden telt als inhouden)
    0-9, *, #       = keypad   (* = beheermenu, # = bevestigen/verder;
                                puzzel 3: 1-8 = weerstand, 9 = serie/parallel, 0 = wissen)
    muis            = potmeters R/G/B (puzzel 1), spelleider-knoppen (Start/Hint/Reset)

Geluid: op Windows speelt de buzzer echt af (winsound, zit standaard in Python).
Op andere systemen blijft de buzzer stil in de simulatie.
"""
import os
import queue
import struct
import tempfile
import threading
import tkinter as tk
import wave

import config

try:
    import winsound
except ImportError:          # geen Windows: geen geluid in de simulatie
    winsound = None

ON = "#ff3b30"
OFF = "#3a1010"
LCD_BG = "#7fbf3f"
LCD_FG = "#10200a"


# ============================================================
# Gesimuleerde onderdelen (zelfde API als de MicroPython-drivers)
# ============================================================

class SimMatrix:
    """4 x MAX7219 8x8 = 32 kolommen x 8 rijen."""

    def __init__(self):
        self.rows = [[0] * 32 for _ in range(8)]

    def clear(self):
        self.fill(False)

    def fill(self, on):
        v = 1 if on else 0
        for r in range(8):
            self.rows[r] = [v] * 32

    def write_row(self, row, vals):
        self.rows[row] = [(vals[x >> 3] >> (7 - (x & 7))) & 1 for x in range(32)]


class SimLcd:
    def __init__(self):
        self.lines = [" " * 16, " " * 16]

    def put(self, col, row, text):
        line = self.lines[row]
        self.lines[row] = (line[:col] + text + line[col + len(text):])[:16]


class SimPot:
    def __init__(self, value=32768):
        self.value = value

    def read_u16(self):
        return self.value


class SimLed:
    def __init__(self):
        self.state = 0

    def __call__(self, v=None):
        if v is None:
            return self.state
        self.state = 1 if v else 0


class SimKeypad:
    def __init__(self):
        self.q = queue.Queue()

    def press(self, key):
        self.q.put(key)

    def get(self):
        try:
            return self.q.get_nowait()
        except queue.Empty:
            return None


class _ToonSpeler:
    """Speelt een blokgolf (buzzergeluid) in een lus af tot stop() (alleen Windows).

    Per frequentie wordt één keer een klein WAV-bestand gemaakt in de temp-map.
    """
    RATE = 22050
    VOLUME = 6000            # 0..32767

    def __init__(self):
        self.dir = os.path.join(tempfile.gettempdir(), "codebox_tonen")
        os.makedirs(self.dir, exist_ok=True)

    def _wav(self, freq):
        path = os.path.join(self.dir, "toon_%d.wav" % freq)
        if not os.path.exists(path):
            period = self.RATE / freq
            cycles = max(1, round(freq * 0.25))          # ~0,25 s, hele periodes = geen klik
            n = int(round(cycles * period))
            samples = [self.VOLUME if (i % period) < period / 2 else -self.VOLUME
                       for i in range(n)]
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(self.RATE)
                w.writeframes(struct.pack("<%dh" % n, *samples))
        return path

    def play(self, freq):
        winsound.PlaySound(self._wav(freq),
                           winsound.SND_FILENAME | winsound.SND_ASYNC
                           | winsound.SND_LOOP | winsound.SND_NODEFAULT)

    def stop(self):
        winsound.PlaySound(None, 0)


class SimBuzzer:
    def __init__(self):
        self._freq = 0
        self._duty = 0
        self.muted = False
        self._playing = 0
        self._lock = threading.Lock()
        self._player = _ToonSpeler() if winsound else None

    def freq(self, f):
        self._freq = int(f)
        self._update()

    def duty_u16(self, d):
        self._duty = d
        self._update()

    def set_muted(self, muted):
        self.muted = muted
        self._update()

    def _update(self):
        if self._player is None:
            return
        want = self._freq if (self._duty > 0 and not self.muted and self._freq > 0) else 0
        with self._lock:
            if want == self._playing:
                return
            self._playing = want
            try:
                if want:
                    self._player.play(want)
                else:
                    self._player.stop()
            except RuntimeError as e:          # bv. geen geluidskaart
                print("Geluid uitgeschakeld:", e)
                self._player = None

    @property
    def sounding(self):
        return self._duty > 0


class SimButton:
    """Drukknop naar 3V3 met externe pull-down: value() == 1 betekent ingedrukt (zoals in case 3)."""

    def __init__(self):
        self.pressed = False

    def value(self):
        return 1 if self.pressed else 0


class SimRgbLed:
    """RGB-led: set(r, g, b) in % (0..100)."""

    def __init__(self):
        self.rgb = (0, 0, 0)

    def set(self, r, g, b):
        self.rgb = (r, g, b)

    def color(self):
        """Kleur voor tkinter: bij 'uit' een donkere led."""
        r, g, b = (max(0, min(100, v)) for v in self.rgb)
        if r + g + b < 1:
            return "#2a2a2a"
        return "#%02x%02x%02x" % tuple(int(v * 255 / 100) for v in (r, g, b))


class SimBoard:
    def __init__(self):
        self.matrix = SimMatrix()
        self.lcd = SimLcd()
        self.pots = (SimPot(), SimPot(), SimPot())   # R, G, B (puzzel 1)
        self.led = SimLed()                          # status-led
        self.ref_led = SimRgbLed()                   # referentie-led (puzzel 1 en 3)
        self.speler_led = SimRgbLed()                # speler-led (puzzel 1)
        self.knop = SimButton()                      # drukknop (puzzel 2)
        self.keypad = SimKeypad()
        self.buzzer = SimBuzzer()


# ============================================================
# Venster
# ============================================================

class SimWindow:
    CELL = 18

    def __init__(self, board, on_command, on_close=None):
        """on_command(naam) wordt aangeroepen door de spelleider-knoppen,
        met dezelfde namen als de broker-commando's (bv. "Commands/Reset")."""
        self.board = board
        self.on_command = on_command
        self.on_close = on_close
        self.stand = 0
        self.mode = ""
        self.mqtt_status = "nog niet verbonden"
        self.log_lines = []

        self.root = tk.Tk()
        self.root.title("%s - Escape room box simulatie" % config.NODE_NAME)
        self.root.configure(bg="#1e1e1e")
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self._build_status_bar()
        self._build_matrix()
        self._build_lcd()
        self._build_controls()
        self._build_log()
        self._bind_keys()

        self._prev_matrix = None
        self.root.after(40, self._refresh)

    # ---------------- opbouw ----------------

    def _frame(self, parent=None, **kw):
        return tk.Frame(parent or self.root, bg="#1e1e1e", **kw)

    def _label(self, parent, text="", **kw):
        kw.setdefault("fg", "#dddddd")
        kw.setdefault("bg", "#1e1e1e")
        return tk.Label(parent, text=text, **kw)

    def _build_status_bar(self):
        bar = self._frame()
        bar.pack(fill="x", padx=10, pady=(10, 4))

        # Toestand van de box (niet klikbaar: volgt het spel)
        self.stand_lbl = tk.Label(bar, text="Stand", width=20, fg="white", bg="#555555")
        self.stand_lbl.pack(side="left")
        self.mode_lbl = self._label(bar, width=14)
        self.mode_lbl.pack(side="left", padx=(6, 12))

        # Spelleider-knoppen: doen hetzelfde als de commando's via de broker
        self._label(bar, "Spelleider:").pack(side="left")
        for text, name in (("Activeer (vorige box)", "Commands/Activeer"),
                           ("Start (PLC)", "Commands/Start"),
                           ("Hint", "Commands/Hint"),
                           ("Reset", "Commands/Reset")):
            tk.Button(bar, text=text, takefocus=0,
                      command=lambda n=name: self.on_command(n)).pack(side="left", padx=2)

        self.sound_var = tk.BooleanVar(value=True)
        tk.Checkbutton(bar, text="Geluid", variable=self.sound_var, takefocus=0,
                       command=lambda: self.board.buzzer.set_muted(not self.sound_var.get()),
                       fg="#dddddd", bg="#1e1e1e", selectcolor="#333333",
                       activebackground="#1e1e1e", activeforeground="#ffffff"
                       ).pack(side="left", padx=(12, 0))

        self.mqtt_lbl = self._label(bar, anchor="e")
        self.mqtt_lbl.pack(side="right")

    def _build_matrix(self):
        c = self.CELL
        gap = 8                                    # ruimte tussen de 4 modules
        self.canvas = tk.Canvas(self.root, width=32 * c + 8 + 3 * gap, height=8 * c + 8,
                                bg="#111111", highlightthickness=0)
        self.canvas.pack(padx=10, pady=4)
        self.dots = []
        for y in range(8):
            row = []
            for x in range(32):
                x0 = 4 + x * c + gap * (x // 8)
                row.append(self.canvas.create_oval(x0 + 2, 4 + y * c + 2,
                                                   x0 + c - 2, 4 + y * c + c - 2,
                                                   fill=OFF, outline=""))
            self.dots.append(row)

    def _build_lcd(self):
        self.lcd_lbl = tk.Label(self.root, font=("Consolas", 20, "bold"), bg=LCD_BG, fg=LCD_FG,
                                justify="left", padx=12, pady=6, width=16)
        self.lcd_lbl.pack(padx=10, pady=6)

    def _build_controls(self):
        row = self._frame()
        row.pack(padx=10, pady=6)

        # --- drukknop (puzzel 2) ---
        pad = self._frame(row)
        pad.grid(row=0, column=0, padx=12)
        self._label(pad, "Drukknop (spatie)").pack()
        b = tk.Button(pad, text="DRUK", width=8, height=3, takefocus=0,
                      bg="#c0392b", fg="white", activebackground="#e74c3c")
        b.pack(pady=4)
        b.bind("<ButtonPress-1>", lambda e: self._knop(True))
        b.bind("<ButtonRelease-1>", lambda e: self._knop(False))

        # --- keypad ---
        kp = self._frame(row)
        kp.grid(row=0, column=1, padx=12)
        self._label(kp, "Keypad (0-9 * #)").grid(row=0, column=0, columnspan=3)
        keys = ("123", "456", "789", "*0#")
        for r, line in enumerate(keys):
            for col, k in enumerate(line):
                tk.Button(kp, text=k, width=4, takefocus=0,
                          command=lambda k=k: self.board.keypad.press(k)
                          ).grid(row=r + 1, column=col, padx=2, pady=2)

        # --- potmeters ---
        pots = self._frame(row)
        pots.grid(row=0, column=2, padx=12)
        for i, (name, kleur) in enumerate((("R", "#ff6b6b"), ("G", "#6bff8a"), ("B", "#6ba8ff"))):
            self._label(pots, "Potmeter " + name, fg=kleur).grid(row=i, column=0, sticky="w")
            s = tk.Scale(pots, from_=0, to=65535, orient="horizontal", length=220,
                         showvalue=False, takefocus=0, bg="#1e1e1e", fg="#dddddd",
                         highlightthickness=0,
                         command=lambda v, i=i: self._pot(i, v))
            s.set(self.board.pots[i].value)
            s.grid(row=i, column=1)
            s.bind("<ButtonRelease-1>", lambda e: self.root.focus_set())

        # --- leds en buzzer ---
        out = self._frame(row)
        out.grid(row=0, column=3, padx=12)
        leds = self._frame(out)
        leds.pack()
        self.led_canvas = {}
        for col, (key, name) in enumerate((("ref", "Referentie"), ("speler", "Speler"),
                                           ("status", "Status"))):
            self._label(leds, name).grid(row=0, column=col, padx=4)
            c = tk.Canvas(leds, width=40, height=40, bg="#1e1e1e", highlightthickness=0)
            dot = c.create_oval(4, 4, 36, 36, fill=OFF, outline="#555555")
            c.grid(row=1, column=col, padx=4)
            self.led_canvas[key] = (c, dot)
        self.buzz_lbl = self._label(out, "Buzzer: stil", width=16)
        self.buzz_lbl.pack(pady=(8, 0))

    def _build_log(self):
        self.log_lbl = self._label(self.root, justify="left", anchor="w",
                                   font=("Consolas", 9), fg="#9aa0a6")
        self.log_lbl.pack(fill="x", padx=10, pady=(0, 10))

    def _bind_keys(self):
        self.root.bind("<KeyPress-space>", lambda e: self._knop(True))
        self.root.bind("<KeyRelease-space>", lambda e: self._knop(False))
        self.root.bind("<Key>", self._key)
        self.root.focus_set()

    # ---------------- invoer ----------------

    def _knop(self, pressed):
        self.board.knop.pressed = pressed

    def _pot(self, idx, value):
        self.board.pots[idx].value = int(float(value))

    def _key(self, event):
        if event.char and event.char in "0123456789*#":
            self.board.keypad.press(event.char)

    # ---------------- vanuit andere threads (thread-safe) ----------------

    def set_stand(self, value):
        self.stand = value

    def set_mode(self, mode):
        self.mode = mode

    def set_mqtt_status(self, text):
        self.mqtt_status = text

    def log(self, text):
        self.log_lines = (self.log_lines + [text])[-4:]

    # ---------------- tekenen ----------------

    def _refresh(self):
        b = self.board
        snapshot = [row[:] for row in b.matrix.rows]
        if snapshot != self._prev_matrix:
            for y in range(8):
                for x in range(32):
                    if self._prev_matrix is None or snapshot[y][x] != self._prev_matrix[y][x]:
                        self.canvas.itemconfigure(self.dots[y][x], fill=ON if snapshot[y][x] else OFF)
            self._prev_matrix = snapshot

        self.lcd_lbl.configure(text=b.lcd.lines[0] + "\n" + b.lcd.lines[1])
        for key, fill in (("ref", b.ref_led.color()), ("speler", b.speler_led.color()),
                          ("status", "#ffd54f" if b.led.state else "#2a2a2a")):
            c, dot = self.led_canvas[key]
            c.itemconfigure(dot, fill=fill)
        self.buzz_lbl.configure(text="Buzzer: %d Hz" % b.buzzer._freq if b.buzzer.sounding
                                else "Buzzer: stil")

        if self.stand:
            self.stand_lbl.configure(text="Stand 1: box ACTIEF", bg="#2e7d32")
        else:
            self.stand_lbl.configure(text="Stand 0: INACTIEF", bg="#555555")
        self.mode_lbl.configure(text="Modus: " + self.mode)
        self.mqtt_lbl.configure(text="MQTT: " + self.mqtt_status)
        self.log_lbl.configure(text="\n".join(self.log_lines))

        self.root.after(40, self._refresh)

    def _close(self):
        self.board.buzzer.set_muted(True)      # geluid stoppen
        if self.on_close:
            self.on_close()
        self.root.destroy()

    def mainloop(self):
        self.root.mainloop()
