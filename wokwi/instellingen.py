# =====================================================================
#  ESCAPE ROOM BOX - INSTELLINGEN
#  Alles wat je wilt aanpassen staat in dit bestand.
#  Dezelfde code draait op de Raspberry Pi 4B (het echte project) en op een
#  Pico W in Wokwi (alleen simulatie). Waar ze verschillen staat er een
#  "if MICROPYTHON:" (Pico/Wokwi) met een "else:" (Raspberry Pi 4B).
# =====================================================================
import sys
MICROPYTHON = sys.implementation.name == "micropython"   # True = Pico W (Wokwi), False = Raspberry Pi

# ---------- Keypad-codes ----------
# Op het LCD verschijnt bij het intikken een blokje per cijfer: de code zelf blijft verborgen.
CODE_START = "*1234#"         # doos actief zetten, het spel start (alleen vanuit inactief)
CODE_MODUS = "*9999#"         # wisselen tussen LOKAAL en PLC (alleen vanuit inactief)
CODE_RESET = "*0000#"         # OP ELK MOMENT: terug naar inactief (ook midden in een puzzel)
CODE_TEST = "*7777#"          # OP ELK MOMENT: naar het testmenu (één puzzel apart spelen)
CODE_OVERSLAAN = "*8888#"     # TIJDENS EEN PUZZEL: telt als opgelost, meteen naar de volgende puzzel
CODE_CIJFERS = 4              # aantal cijfers tussen * en #
CODE_TIMEOUT_MS = 8000        # na een * vervalt de code als er zo lang (ms) geen toets meer komt
MODUS_BESTAND = "modus.txt"   # hierin onthoudt de doos de keuze LOKAAL/PLC (naast main.py)

# ---------- MQTT met Sparkplug B: communicatie met de andere boxen ----------
# De topics en metrics staan uitgelegd bovenaan communicatie.py.
# Op de Raspberry Pi kan je de broker-gegevens ook in het bestand .env zetten (zie config.py);
# die waarden gaan dan voor op de waarden hieronder.
MQTT_AAN = True                     # False = geen MQTT, de box werkt volledig lokaal
BOX_ID = "box2"                     # unieke naam van deze box (elke box een andere!) = Sparkplug node-id
MQTT_BROKER = "test.mosquitto.org"  # publieke testbroker: iedereen kan meelezen en commando's sturen
MQTT_POORT = 1883                   # 1883 zonder TLS, 8883 met TLS
MQTT_TLS = False                    # True voor een broker met TLS (bv. EMQX Cloud)
MQTT_GEBRUIKER = ""                 # leeg = zonder login
MQTT_WACHTWOORD = ""
MQTT_KEEPALIVE = 30                 # seconden; de broker stuurt de NDEATH als de box zo lang zwijgt (x1,5)
MQTT_HERVERBIND_MS = 60000          # Pico: zo vaak opnieuw verbinden als de verbinding weg is (de Pi doet dit vanzelf)
MQTT_STUUR_CODE = True              # na puzzel 3 de code doorsturen naar de andere boxen
VOLGENDE_BOX = "box3"               # na puzzel 3 deze box starten (Commando/Start); "" = niemand
# Op LOKAAL voert de box geen commando's van de PLC uit, wel van andere boxen. Een andere box zet
# zijn naam in de metric "Afzender"; zonder afzender (of "PLC") komt het commando van de PLC.

# Sparkplug B: topics zijn spBv1.0/<SPB_GROEP>/<type>/<BOX_ID>[/<SPB_DEVICE>]
SPB_GROEP = "PXL_EscapeRoom"        # zelfde groep voor alle boxen; maak dit uniek op een publieke broker
SPB_DEVICE = "Puzzels"              # device onder de node met de spelmetrics

# Alleen Pico W (Wokwi): WiFi
WIFI_SSID = "Wokwi-GUEST"           # Wokwi: "Wokwi-GUEST" zonder wachtwoord
WIFI_WACHTWOORD = ""
WIFI_TIMEOUT_MS = 10000             # zo lang proberen te verbinden met de WiFi

