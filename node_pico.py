# =====================================================================
#  ESCAPE ROOM BOX - SPARKPLUG B NODE VOOR DE PICO W (alleen Wokwi-simulatie)
#  Zelfde topics en JSON-payloads als node.py op de Raspberry Pi, maar met umqtt:
#  protobuf en paho bestaan niet in MicroPython. Gebruik hem via communicatie.py.
# =====================================================================
import json
import time
from instellingen import *

try:
    import network
    from umqtt.simple import MQTTClient
except ImportError:          # gewone Pico zonder WiFi
    network = None
    MQTTClient = None

BOOLEAN = 11                 # Sparkplug B MetricDataType
STRING = 12
INT64 = 4
COMMANDO_METRICS = {"Commando/Start": "start", "Commando/Reset": "reset"}


def _nu_ms():
    """Tijd in ms sinds 1970 (MicroPython-poorten met epoch 2000 corrigeren)."""
    t = time.time()
    if time.gmtime(0)[0] == 2000:
        t += 946684800
    return t * 1000


def _metric(naam, soort, waarde, nu):
    m = {"name": naam, "timestamp": str(nu), "datatype": soort}
    if soort == BOOLEAN:
        m["booleanValue"] = bool(waarde)
    elif soort == INT64:
        m["longValue"] = str(waarde)
    else:
        m["stringValue"] = str(waarde)
    return m


def _topic(soort, device=False, node=BOX_ID):
    t = "spBv1.0/%s/%s/%s" % (SPB_GROEP, soort, node)
    return t + "/" + SPB_DEVICE if device else t


