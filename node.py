<<<<<<< HEAD
"""Sparkplug B node voor de escape room box: MQTT-verbinding, births, commando's en data (JSON).

Naar de broker:
    Stand           Int32   1 = box actief (spel bezig), 0 = INACTIEF
    Modus           String  "LOKAAL" (start met keypadcode) of "PLC" (start via de broker)
    Opgelost        Boolean True = eindcode juist (de PLC activeert dan de volgende box)
    Commands/...    Boolean staan altijd op False (bevestiging na een commando)
Van de PLC (DCMD, booleanValue = true):
    Commands/Activeer -> vorige box is opgelost, deze box activeren (alleen in PLC-modus)
    Commands/Start  -> box activeren (alleen in PLC-modus)
    Commands/Reset  -> terug naar INACTIEF
    Commands/Hint   -> volgende hint van de huidige puzzel op het LCD
De box praat nooit rechtstreeks met een andere box: alles loopt via de PLC.
Alle tijdstempels zijn UTC epoch in milliseconden.
"""
import threading
import time
from threading import Lock
=======
"""Sparkplug B node voor de Raspberry Pi: MQTT-verbinding, births, commando's en data (alles als JSON).

Gebaseerd op de Sparkplug B-demo (paho-mqtt + Eclipse Tahu in ./core/). In plaats van
GPIO-ingangen en -uitgangen stuurt deze node de spelmetrics van de escape room box.
Gebruik hem via communicatie.py; de topics staan daar uitgelegd.
"""
import json
import threading
import time
import uuid
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

import paho.mqtt.client as mqtt
from google.protobuf.json_format import MessageToJson, Parse, ParseError

import config  # zet ook ./core/ op het zoekpad
import sparkplug_b as sparkplug
import sparkplug_b_pb2
from sparkplug_b import addMetric, MetricDataType
from system_info import get_system_info

<<<<<<< HEAD
=======
COMMANDO_METRICS = {"Commando/Start": "start", "Commando/Reset": "reset"}

>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

def payload_to_json(payload):
    return MessageToJson(payload)


<<<<<<< HEAD
def now_ms():
    """UTC epoch-tijd in milliseconden."""
    return int(time.time() * 1000)


def add(payload, name, datatype, value):
    # Tijdstempel altijd expliciet meegeven: de standaardwaarde in sparkplug_b.addMetric
    # wordt maar één keer berekend (bij het importeren) en zou dus altijd hetzelfde zijn.
    addMetric(payload, name, None, datatype, value, now_ms())
=======
def _nu_ms():
    return int(round(time.time() * 1000))
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b


class SparkplugNode:

<<<<<<< HEAD
    COMMANDS = (config.METRIC_ACTIVEER, config.METRIC_START, config.METRIC_RESET, config.METRIC_HINT)

    def __init__(self, get_stand, get_mode, on_command, on_status=print, offline=False,
                 get_opgelost=lambda: False):
        """
        get_stand   functie die de huidige Stand (0/1) teruggeeft
        get_mode    functie die de modus ("LOKAAL"/"PLC") teruggeeft
        get_opgelost functie die teruggeeft of de box opgelost is (True/False)
        on_command  functie die de naam van een ontvangen commando krijgt (bv. "Commands/Reset")
        on_status   functie die een korte statustekst krijgt (voor het venster)
        offline     True = geen broker, berichten alleen in de console tonen
        """
        self.get_stand = get_stand
        self.get_mode = get_mode
        self.get_opgelost = get_opgelost
        self.on_command = on_command
        self.on_status = on_status
        self.offline = offline
        self.lock = Lock()
        self.connected = threading.Event()
        self.client = None

        # Altijd eerst de death payload maken (verhoogt bdSeq), daarna pas births
        death_payload = sparkplug.getNodeDeathPayload()
        self.death_json = payload_to_json(death_payload)
        if offline:
            return

        config.check_mqtt_settings()
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        self.client.tls_set()

        # WILL: wordt door de broker verstuurd als de box wegvalt (na 1,5 x keepalive)
        self.client.will_set(self._topic("NDEATH"), self.death_json, 0, False)
