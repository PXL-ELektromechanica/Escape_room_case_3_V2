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

import paho.mqtt.client as mqtt
from google.protobuf.json_format import MessageToJson, Parse, ParseError

import config  # zet ook ./core/ op het zoekpad
import sparkplug_b as sparkplug
import sparkplug_b_pb2
from sparkplug_b import addMetric, MetricDataType
from system_info import get_system_info


def payload_to_json(payload):
    return MessageToJson(payload)


def now_ms():
    """UTC epoch-tijd in milliseconden."""
    return int(time.time() * 1000)


def add(payload, name, datatype, value):
    # Tijdstempel altijd expliciet meegeven: de standaardwaarde in sparkplug_b.addMetric
    # wordt maar één keer berekend (bij het importeren) en zou dus altijd hetzelfde zijn.
    addMetric(payload, name, None, datatype, value, now_ms())


class SparkplugNode:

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

    # --------------------------------------------------------
    # Topics en publiceren
    # --------------------------------------------------------

    @staticmethod
    def _topic(message_type, device=False):
        topic = "spBv1.0/" + config.GROUP_ID + "/" + message_type + "/" + config.NODE_NAME
        if device:
            topic += "/" + config.DEVICE_NAME
        return topic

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

    # --------------------------------------------------------
    # MQTT callbacks
    # --------------------------------------------------------

    def _on_connect(self, client, userdata, flags, rc):
        print("Connected with result code " + str(rc))
        if rc != 0:
            self.on_status("geweigerd (code %d)" % rc)
            return

        # Subscriben in on_connect: bij een reconnect worden ze automatisch hernieuwd
        client.subscribe(self._topic("NCMD") + "/#")
        client.subscribe(self._topic("DCMD") + "/#")

        # Bij (her)verbinden altijd opnieuw de births publiceren
        self.publish_births()
        self.connected.set()
        self.on_status("verbonden met " + config.MQTT_HOST)

    def _on_disconnect(self, client, userdata, rc):
        self.connected.clear()
        if rc != 0:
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

        # Inkomend bericht is JSON; omzetten naar een Payload-object
        inbound = sparkplug_b_pb2.Payload()
        try:
            Parse(msg.payload.decode("utf-8"), inbound, ignore_unknown_fields=True)
        except (ParseError, UnicodeDecodeError) as e:
            print("Ongeldige JSON payload op " + msg.topic + ": " + str(e))
            return

        if tokens[2] == "DCMD":
            self._handle_device_command(inbound)
        elif tokens[2] == "NCMD":
            self._handle_node_command(inbound)
        else:
            print("Unknown command...")

    # --------------------------------------------------------
    # Commando's
    # --------------------------------------------------------

    def _handle_device_command(self, inbound):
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

            self._publish(self._topic("NBIRTH"), payload)

            # ---------------- DBIRTH ----------------
            payload = sparkplug.getDeviceBirthPayload()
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