# ---------- Pinnen ----------
if MICROPYTHON:
    # Raspberry Pi Pico W in Wokwi (GP-nummers, zie wokwi/diagram.json)
    PIN_SDA = 0                       # I2C-bus voor LCD (en ADS1115)
    PIN_SCL = 1
    PIN_BUZZER = 17
    PIN_KEYPAD_RIJEN = (8, 7, 6, 5)   # R1-R4
    PIN_KEYPAD_KOLOMMEN = (4, 3, 2)   # C1-C3
    PIN_POTS = (26, 27, 28)           # puzzel 1: potmeters R, G, B (ingebouwde ADC)
    PIN_REF_LED = (15, 14, 13)        # referentie-led R, G, B (puzzel 1 en 3) - breadboard 1, links
    PIN_SPELER_LED = (12, 11, 10)     # speler-led R, G, B (puzzel 1) - breadboard 1, rechts
    PIN_STATUS = 9                    # status-led (puzzel 1) - breadboard 1, kolom 15
    PIN_MATRIX_CLK = 18               # dotmatrix (puzzel 2 en 3)
    PIN_MATRIX_DIN = 19
    PIN_MATRIX_CS = 20
    PIN_KNOP = 22                     # drukknop naar 3V3 met externe pull-down 10k (puzzel 2), naast de matrix
else:
    # Raspberry Pi 4B (BCM-nummers, NIET de fysieke pinnummers; zie de tabel in README.md)
    # Vaste bussen: I2C1 = GPIO 2 (SDA) / 3 (SCL) voor LCD en ADS1115,
    #               SPI0 = GPIO 11 (CLK) / 10 (DIN) / 8 (CE0 = CS) voor de dotmatrix.
    # Zet I2C en SPI aan met: sudo raspi-config -> Interface Options.
    PI_I2C_BUS = 1
    PI_SPI_BUS = 0                    # /dev/spidev0.0
    PI_SPI_CS = 0
    PIN_BUZZER = 18                   # passieve buzzer
    PIN_KEYPAD_RIJEN = (5, 6, 13, 19) # R1-R4
    PIN_KEYPAD_KOLOMMEN = (26, 16, 20)  # C1-C3
    PI_POTS_KANALEN = (0, 1, 2)       # puzzel 1: potmeters R, G, B op ADS1115 A0, A1, A2 (de Pi heeft geen ADC)
    PIN_REF_LED = (17, 27, 22)        # referentie-led R, G, B (puzzel 1 en 3)
    PIN_SPELER_LED = (23, 24, 25)     # speler-led R, G, B (puzzel 1)
    PIN_STATUS = 4                    # status-led (puzzel 1)
    PIN_KNOP = 21                     # drukknop naar 3V3 met externe pull-down 10k (puzzel 2)
    ADS_VCC = 3.3                     # voedingsspanning van de potmeters en het meetnetwerk (V)

# ---------- LCD 16x2 ----------
LCD_ADRES = 0x27

# ---------- Dotmatrix (4 gekoppelde MAX7219-modules van 8x8, eenkleurig) ----------
MATRIX_MODULES = 4
MATRIX_HELDERHEID = 3         # 0 (zacht) tot 15 (fel)
MATRIX_TEST = True            # toont bij het opstarten een testpatroon om de oriëntatie te controleren
# Oriëntatie (alleen aanpassen als het testpatroon gespiegeld of omgekeerd staat):
MATRIX_MODULE0_RECHTS = True  # eerste module in de ketting (bij DIN) staat rechts in beeld
MATRIX_BIT_LSB_LINKS = False  # False = meest linkse kolom van een module is bit 7
MATRIX_SPIEGEL_Y = False      # True = boven en onder omwisselen

# ---------- Puzzel 1: RGB-kleurmatch ----------
P1_RONDES = 3             # aantal rondes
P1_TOL = 10               # marge per kanaal in % (±10%)
P1_HOUD_MS = 1000         # zo lang moet de kleur stabiel kloppen (ms)
P1_FEEDBACK = True        # warm/koud-led; False = moeilijkere versie
P1_MIN_HELDERHEID = 60    # minstens één kanaal van de doelkleur is zo fel (in %)
P1_METINGEN = 8 if MICROPYTHON else 3   # metingen per potmeter (gemiddelde); de ADS1115 op de Pi is trager