=======
    def __init__(self, toestand, op_commando, op_andere_box):
        """toestand():                 dict metric-naam -> tekst met de huidige spelwaarden (voor DBIRTH)
        op_commando(naam, afzender):   "start" of "reset" ontvangen via DCMD; afzender = waarde van
                                       de metric "Afzender" ("" als die ontbreekt, bv. bij de PLC)
        op_andere_box(box, status):    status van een andere box in de groep"""
        self.toestand = toestand
        self.op_commando = op_commando
        self.op_andere_box = op_andere_box

        self.lock = threading.Lock()
        self.connected = threading.Event()

        # Unieke client-id: op een publieke broker gooit een dubbele id de andere eruit
        client_id = "%s-%s-%s" % (config.GROUP_ID, config.NODE_NAME, uuid.uuid4().hex[:6])
        self.client = mqtt.Client(client_id=client_id)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        if config.MQTT_USERNAME:
            self.client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        if config.MQTT_TLS:
            self.client.tls_set()

        # Altijd de NDEATH aanvragen voor de NBIRTH (bdSeq), zie core/sparkplug_b.py
        self.death_payload = sparkplug.getNodeDeathPayload()
        self.client.will_set(self._topic("NDEATH"), payload_to_json(self.death_payload), 0, False)
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

    # --------------------------------------------------------
    # Topics en publiceren
    # --------------------------------------------------------

    @staticmethod
<<<<<<< HEAD
    def _topic(message_type, device=False):
        topic = "spBv1.0/" + config.GROUP_ID + "/" + message_type + "/" + config.NODE_NAME
=======
    def _topic(message_type, device=False, node=None):
        topic = "spBv1.0/" + config.GROUP_ID + "/" + message_type + "/" + (node or config.NODE_NAME)
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
        if device:
            topic += "/" + config.DEVICE_NAME
        return topic

<<<<<<< HEAD
    def _publish(self, topic, payload, qos=0):
        text = payload_to_json(payload)
        if self.offline:
            print("[OFFLINE] " + topic + "\n" + text)
            return
        self.client.publish(topic, text, qos, False)

    # --------------------------------------------------------
    # Start / stop
    # --------------------------------------------------------

    def start(self, timeout=10):
        if self.offline:
            self.on_status("offline (console)")
            self.publish_births()
            return

        self.on_status("verbinden met " + config.MQTT_HOST + "...")
        try:
            self.client.connect(config.MQTT_HOST, config.MQTT_PORT, config.MQTT_KEEPALIVE)
        except Exception as e:
            self.on_status("FOUT: " + str(e))
            print("Verbinden mislukt:", e)
            return
        self.client.loop_start()

        if not self.connected.wait(timeout=timeout):
            self.on_status("geen verbinding (host/poort/login?)")
            print("Geen verbinding binnen", timeout, "seconden, controleer host/poort/login")

    def stop(self):
        """Netjes afmelden. Bij een nette afmelding stuurt de broker de WILL niet,
        dus sturen we de NDEATH zelf (zoals Sparkplug B het voorschrijft)."""
        if self.offline:
            print("[OFFLINE] " + self._topic("NDEATH") + "\n" + self.death_json)
            return
        if self.client is None:
            return
        if self.connected.is_set():
            info = self.client.publish(self._topic("NDEATH"), self.death_json, 1, False)
            try:
                info.wait_for_publish(timeout=2)
            except (RuntimeError, ValueError):
                pass
        self.client.disconnect()
        self.client.loop_stop()
