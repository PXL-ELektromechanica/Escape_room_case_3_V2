# =====================================================================
#  ESCAPE ROOM BOX - DRIVERS: LCD, ADS1115, MAX7219-dotmatrix
# =====================================================================
import time
from instellingen import MATRIX_MODULE0_RECHTS, MATRIX_BIT_LSB_LINKS, MATRIX_SPIEGEL_Y


class LCD:
    """LCD 16x2 met I2C-rugje (PCF8574)."""
    BL = 0x08
    EN = 0x04

    def __init__(self, i2c, addr=0x27, cols=16, rows=2):
        self.i2c, self.addr = i2c, addr
        self.cols, self.rows = cols, rows
        self.cache = [None] * rows
        time.sleep_ms(50)

        for n in (0x3, 0x3, 0x3, 0x2):
            self._nibble(n, 0)
            time.sleep_ms(5)

        for c in (0x28, 0x0C, 0x06, 0x01):
            self._cmd(c)

        time.sleep_ms(5)

    def _nibble(self, n, rs):
        d = (n << 4) | rs | self.BL
        self.i2c.writeto(self.addr, bytes([d | self.EN]))
        time.sleep_us(2)
        self.i2c.writeto(self.addr, bytes([d]))
        time.sleep_us(60)

    def _cmd(self, c):
        self._nibble(c >> 4, 0)
        self._nibble(c & 0xF, 0)

    def _data(self, c):
        self._nibble(c >> 4, 1)
        self._nibble(c & 0xF, 1)

    def toon(self, rij, tekst):
        if rij >= self.rows:
            return                     # deze LCD heeft maar 2 regels
        tekst = (tekst + " " * self.cols)[:self.cols]

        if self.cache[rij] == tekst:
            return

        self.cache[rij] = tekst
        self._cmd(0x80 | (0x00, 0x40, 0x14, 0x54)[rij])

        for ch in tekst:
            self._data(ord(ch))


class ADS1115:
    """Minimale driver: single-shot, +-4.096 V, 860 SPS (snel genoeg voor 3 potmeters)."""

    def __init__(self, i2c, addr=0x48):
        self.i2c, self.addr = i2c, addr

    def lees(self, kanaal):
        """Spanning in volt van kanaal 0..3 (tegen GND)."""
        cfg = 0x8000 | ((4 + kanaal) << 12) | 0x0200 | 0x0100 | 0x00E0 | 0x0003
        self.i2c.writeto_mem(self.addr, 0x01, bytes([cfg >> 8, cfg & 0xFF]))
        time.sleep_ms(2)
        for _ in range(10):                     # wachten tot de conversie klaar is (bit 15)
            if self.i2c.readfrom_mem(self.addr, 0x01, 2)[0] & 0x80:
                break
            time.sleep_ms(1)
        d = self.i2c.readfrom_mem(self.addr, 0x00, 2)
        w = (d[0] << 8) | d[1]
        if w & 0x8000:
            w -= 65536
        return w * 4.096 / 32768


class Max7219:
    """Gekoppelde MAX7219-modules (standaard 4 x 8x8 = 32x8 pixels), eenkleurig.
    x = 0 is de meest linkse pixel in beeld, y = 0 de bovenste rij."""

    def __init__(self, spi, cs, modules=4, helderheid=3):
        self.spi, self.cs, self.n = spi, cs, modules
        self.breedte = 8 * modules
        self.buf = [bytearray(modules) for _ in range(8)]    # buf[rij][chip]
        self.cs.value(1)
        for reg, val in ((0x0F, 0), (0x09, 0), (0x0B, 7), (0x0A, helderheid), (0x0C, 1)):
            self._alle(reg, val)     # geen displaytest, geen decode, 8 rijen, helderheid, aan
        self.fill(0)
        self.write()

    def _alle(self, reg, val):
        self.cs.value(0)
        self.spi.write(bytes([reg, val] * self.n))
        self.cs.value(1)

    def fill(self, aan=0):
        waarde = 0xFF if aan else 0x00
        for rij in self.buf:
            for chip in range(self.n):
                rij[chip] = waarde

    def pixel(self, x, y, aan=1):
        if not (0 <= x < self.breedte and 0 <= y < 8):
            return
        if MATRIX_SPIEGEL_Y:
            y = 7 - y
        module, kol = divmod(x, 8)                  # module 0 = links in beeld
        chip = self.n - 1 - module if MATRIX_MODULE0_RECHTS else module
        masker = (1 << kol) if MATRIX_BIT_LSB_LINKS else (0x80 >> kol)
        if aan:
            self.buf[y][chip] |= masker
        else:
            self.buf[y][chip] &= ~masker & 0xFF

    def write(self):
        for y in range(8):
            data = bytearray()
            for chip in range(self.n - 1, -1, -1):  # de laatste chip in de ketting krijgt zijn data eerst
                data.append(y + 1)
                data.append(self.buf[y][chip])
            self.cs.value(0)
            self.spi.write(data)
            self.cs.value(1)


class LcdMetOverlay:
    """Laag boven de LCD: een tijdelijke tekst (bv. de code die ingetikt wordt) kan over een
    regel gezet worden. Wat het spel intussen op die regel zet, wordt onthouden en daarna
    teruggezet. Zo overschrijven de puzzels de code-invoer niet."""

    def __init__(self, lcd):
        self._lcd = lcd
        self._gewenst = [""] * len(lcd.cache)
        self._overlay_rij = None

    @property
    def cache(self):
        return self._lcd.cache

    def toon(self, rij, tekst):
        if rij >= len(self._gewenst):
            return
        self._gewenst[rij] = tekst
        if rij != self._overlay_rij:
            self._lcd.toon(rij, tekst)

    def overlay(self, rij, tekst):
        """Zet tekst over regel rij tot overlay_uit()."""
        if self._overlay_rij is not None and self._overlay_rij != rij:
            self.overlay_uit()
        self._overlay_rij = rij
        self._lcd.toon(rij, tekst)

    def overlay_uit(self):
        """Haal de tijdelijke tekst weg en zet terug wat het spel op die regel wil."""
        rij = self._overlay_rij
        if rij is not None:
            self._overlay_rij = None
            self._lcd.toon(rij, self._gewenst[rij])