class SparkplugNode:

    def __init__(self, toestand, op_commando, op_andere_box):
        self.toestand = toestand
        self.op_commando = op_commando
        self.op_andere_box = op_andere_box
        self._client = None
        self._wlan = None
        self._seq = 0
        self._bdseq = 0
        self._laatste_poging = None
        self._laatste_check = 0
        self._laatste_ping = 0

    # ---------- verbinden ----------
    def _verbind_wifi(self):
        if self._wlan is None:
            self._wlan = network.WLAN(network.STA_IF)
            self._wlan.active(True)
        if self._wlan.isconnected():
            return True
        print("WiFi: verbinden met", WIFI_SSID)
        self._wlan.connect(WIFI_SSID, WIFI_WACHTWOORD)
        start = time.ticks_ms()
        while not self._wlan.isconnected():
            if time.ticks_diff(time.ticks_ms(), start) >= WIFI_TIMEOUT_MS:
                print("WiFi: geen verbinding")
                return False
            time.sleep_ms(200)
        try:                                  # klok gelijkzetten voor de Sparkplug-timestamps
            import ntptime
            ntptime.settime()
        except Exception:
            pass
        return True

    def start(self):
        if MQTTClient is None:
            print("MQTT: dit bord heeft geen WiFi (Pico W nodig)")
            return False
        self._laatste_poging = time.ticks_ms()
        try:
            if not self._verbind_wifi():
                return False
            ssl = False
            if MQTT_TLS:
                import ssl as _ssl
                ssl = _ssl.SSLContext(_ssl.PROTOCOL_TLS_CLIENT)
                ssl.verify_mode = _ssl.CERT_NONE
            client = MQTTClient("%s-%s" % (SPB_GROEP, BOX_ID), MQTT_BROKER, port=MQTT_POORT,
                                user=MQTT_GEBRUIKER or None, password=MQTT_WACHTWOORD or None,
                                keepalive=MQTT_KEEPALIVE, ssl=ssl)
            nu = _nu_ms()
            dood = {"timestamp": str(nu), "metrics": [_metric("bdSeq", INT64, self._bdseq, nu)]}
            client.set_last_will(_topic("NDEATH"), json.dumps(dood))
            client.set_callback(self._ontvangen)
            client.connect()
            groep = "spBv1.0/%s/" % SPB_GROEP
            for t in (_topic("NCMD") + "/#", _topic("DCMD") + "/#",
                      groep + "DBIRTH/+/" + SPB_DEVICE, groep + "DDATA/+/" + SPB_DEVICE,
                      groep + "NDEATH/+"):
                client.subscribe(t)
            self._client = client
            self._laatste_ping = time.ticks_ms()
            print("MQTT: verbonden met", MQTT_BROKER, "als", BOX_ID)
            self.publish_births()
            return True
        except Exception as e:
            print("MQTT: verbinden mislukt:", e)
            self._client = None
            return False

    def stop(self):
        if self._client is not None:
            nu = _nu_ms()
            self._stuur(_topic("NDEATH"), {"timestamp": str(nu),
                                          "metrics": [_metric("bdSeq", INT64, self._bdseq, nu)]},
                       seq=False)
            try:
                self._client.disconnect()
            except Exception:
                pass
            self._client = None

    def verbonden(self):
        return self._client is not None

    def _verbroken(self, fout):
        print("MQTT: verbinding verbroken:", fout)
        self._client = None
        self._laatste_poging = time.ticks_ms()
        self._bdseq = (self._bdseq + 1) % 256

    # ---------- publiceren ----------
    def _stuur(self, topic, payload, seq=True):
        if self._client is None:
            return
        if seq:
            payload["seq"] = str(self._seq)
            self._seq = (self._seq + 1) % 256
        try:
            self._client.publish(topic, json.dumps(payload))
        except Exception as e:
            self._verbroken(e)

    def publish_births(self):
        print("MQTT: publishing birth")
        nu = _nu_ms()
        self._seq = 0
        metrics = [_metric("bdSeq", INT64, self._bdseq, nu),
                   _metric("Node Control/Next Server", BOOLEAN, False, nu),
                   _metric("Node Control/Rebirth", BOOLEAN, False, nu),
                   _metric("Node Control/Reboot", BOOLEAN, False, nu),
                   _metric("Parameters/sw_version", STRING, "MicroPython", nu),
                   _metric("Parameters/hw_version", STRING, "Pico W (Wokwi)", nu)]
        self._stuur(_topic("NBIRTH"), {"timestamp": str(nu), "metrics": metrics})

        metrics = [_metric(n, STRING, w, nu) for n, w in self.toestand().items()]
        metrics += [_metric(n, BOOLEAN, False, nu) for n in COMMANDO_METRICS]
        metrics.append(_metric("Commando", STRING, "", nu))
        self._stuur(_topic("DBIRTH", True), {"timestamp": str(nu), "metrics": metrics})

    def stuur_commando(self, box, commando_metric):
        """Stuur een DCMD naar een andere box, met "Afzender" = deze box (zie node.py)."""
        if self._client is None:
            return False
        nu = _nu_ms()
        metrics = [_metric(commando_metric, BOOLEAN, True, nu), _metric("Afzender", STRING, BOX_ID, nu)]
        self._stuur(_topic("DCMD", True, node=box), {"timestamp": str(nu), "metrics": metrics}, seq=False)
        return True

    def publiceer(self, waarden):
        nu = _nu_ms()
        metrics = [_metric(n, STRING, w, nu) for n, w in waarden.items()]
        self._stuur(_topic("DDATA", True), {"timestamp": str(nu), "metrics": metrics})

    # ---------- ontvangen ----------
    def _ontvangen(self, topic, bericht):
        """Wordt opgeroepen door de MQTT-client voor elk binnenkomend bericht."""
        delen = topic.decode().split("/")
        if len(delen) < 4:
            return
        soort, box = delen[2], delen[3]
        if soort == "NDEATH" and box != BOX_ID:
            self.op_andere_box(box, "offline")
            return
        try:
            data = json.loads(bericht)
        except ValueError:
            print("MQTT: ongeldige JSON op", topic)
            return
        afzender = ""                         # andere boxen zetten hun naam in "Afzender"
        for m in data.get("metrics", []):
            if m.get("name") == "Afzender":
                afzender = str(m.get("stringValue", "")).strip()
        for m in data.get("metrics", []):
            naam = m.get("name")
            if box != BOX_ID:
                if naam == "Status" and "stringValue" in m:
                    self.op_andere_box(box, m["stringValue"])
            elif soort == "DCMD":
                print("MQTT: tag", naam)
                if naam in COMMANDO_METRICS and m.get("booleanValue"):
                    self.op_commando(COMMANDO_METRICS[naam], afzender)
                elif naam == "Commando":
                    commando = str(m.get("stringValue", "")).strip().lower()
                    if commando == "status":
                        self.publish_births()
                    else:
                        self.op_commando(commando, afzender)
            elif soort == "NCMD" and m.get("booleanValue") and naam in (
                    "Node Control/Rebirth", "Node Control/Next Server", "Node Control/Reboot"):
                self.publish_births()

    # ---------- bijhouden ----------
    def bijhouden(self, herverbinden=False):
        nu = time.ticks_ms()
        if self._client is None:
            if herverbinden and self._laatste_poging is not None and \
                    time.ticks_diff(nu, self._laatste_poging) >= MQTT_HERVERBIND_MS:
                self.start()
            return
        if time.ticks_diff(nu, self._laatste_check) < 50:
            return
        self._laatste_check = nu
        try:
            self._client.check_msg()
            if MQTT_KEEPALIVE and time.ticks_diff(nu, self._laatste_ping) >= MQTT_KEEPALIVE * 500:
                self._client.ping()
                self._laatste_ping = nu
        except Exception as e:
            self._verbroken(e)