=======
    def _publish(self, topic, payload):
        self.client.publish(topic, payload_to_json(payload), 0, False)

    # --------------------------------------------------------
    # Start / stop (zelfde functies als node_pico.py)
    # --------------------------------------------------------

    def start(self, timeout=10):
        """Verbinden in de achtergrond; paho blijft zelf opnieuw proberen als het mislukt."""
        if not self.client.is_connected() and not getattr(self, "_gestart", False):
            print("MQTT: verbinden met", config.MQTT_HOST, "poort", config.MQTT_PORT)
            self.client.connect_async(config.MQTT_HOST, config.MQTT_PORT, config.MQTT_KEEPALIVE)
            self.client.loop_start()
            self._gestart = True
        if not self.connected.wait(timeout=timeout):
            print("MQTT: geen verbinding binnen", timeout, "seconden, controleer host/poort/login")
            return False
        return True

    def stop(self):
        if self.connected.is_set():
            # Netjes afmelden: bij een gewone disconnect stuurt de broker de last will niet
            self.client.publish(self._topic("NDEATH"), payload_to_json(self.death_payload), 0, False)
        self.client.loop_stop()
        self.client.disconnect()

    def verbonden(self):
        return self.connected.is_set()

    def bijhouden(self, herverbinden=False):
        """Niets te doen: paho verwerkt berichten en herverbindt in zijn eigen thread."""
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

    # --------------------------------------------------------
    # MQTT callbacks
    # --------------------------------------------------------

    def _on_connect(self, client, userdata, flags, rc):
<<<<<<< HEAD
        print("Connected with result code " + str(rc))
        if rc != 0:
            self.on_status("geweigerd (code %d)" % rc)
=======
        print("MQTT: connected with result code " + str(rc))
        if rc != 0:
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
            return

        # Subscriben in on_connect: bij een reconnect worden ze automatisch hernieuwd
        client.subscribe(self._topic("NCMD") + "/#")
        client.subscribe(self._topic("DCMD") + "/#")
<<<<<<< HEAD
=======
        # De andere boxen in dezelfde groep
        groep = "spBv1.0/" + config.GROUP_ID + "/"
        client.subscribe(groep + "DBIRTH/+/" + config.DEVICE_NAME)
        client.subscribe(groep + "DDATA/+/" + config.DEVICE_NAME)
        client.subscribe(groep + "NDEATH/+")
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

        # Bij (her)verbinden altijd opnieuw de births publiceren
        self.publish_births()
        self.connected.set()
<<<<<<< HEAD
        self.on_status("verbonden met " + config.MQTT_HOST)
=======
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

    def _on_disconnect(self, client, userdata, rc):
        self.connected.clear()
        if rc != 0:
<<<<<<< HEAD
            self.on_status("verbinding verbroken, opnieuw proberen...")

    def _on_message(self, client, userdata, msg):
        print("Message arrived: " + msg.topic)
        tokens = msg.topic.split("/")

        if (
            len(tokens) < 4
            or tokens[0] != "spBv1.0"
            or tokens[1] != config.GROUP_ID
            or tokens[3] != config.NODE_NAME
        ):
            print("Unknown command...")
            return

=======
            print("MQTT: verbinding verbroken (" + str(rc) + "), paho probeert opnieuw")

    def _on_message(self, client, userdata, msg):
        tokens = msg.topic.split("/")
        if len(tokens) < 4 or tokens[0] != "spBv1.0" or tokens[1] != config.GROUP_ID:
            return

        if tokens[3] != config.NODE_NAME:
            self._andere_box(tokens[2], tokens[3], msg.payload)
            return

        if tokens[2] not in ("DCMD", "NCMD"):
            return                      # onze eigen births en data

        print("MQTT: commando op " + msg.topic)
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
        # Inkomend bericht is JSON; omzetten naar een Payload-object
        inbound = sparkplug_b_pb2.Payload()
        try:
            Parse(msg.payload.decode("utf-8"), inbound, ignore_unknown_fields=True)
<<<<<<< HEAD
        except (ParseError, UnicodeDecodeError) as e:
=======
        except UnicodeDecodeError:
            print("MQTT: geen JSON op " + msg.topic + " (binaire protobuf?), genegeerd")
            return
        except ParseError as e:
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
            print("Ongeldige JSON payload op " + msg.topic + ": " + str(e))
            return

        if tokens[2] == "DCMD":
            self._handle_device_command(inbound)
