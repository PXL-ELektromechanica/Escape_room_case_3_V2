"""Sparkplug B node voor de Raspberry Pi: MQTT-verbinding, births, commando's en data (alles als JSON).

Gebaseerd op de Sparkplug B-demo (paho-mqtt + Eclipse Tahu in ./core/). In plaats van
GPIO-ingangen en -uitgangen stuurt deze node de spelmetrics van de escape room box.
Gebruik hem via communicatie.py; de topics staan daar uitgelegd.
"""
import json
import threading
import time
import uuid

import paho.mqtt.client as mqtt
from google.protobuf.json_format import MessageToJson, Parse, ParseError

import config  # zet ook ./core/ op het zoekpad
import sparkplug_b as sparkplug
import sparkplug_b_pb2
from sparkplug_b import addMetric, MetricDataType
from system_info import get_system_info

COMMANDO_METRICS = {"Commando/Start": "start", "Commando/Reset": "reset"}


def payload_to_json(payload):
    return MessageToJson(payload)


def _nu_ms():
    return int(round(time.time() * 1000))


class SparkplugNode:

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

    # --------------------------------------------------------
    # Topics en publiceren
    # --------------------------------------------------------

    @staticmethod
    def _topic(message_type, device=False, node=None):
        topic = "spBv1.0/" + config.GROUP_ID + "/" + message_type + "/" + (node or config.NODE_NAME)
        if device:
            topic += "/" + config.DEVICE_NAME
        return topic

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

    # --------------------------------------------------------
    # MQTT callbacks
    # --------------------------------------------------------

    def _on_connect(self, client, userdata, flags, rc):
        print("MQTT: connected with result code " + str(rc))
        if rc != 0:
            return

        # Subscriben in on_connect: bij een reconnect worden ze automatisch hernieuwd
        client.subscribe(self._topic("NCMD") + "/#")
        client.subscribe(self._topic("DCMD") + "/#")
        # De andere boxen in dezelfde groep
        groep = "spBv1.0/" + config.GROUP_ID + "/"
        client.subscribe(groep + "DBIRTH/+/" + config.DEVICE_NAME)
        client.subscribe(groep + "DDATA/+/" + config.DEVICE_NAME)
        client.subscribe(groep + "NDEATH/+")

        # Bij (her)verbinden altijd opnieuw de births publiceren
        self.publish_births()
        self.connected.set()

    def _on_disconnect(self, client, userdata, rc):
        self.connected.clear()
        if rc != 0:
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
        # Inkomend bericht is JSON; omzetten naar een Payload-object
        inbound = sparkplug_b_pb2.Payload()
        try:
            Parse(msg.payload.decode("utf-8"), inbound, ignore_unknown_fields=True)
        except UnicodeDecodeError:
            print("MQTT: geen JSON op " + msg.topic + " (binaire protobuf?), genegeerd")
            return
        except ParseError as e:
            print("Ongeldige JSON payload op " + msg.topic + ": " + str(e))
            return

        if tokens[2] == "DCMD":
            self._handle_device_command(inbound)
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

    # --------------------------------------------------------
    # Commando's
    # --------------------------------------------------------

    def _handle_device_command(self, inbound):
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

            self._publish(self._topic("NBIRTH"), payload)

            # ---------------- DBIRTH ----------------
            payload = sparkplug.getDeviceBirthPayload()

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
