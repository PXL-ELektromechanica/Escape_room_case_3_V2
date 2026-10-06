"""Sparkplug B node: MQTT-verbinding, births, commando's en data (alles als JSON)."""
import threading
from threading import Lock

import paho.mqtt.client as mqtt
from google.protobuf.json_format import MessageToJson, Parse, ParseError

import config  # zet ook ./core/ op het zoekpad
import gpio_io
import sparkplug_b as sparkplug
import sparkplug_b_pb2
from sparkplug_b import addMetric, MetricDataType
from system_info import get_system_info


def payload_to_json(payload):
    return MessageToJson(payload)


class SparkplugNode:

    def __init__(self):
        self.lock = Lock()
        self.connected = threading.Event()

        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        self.client.tls_set()

        death_payload = sparkplug.getNodeDeathPayload()
        self.client.will_set(
            self._topic("NDEATH"),
            payload_to_json(death_payload),
            0,
            False,
        )

    # --------------------------------------------------------
    # Topics en publiceren
    # --------------------------------------------------------

    @staticmethod
    def _topic(message_type, device=False):
        topic = "spBv1.0/" + config.GROUP_ID + "/" + message_type + "/" + config.NODE_NAME
        if device:
            topic += "/" + config.DEVICE_NAME
        return topic

    def _publish(self, topic, payload):
        self.client.publish(topic, payload_to_json(payload), 0, False)

    # --------------------------------------------------------
    # Start / stop
    # --------------------------------------------------------

    def start(self, timeout=10):
        self.client.connect(config.MQTT_HOST, config.MQTT_PORT, config.MQTT_KEEPALIVE)
        self.client.loop_start()

        if not self.connected.wait(timeout=timeout):
            print("Geen verbinding binnen", timeout, "seconden, controleer host/poort/login")

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

    # --------------------------------------------------------
    # MQTT callbacks
    # --------------------------------------------------------

    def _on_connect(self, client, userdata, flags, rc):
        print("Connected with result code " + str(rc))
        if rc != 0:
            return

        # Subscriben in on_connect: bij een reconnect worden ze automatisch hernieuwd
        client.subscribe(self._topic("NCMD") + "/#")
        client.subscribe(self._topic("DCMD") + "/#")

        # Bij (her)verbinden altijd opnieuw de births publiceren
        self.publish_births()
        self.connected.set()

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
        outbound = sparkplug.getDdataPayload()

        for metric in inbound.metrics:
            print("Tag Name: " + metric.name)
            pin = config.OUTPUTS.get(metric.name)
            if pin is None:
                continue
            gpio_io.write(pin, metric.boolean_value)
            addMetric(outbound, metric.name, None, MetricDataType.Boolean, gpio_io.read(pin))

        self._publish(self._topic("DDATA", device=True), outbound)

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

        # ---------------- NBIRTH ----------------
        payload = sparkplug.getNodeBirthPayload()

        addMetric(payload, "Node Control/Next Server", None, MetricDataType.Boolean, False)
        addMetric(payload, "Node Control/Rebirth", None, MetricDataType.Boolean, False)
        addMetric(payload, "Node Control/Reboot", None, MetricDataType.Boolean, False)

        info = get_system_info()
        addMetric(payload, "Parameters/sw_version", None, MetricDataType.String, info["sw"])
        addMetric(payload, "Parameters/hw_version", None, MetricDataType.String, info["hw"])
        addMetric(payload, "Parameters/hw_revision", None, MetricDataType.String, info["rev"])
        addMetric(payload, "Parameters/hw_serial", None, MetricDataType.String, info["serial"])

        self._publish(self._topic("NBIRTH"), payload)

        # ---------------- DBIRTH ----------------
        payload = sparkplug.getDeviceBirthPayload()

        for name, pin in config.INPUTS.items():
            addMetric(payload, name, None, MetricDataType.Boolean, gpio_io.read(pin))

        for name, pin in config.OUTPUTS.items():
            addMetric(payload, name, None, MetricDataType.Boolean, gpio_io.read(pin))

        self._publish(self._topic("DBIRTH", device=True), payload)

    def publish_input(self, name, pin):
        """Callback voor gpio_io.watch_inputs: publiceer een gewijzigde ingang."""
        with self.lock:
            payload = sparkplug.getDdataPayload()
            addMetric(payload, name, None, MetricDataType.Boolean, gpio_io.read(pin))
            self._publish(self._topic("DDATA", device=True), payload)