<<<<<<< HEAD
        elif tokens[2] == "NCMD":
            self._handle_node_command(inbound)
        else:
            print("Unknown command...")
=======
        else:
            self._handle_node_command(inbound)

    def _andere_box(self, soort, box, data):
        """Status van een andere box bijhouden uit zijn DBIRTH/DDATA/NDEATH."""
        if soort == "NDEATH":
            self.op_andere_box(box, "offline")
            return
        try:
            bericht = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return
        for metric in bericht.get("metrics", []):
            if metric.get("name") == "Status" and "stringValue" in metric:
                self.op_andere_box(box, metric["stringValue"])
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

    # --------------------------------------------------------
    # Commando's
    # --------------------------------------------------------

    def _handle_device_command(self, inbound):
<<<<<<< HEAD
        for metric in inbound.metrics:
            print("DCMD: " + metric.name + " = " + str(metric.boolean_value))
            if metric.name in self.COMMANDS and metric.boolean_value:
                self.on_command(metric.name)
                # Bevestigen: het commando staat weer op False
                with self.lock:
                    payload = sparkplug.getDdataPayload()
                    add(payload, metric.name, MetricDataType.Boolean, False)
                    self._publish(self._topic("DDATA", device=True), payload)

    def _handle_node_command(self, inbound):
        for metric in inbound.metrics:
            print("Node command: " + metric.name + " = " + str(metric.boolean_value))
=======
        # Wie stuurt het commando? Een andere box zet zijn naam in de metric "Afzender".
        afzender = ""
        for metric in inbound.metrics:
            if metric.name == "Afzender":
                afzender = metric.string_value.strip()
        for metric in inbound.metrics:
            print("MQTT: tag " + metric.name + (" (afzender: %s)" % (afzender or "-")))
            if metric.name in COMMANDO_METRICS and metric.boolean_value:
                self.op_commando(COMMANDO_METRICS[metric.name], afzender)
            elif metric.name == "Commando":
                commando = metric.string_value.strip().lower()
                if commando == "status":
                    self.publish_births()
                else:
                    self.op_commando(commando, afzender)

    def _handle_node_command(self, inbound):
        for metric in inbound.metrics:
            print("MQTT: node command " + metric.name + " = " + str(metric.boolean_value))
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

            # Alleen reageren op True (een host zet de metric op True om te triggeren)
            if not metric.boolean_value:
                continue

            if metric.name in (
                "Node Control/Rebirth",
                "Node Control/Next Server",
                "Node Control/Reboot",
            ):
                self.publish_births()

    # --------------------------------------------------------
    # Births en data
    # --------------------------------------------------------

    def publish_births(self):
<<<<<<< HEAD
        print("Publishing Birth")
        with self.lock:
            # ---------------- NBIRTH ----------------
            payload = sparkplug.getNodeBirthPayload()

            add(payload, "Node Control/Next Server", MetricDataType.Boolean, False)
            add(payload, "Node Control/Rebirth", MetricDataType.Boolean, False)
            add(payload, "Node Control/Reboot", MetricDataType.Boolean, False)

            info = get_system_info()
            add(payload, "Parameters/sw_version", MetricDataType.String, info["sw"])
            add(payload, "Parameters/hw_version", MetricDataType.String, info["hw"])
            add(payload, "Parameters/hw_revision", MetricDataType.String, info["rev"])
            add(payload, "Parameters/hw_serial", MetricDataType.String, info["serial"])
