# =====================================================================
#  ESCAPE ROOM BOX - HARDWARE: aanmaken van pinnen en apparaten
#  De pinnummers staan in instellingen.py.
#  Raspberry Pi 4B: via pi_hw.py (RPi.GPIO, smbus2, spidev); Pico W (Wokwi): via machine.
# =====================================================================
from instellingen import *
from drivers import LCD, Max7219, ADS1115, LcdMetOverlay

if MICROPYTHON:
    from machine import ADC, PWM, Pin, I2C, SPI
    SIMULATIE = False

    i2c = I2C(0, sda=Pin(PIN_SDA), scl=Pin(PIN_SCL), freq=400000)
    lcd_ruw = LCD(i2c, LCD_ADRES)
    _spi = SPI(0, baudrate=1000000, polarity=0, phase=0,
               sck=Pin(PIN_MATRIX_CLK), mosi=Pin(PIN_MATRIX_DIN))
    _cs = Pin(PIN_MATRIX_CS, Pin.OUT)
    POTS = [ADC(p) for p in PIN_POTS]
    ads = None                         # puzzel 3 maakt hem zelf aan bij een echte meting

    def opruimen():
        pass
else:
    from pi_hw import Pin, PWM, I2C, SPI, GeenPin, AdsKanaal, SimLCD, SIMULATIE, opruimen

    i2c = I2C(PI_I2C_BUS)
    lcd_ruw = SimLCD() if SIMULATIE else LCD(i2c, LCD_ADRES)
    _spi = SPI(PI_SPI_BUS, PI_SPI_CS, baudrate=1000000)
    _cs = GeenPin()
    ads = ADS1115(i2c, P3_ADS_ADRES)   # potmeters (A0-A2) en puzzel 3 (A3)
    POTS = [AdsKanaal(ads, k) for k in PI_POTS_KANALEN]

# LCD met een laag erboven voor de code-invoer (zie drivers.LcdMetOverlay)
lcd = LcdMetOverlay(lcd_ruw)

# Puzzel 3: toetsen (simulatie) of echte meting met de ADS1115
P3_SIM = P3_SIMULATIE if P3_SIMULATIE is not None else (MICROPYTHON or SIMULATIE)

# Gedeeld
BUZZER = PWM(Pin(PIN_BUZZER))
BUZZER.duty_u16(0)

# Keypad 3x4
TOETSEN = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("*", "0", "#"))
RIJ_PINNEN = [Pin(p, Pin.OUT, value=0) for p in PIN_KEYPAD_RIJEN]
KOL_PINNEN = [Pin(p, Pin.IN, Pin.PULL_DOWN) for p in PIN_KEYPAD_KOLOMMEN]

# Puzzel 1 (de referentie-led wordt ook in puzzel 3 gebruikt)
REF = [PWM(Pin(p), freq=1000) for p in PIN_REF_LED]
SPELER = [PWM(Pin(p), freq=1000) for p in PIN_SPELER_LED]
STATUS = Pin(PIN_STATUS, Pin.OUT)

# Puzzel 2 (de matrix wordt ook in puzzel 3 gebruikt)
matrix = Max7219(_spi, _cs, MATRIX_MODULES, MATRIX_HELDERHEID)
KNOP = Pin(PIN_KNOP, Pin.IN)   # externe pull-down: los = 0, ingedrukt = 1