# ---------- Puzzel 2: dotmatrix timing ----------
P2_AANTAL_SUCCES = 5      # zo vaak na elkaar raken om te winnen
P2_KANSEN = 3             # levens per ronde: een gemiste doorgang of foute druk kost er één
P2_KANS_PAUZE_MS = 400    # na het verliezen van een leven kost een foute druk geen tweede leven
P2_STAP_START_MS = 80     # tijd per stap van de bewegende led bij de eerste poging
P2_STAP_VERSNEL_MS = 15   # zoveel ms sneller na elke geslaagde poging
P2_STAP_MIN_MS = 25       # snelste stap
P2_ZONE_START = 5         # aantal leds in de zone bij de eerste poging
P2_ZONE_MIN = 1           # kleinste zone
P2_ZONE_KRIMP = 1         # zone wordt zoveel leds kleiner na elke geslaagde poging
P2_ZONE_MIN_KOL = 4       # eerste kolom waar de rechthoek (inclusief rand) mag staan: kolom 0-3 blijft vrij
P2_ZONE_HOOGTE = 3        # hoogte van de holle rechthoek in pixels, inclusief rand (minimaal 3)
P2_UITLEG_MS = 1500       # duur van elk uitlegscherm
P2_HOUD_MAX_MS = 1000     # knop langer ingehouden = valsspelen: telt als mislukt, puzzel herstart

# ---------- Puzzel 3: weerstand bepalen ----------
P3_SIMULATIE = None       # True = toetsen vervangen het netwerk; False = echte meting met ADS1115
                          # None = automatisch: echte meting op de Pi, toetsen in Wokwi en in de Windows-simulatie
P3_CODE = "4721"          # code voor het keypad van de volgende box
P3_TOL = 5                # tolerantie in % (3 tot 5 aanbevolen)
P3_HOUD_MS = 2000         # zo lang moet de waarde stabiel kloppen (ms)
P3_RREF = 1000            # referentieweerstand van de spanningsdeler (ohm)
P3_WEERSTANDEN = (100, 220, 330, 330, 470, 470, 680, 1000)   # de set van de spelers (ohm)
P3_DOEL_MIN = 60          # kleinste doelwaarde (ohm)
P3_DOEL_MAX = 1500        # grootste doelwaarde (ohm)
P3_ADS_ADRES = 0x48       # I2C-adres van de ADS1115 (echte meting, en de potmeters op de Pi)
if MICROPYTHON:
    P3_KANAAL_A = 0           # ADS1115-kanaal op punt A
    P3_KANAAL_REF = 1         # ADS1115-kanaal op 3V3 (maakt de meting onafhankelijk van de voeding)
else:
    P3_KANAAL_A = 3           # A0-A2 zijn de potmeters, dus punt A op A3
    P3_KANAAL_REF = None      # geen kanaal vrij: gebruik ADS_VCC als voedingsspanning
P3_UITLEG_MS = 1750       # duur van elk uitlegscherm

# ---------- Kleuren van de RGB-leds (in %) ----------
UIT = (0, 0, 0)
ROOD = (100, 0, 0)
ORANJE = (100, 35, 0)
GROEN = (0, 100, 0)

# ---------- Geluid: (frequentie in Hz, duur in ms) ----------
VOLUME_ZACHT = 20000
VOLUME_HARD = 32768
GELUID_CODE_OK = [(1047, 80)]
GELUID_FOUT = [(220, 300)]                   # foute code, puzzel 2 mislukt
GELUID_MODUS = [(784, 100), (1047, 100)]
GELUID_RONDE = (659, 784)                    # puzzel 1: toon na ronde 1, 2, ... (stijgt)
GELUID_RAAK = [(784, 120), (1047, 160)]      # puzzel 2: raak
GELUID_JUIST = [(784, 120), (1047, 200)]     # puzzel 3: cijfer onthuld
GELUID_KANS_KWIJT = (330, 120)               # puzzel 2: korte lage piep
GELUID_INGEHOUDEN = [(294, 120), (294, 120), (587, 240), (440, 240), (415, 120), (392, 240), (349, 240), (294, 120), (349, 120), (392, 120)]   # puzzel 2: knop ingehouden (aflopend "game over")
TOETS_FEEDBACK = True                        # korte klik bij elke toetsdruk op het keypad
GELUID_TOETS = (784, 20)                     # klik: frequentie in Hz, duur in ms (lager = minder schel)
VOLUME_TOETS = 4000                          # volume van de klik (0..32768), stiller dan VOLUME_ZACHT
GELUID_TOETS_FOUT = [(330, 90)]              # toets past niet (bv. cijfer zonder * ervoor)
GELUID_OPGELOST = [(523, 150), (659, 150), (784, 150), (1047, 400)]
GELUID_EINDE = [(523, 150), (659, 150), (784, 150), (1047, 150), (1319, 500)]

# Afgeleid uit de instellingen hierboven (niet aanpassen)
KOLS = 8 * MATRIX_MODULES     # breedte van de matrix in pixels
RIJEN = 8                     # hoogte van de matrix in pixels