=======
        with self.lock:
            print("MQTT: publishing birth")
            nu = _nu_ms()

            # ---------------- NBIRTH ----------------
            payload = sparkplug.getNodeBirthPayload()

            addMetric(payload, "Node Control/Next Server", None, MetricDataType.Boolean, False, nu)
            addMetric(payload, "Node Control/Rebirth", None, MetricDataType.Boolean, False, nu)
            addMetric(payload, "Node Control/Reboot", None, MetricDataType.Boolean, False, nu)

            info = get_system_info()
            addMetric(payload, "Parameters/sw_version", None, MetricDataType.String, info["sw"], nu)
            addMetric(payload, "Parameters/hw_version", None, MetricDataType.String, info["hw"], nu)
            addMetric(payload, "Parameters/hw_revision", None, MetricDataType.String, info["rev"], nu)
            addMetric(payload, "Parameters/hw_serial", None, MetricDataType.String, info["serial"], nu)
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b

            self._publish(self._topic("NBIRTH"), payload)

            # ---------------- DBIRTH ----------------
            payload = sparkplug.getDeviceBirthPayload()
<<<<<<< HEAD
            add(payload, config.METRIC_STAND, MetricDataType.Int32, self.get_stand())
            add(payload, config.METRIC_MODE, MetricDataType.String, self.get_mode())
            add(payload, config.METRIC_OPGELOST, MetricDataType.Boolean, self.get_opgelost())
            for name in self.COMMANDS:
                add(payload, name, MetricDataType.Boolean, False)
            self._publish(self._topic("DBIRTH", device=True), payload)

    def publish_data(self, name, datatype, value, qos=0):
        """Stuur één metric als DDATA, bv. publish_data("Stand", MetricDataType.Int32, 1).

        Nieuwe metrics zet je best ook in publish_births() (DBIRTH), zodat een
        dashboard ze kent vanaf de start.
        """
        if not self.offline and not self.connected.is_set():
            return                      # komt mee in de births na het (her)verbinden
        with self.lock:
            payload = sparkplug.getDdataPayload()
            add(payload, name, datatype, value)
            self._publish(self._topic("DDATA", device=True), payload, qos)

    def publish_stand(self, value):
        """Stuur de nieuwe Stand (0/1) als DDATA."""
        self.publish_data(config.METRIC_STAND, MetricDataType.Int32, value)

    def publish_opgelost(self, value):
        """Meld aan de PLC of de box opgelost is. De PLC activeert dan de volgende box.

        QoS 1: dit bericht mag niet verloren gaan, anders start de volgende box niet.
        """
        self.publish_data(config.METRIC_OPGELOST, MetricDataType.Boolean, bool(value), qos=1)

    def publish_mode(self, mode):
        """Stuur de nieuwe modus ("LOKAAL"/"PLC") als DDATA."""
        self.publish_data(config.METRIC_MODE, MetricDataType.String, mode)
=======

            for naam, waarde in self.toestand().items():
                addMetric(payload, naam, None, MetricDataType.String, waarde, nu)
            for naam in COMMANDO_METRICS:
                addMetric(payload, naam, None, MetricDataType.Boolean, False, nu)
            addMetric(payload, "Commando", None, MetricDataType.String, "", nu)

            self._publish(self._topic("DBIRTH", device=True), payload)

    def stuur_commando(self, box, commando_metric):
        """Stuur een DCMD naar een andere box, bv. stuur_commando("box3", "Commando/Start").
        Met de metric "Afzender" = deze box, zodat de andere box weet dat het geen PLC is."""
        if not self.connected.is_set():
            return False
        with self.lock:
            nu = _nu_ms()
            payload = sparkplug_b_pb2.Payload()
            payload.timestamp = nu
            addMetric(payload, commando_metric, None, MetricDataType.Boolean, True, nu)
            addMetric(payload, "Afzender", None, MetricDataType.String, config.NODE_NAME, nu)
            self._publish(self._topic("DCMD", device=True, node=box), payload)
        return True

    def publiceer(self, waarden):
        """Stuur een DDATA met String-metrics, bv. {"Status": "puzzel1"}."""
        if not self.connected.is_set():
            return
        with self.lock:
            nu = _nu_ms()
            payload = sparkplug.getDdataPayload()
            for naam, waarde in waarden.items():
                addMetric(payload, naam, None, MetricDataType.String, str(waarde), nu)
            self._publish(self._topic("DDATA", device=True), payload)
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
