# =====================================================================
#  ESCAPE ROOM BOX - SIMULATIEVENSTER (tkinter, alleen zonder Raspberry Pi)
#  Toont de LCD, de RGB-leds, de status-led, de buzzer en de dotmatrix, met een
#  klikbaar keypad, drie potmeters en de drukknop. Zo kan je de box spelen op
#  Windows/Mac (bv. met F5 in Visual Studio Code).
#
#  Bediening met het toetsenbord: 0-9, * en # = keypad, spatie = drukknop.
#  Het spel draait in een aparte thread; dit venster leest alleen de toestand
#  van de gesimuleerde hardware (pi_hw._sim) en zet de ingangen.
# =====================================================================
import threading
import traceback
import tkinter as tk

from instellingen import *
import pi_hw
import sim_geluid
import hardware
import communicatie

_sim = pi_hw._sim

VERVERS_MS = 25          # zo vaak wordt het venster bijgewerkt
PIX = 15                 # grootte van een matrixpixel
PIX_GAT = 3              # ruimte tussen pixels
MODULE_GAT = 6           # extra ruimte tussen de 8x8-modules

KLEUR = {
    "achtergrond": "#1e2227",
    "paneel": "#2a2f36",
    "tekst": "#d7dce2",
    "zacht": "#8a939e",
    "lcd": "#7fb800",
    "lcd_tekst": "#13240a",
    "pixel_aan": "#ff3b2f",
    "pixel_uit": "#3a1714",
    "led_uit": "#3b4048",
    "knop": "#3b4350",
    "knop_in": "#5f6b7d",
}


def _hex(r, g, b):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in (r, g, b))


def _led_kleur(pinnen):
    """Kleur van een RGB-led uit de PWM-waarden (0..65535) van zijn drie pinnen."""
    waarden = [_sim.pwm.get(p, (0, 0))[1] / 65535 for p in pinnen]
    if max(waarden) < 0.01:
        return KLEUR["led_uit"]
    return _hex(*(40 + 215 * w for w in waarden))


def _matrix_pixel(x, y):
    """Is pixel (x, y) in beeld aan? Omgekeerde van Max7219.pixel() in drivers.py,
    toegepast op wat echt naar de chips gestuurd is (dus ook oriëntatiefouten zie je)."""
    if MATRIX_SPIEGEL_Y:
        y = 7 - y
    module, kol = divmod(x, 8)
    chip = MATRIX_MODULES - 1 - module if MATRIX_MODULE0_RECHTS else module
    masker = (1 << kol) if MATRIX_BIT_LSB_LINKS else (0x80 >> kol)
    return bool(_sim.matrix[y][chip] & masker)


