# =====================================================================
#  ESCAPE ROOM BOX - BUZZERGELUID IN DE SIMULATIE (Windows)
#  Speelt de toon van de buzzer af via de geluidskaart, zodat je de box ook hoort
#  in het simulatievenster (bv. met F5 in Visual Studio Code).
#  Per toonhoogte wordt één keer een kort WAV-bestand (blokgolf, zoals een buzzer) gemaakt
#  in een tijdelijke map; dat wordt in een lus afgespeeld tot de buzzer weer stil is.
#  Alleen op Windows (winsound); op andere systemen blijft het stil.
#  Uitzetten: vinkje "Geluid" in het venster, of de omgevingsvariabele ESCAPE_GELUID=0.
# =====================================================================
import atexit
import os
import shutil
import struct
import tempfile
import wave

try:
    import winsound
except ImportError:
    winsound = None

RATE = 22050
AAN = winsound is not None and os.getenv("ESCAPE_GELUID", "1") != "0"

_map = None
_bestanden = {}
_huidig = None                  # (frequentie, volumestap) die nu klinkt, of None


def beschikbaar():
    return winsound is not None


def _wav(freq, stap):
    """Pad naar een WAV met een blokgolf van freq Hz die naadloos in een lus kan."""
    global _map
    sleutel = (freq, stap)
    if sleutel in _bestanden:
        return _bestanden[sleutel]
    if _map is None:
        _map = tempfile.mkdtemp(prefix="escape_geluid_")
        atexit.register(shutil.rmtree, _map, True)
    perioden = max(1, round(freq * 0.25))              # ongeveer 0,25 s, een geheel aantal perioden
    n = max(2, round(RATE * perioden / freq))
    amplitude = int(3000 + 3000 * stap)                # stap 1..3: zacht .. hard
    data = bytearray()
    for i in range(n):
        hoog = (i * freq * 2 // RATE) % 2 == 0
        data += struct.pack("<h", amplitude if hoog else -amplitude)
    pad = os.path.join(_map, "toon_%d_%d.wav" % sleutel)
    with wave.open(pad, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(data))
    _bestanden[sleutel] = pad
    return pad


def zet(freq, duty):
    """Wordt opgeroepen bij elke wijziging van de buzzer (frequentie in Hz, duty_u16 0..65535)."""
    global _huidig
    if not AAN:
        return
    if duty <= 0 or freq <= 0:
        nieuw = None
    else:
        stap = 1 if duty < 10000 else 2 if duty < 25000 else 3
        nieuw = (int(freq), stap)
    if nieuw == _huidig:
        return
    _huidig = nieuw
    try:
        if nieuw is None:
            winsound.PlaySound(None, 0)
        else:
            winsound.PlaySound(_wav(*nieuw), winsound.SND_FILENAME | winsound.SND_ASYNC
                               | winsound.SND_LOOP | winsound.SND_NODEFAULT)
    except RuntimeError:
        pass


def aan(waarde):
    """Geluid aan of uit zetten (vinkje in het venster)."""
    global AAN, _huidig
    if winsound is None:
        return
    AAN = bool(waarde)
    if not AAN:
        _huidig = None
        try:
            winsound.PlaySound(None, 0)
        except RuntimeError:
            pass