class Venster:

    def __init__(self, root, bij_sluiten):
        self.root = root
        self.bij_sluiten = bij_sluiten
        self.ingedrukt = {}            # keycode -> teken (toetsenbord)
        root.title("Escape Room Box - simulatie (%s)" % BOX_ID)
        root.configure(bg=KLEUR["achtergrond"])
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.sluiten)

        hoofd = tk.Frame(root, bg=KLEUR["achtergrond"], padx=14, pady=14)
        hoofd.pack()

        self._maak_lcd(hoofd)
        self._maak_matrix(hoofd)
        self._maak_leds(hoofd)

        onder = tk.Frame(hoofd, bg=KLEUR["achtergrond"])
        onder.pack(fill="x", pady=(10, 0))
        self._maak_keypad(onder)
        self._maak_bediening(onder)
        self._maak_statusbalk(hoofd)

        root.bind("<KeyPress>", self._toets_in)
        root.bind("<KeyRelease>", self._toets_uit)
        root.after(VERVERS_MS, self.ververs)

    # ---------- onderdelen ----------
    def _paneel(self, ouder, titel):
        f = tk.LabelFrame(ouder, text=" %s " % titel, bg=KLEUR["paneel"], fg=KLEUR["zacht"],
                          bd=1, relief="solid", padx=10, pady=8, font=("Segoe UI", 9))
        return f

    def _maak_lcd(self, ouder):
        p = self._paneel(ouder, "LCD 16x2")
        p.pack(fill="x")
        self.lcd = tk.Label(p, text="", font=("Consolas", 20, "bold"), justify="left",
                            bg=KLEUR["lcd"], fg=KLEUR["lcd_tekst"], padx=12, pady=6, anchor="w")
        self.lcd.pack()
        self._lcd_tekst = None

    def _maak_matrix(self, ouder):
        p = self._paneel(ouder, "Dotmatrix %dx8" % KOLS)
        p.pack(fill="x", pady=(10, 0))
        stap = PIX + PIX_GAT
        breedte = KOLS * stap + (MATRIX_MODULES - 1) * MODULE_GAT + PIX_GAT
        self.matrix = tk.Canvas(p, width=breedte, height=8 * stap + PIX_GAT,
                                bg="#120807", highlightthickness=0)
        self.matrix.pack()
        self.pixels = []
        for y in range(8):
            rij = []
            for x in range(KOLS):
                x0 = PIX_GAT + x * stap + (x // 8) * MODULE_GAT
                y0 = PIX_GAT + y * stap
                rij.append(self.matrix.create_oval(x0, y0, x0 + PIX, y0 + PIX,
                                                   fill=KLEUR["pixel_uit"], outline=""))
            self.pixels.append(rij)
        self._pixel_aan = [[False] * KOLS for _ in range(8)]

    def _led(self, ouder, titel, maat=34):
        f = tk.Frame(ouder, bg=KLEUR["paneel"])
        f.pack(side="left", padx=12)
        c = tk.Canvas(f, width=maat, height=maat, bg=KLEUR["paneel"], highlightthickness=0)
        c.pack()
        ovaal = c.create_oval(2, 2, maat - 2, maat - 2, fill=KLEUR["led_uit"], outline="#000")
        tk.Label(f, text=titel, bg=KLEUR["paneel"], fg=KLEUR["zacht"], font=("Segoe UI", 9)).pack()
        return c, ovaal

    def _maak_leds(self, ouder):
        p = self._paneel(ouder, "Leds en buzzer")
        p.pack(fill="x", pady=(10, 0))
        self.led_ref = self._led(p, "Referentie")
        self.led_speler = self._led(p, "Speler")
        self.led_status = self._led(p, "Status", 24)
        self.geluid = tk.BooleanVar(value=sim_geluid.AAN)
        knop = tk.Checkbutton(p, text="Geluid", variable=self.geluid,
                              command=lambda: sim_geluid.aan(self.geluid.get()),
                              bg=KLEUR["paneel"], fg=KLEUR["tekst"], selectcolor=KLEUR["knop"],
                              activebackground=KLEUR["paneel"], activeforeground=KLEUR["tekst"],
                              font=("Segoe UI", 10))
        if not sim_geluid.beschikbaar():
            knop.configure(state="disabled", text="Geluid (alleen Windows)")
        knop.pack(side="right", padx=(4, 8))
        self.buzzer = tk.Label(p, text="", width=12, bg=KLEUR["paneel"], fg=KLEUR["tekst"],
                               font=("Segoe UI", 11, "bold"))
        self.buzzer.pack(side="right", padx=4)

    def _maak_keypad(self, ouder):
        p = self._paneel(ouder, "Keypad")
        p.pack(side="left", anchor="n")
        for r, rij in enumerate(pi_hw._Sim.TOETSEN):
            for c, teken in enumerate(rij):
                b = tk.Label(p, text=teken, width=4, height=2, bg=KLEUR["knop"], fg=KLEUR["tekst"],
                             font=("Segoe UI", 14, "bold"), relief="raised", bd=2, cursor="hand2")
                b.grid(row=r, column=c, padx=3, pady=3)
                b.bind("<ButtonPress-1>", lambda e, rc=(r, c), w=b: self._keypad(rc, w, True))
                b.bind("<ButtonRelease-1>", lambda e, rc=(r, c), w=b: self._keypad(rc, w, False))

    def _maak_bediening(self, ouder):
        p = self._paneel(ouder, "Potmeters (puzzel 1) en drukknop (puzzel 2)")
        p.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.potten = []
        for i, naam in enumerate(("R", "G", "B")):
            rij = tk.Frame(p, bg=KLEUR["paneel"])
            rij.pack(fill="x")
            tk.Label(rij, text=naam, width=2, bg=KLEUR["paneel"], fg=("#ff6b6b", "#5fd35f", "#6b9bff")[i],
                     font=("Segoe UI", 11, "bold")).pack(side="left")
            s = tk.Scale(rij, from_=0, to=100, orient="horizontal", length=230, showvalue=True,
                         bg=KLEUR["paneel"], fg=KLEUR["tekst"], troughcolor="#444b55",
                         highlightthickness=0, bd=0, command=lambda w, k=i: self._pot(k, w))
            s.pack(side="left", fill="x", expand=True)
            self.potten.append(s)

        self.knop = tk.Label(p, text="DRUKKNOP\n(spatie)", height=3, bg="#b3261e", fg="white",
                             font=("Segoe UI", 12, "bold"), relief="raised", bd=3, cursor="hand2")
        self.knop.pack(fill="x", pady=(10, 0))
        self.knop.bind("<ButtonPress-1>", lambda e: self._drukknop(True))
        self.knop.bind("<ButtonRelease-1>", lambda e: self._drukknop(False))

    def _maak_statusbalk(self, ouder):
        self.status = tk.Label(ouder, text="", anchor="w", justify="left", bg=KLEUR["achtergrond"],
                               fg=KLEUR["zacht"], font=("Segoe UI", 9))
        self.status.pack(fill="x", pady=(10, 0))

    # ---------- invoer ----------
    def _keypad(self, rc, knop, in_):
        _sim.toets = rc if in_ else None
        knop.configure(relief="sunken" if in_ else "raised", bg=KLEUR["knop_in"] if in_ else KLEUR["knop"])

    def _drukknop(self, in_):
        _sim.knop = in_
        self.knop.configure(relief="sunken" if in_ else "raised", bg="#e0453a" if in_ else "#b3261e")

    def _pot(self, kanaal, waarde):
        _sim.ads[PI_POTS_KANALEN[kanaal]] = float(waarde) / 100 * ADS_VCC

    def _toets_in(self, e):
        if e.keysym == "space":
            if not _sim.knop:
                self._drukknop(True)
            return
        if e.char and e.char in "0123456789*#" and e.keycode not in self.ingedrukt:
            for r, rij in enumerate(pi_hw._Sim.TOETSEN):
                if e.char in rij:
                    self.ingedrukt[e.keycode] = e.char
                    _sim.toets = (r, rij.index(e.char))

    def _toets_uit(self, e):
        if e.keysym == "space":
            self._drukknop(False)
            return
        if self.ingedrukt.pop(e.keycode, None) is not None:
            _sim.toets = None

    # ---------- uitvoer ----------
    def ververs(self):
        lcd = "\n".join(r if r is not None else " " * 16 for r in hardware.lcd.cache)
        lcd = lcd.replace("\xff", "█")      # verborgen cijfer van een code: vol blokje zoals op de LCD
        if lcd != self._lcd_tekst:
            self._lcd_tekst = lcd
            self.lcd.configure(text=lcd)

        for y in range(8):
            for x in range(KOLS):
                aan = _matrix_pixel(x, y)
                if aan != self._pixel_aan[y][x]:
                    self._pixel_aan[y][x] = aan
                    self.matrix.itemconfigure(self.pixels[y][x],
                                              fill=KLEUR["pixel_aan"] if aan else KLEUR["pixel_uit"])

        for (c, ovaal), pinnen in ((self.led_ref, PIN_REF_LED), (self.led_speler, PIN_SPELER_LED)):
            c.itemconfigure(ovaal, fill=_led_kleur(pinnen))
        c, ovaal = self.led_status
        c.itemconfigure(ovaal, fill="#ffd23f" if _sim.pins.get(PIN_STATUS) else KLEUR["led_uit"])

        freq, duty = _sim.pwm.get(PIN_BUZZER, (0, 0))
        self.buzzer.configure(text=("♪ %d Hz" % freq) if duty else "buzzer stil",
                              fg="#ffd23f" if duty else KLEUR["zacht"])

        if MQTT_AAN:
            mqtt = "MQTT: verbonden met %s" % MQTT_BROKER if communicatie.verbonden() else "MQTT: offline"
            andere = ", ".join("%s=%s" % kv for kv in sorted(communicatie.andere_boxen.items()))
            mqtt += "   |   status: %s" % communicatie._bewaard.get("status")
            if andere:
                mqtt += "   |   andere boxen: " + andere
        else:
            mqtt = "MQTT uit (MQTT_AAN = False)"
        self.status.configure(text=mqtt + "\nToetsenbord: 0-9 * # = keypad, spatie = drukknop"
                                          "   |   *0000# reset, *7777# testmenu, *8888# puzzel overslaan")

        self.root.after(VERVERS_MS, self.ververs)

    def sluiten(self):
        try:
            self.bij_sluiten()
        finally:
            self.root.destroy()


def start(spel, bij_sluiten):
    """Open het venster en laat spel() in een achtergrond-thread lopen. Blokkeert tot het venster dicht is."""
    def draai():
        try:
            spel()
        except Exception:
            traceback.print_exc()
            hardware.lcd.toon(0, "FOUT in het spel")
            hardware.lcd.toon(1, "zie de terminal")

    try:                                   # Windows: scherp venster bij schermschaal 125-150 %
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    Venster(root, bij_sluiten)
    threading.Thread(target=draai, daemon=True).start()
    root.mainloop()
