#!/usr/bin/python
"""PLC-simulator: doet wat de Beckhoff-PLC moet doen, om te testen zonder echte PLC.

    python plc_sim.py

Gebruikt dezelfde broker als de boxen (MQTT_HOST, MQTT_PORT, ... uit .env).

Wat hij doet (zie AFSPRAKEN_BOXEN.md, deel "Wat de PLC doet"):
  - luistert naar alle boxen:  spBv1.0/SchoolLab/NBIRTH/+      (box online)
                               spBv1.0/SchoolLab/NDEATH/+      (box offline)
                               spBv1.0/SchoolLab/DBIRTH/+/IO   (begintoestand)
                               spBv1.0/SchoolLab/DDATA/+/IO    (Stand, Modus, Opgelost)
  - toont per box: online, Stand, Modus, Opgelost
  - meldt Box n "Opgelost" = true, dan stuurt hij Commands/Activeer naar Box n+1
  - knoppen per box om Start / Activeer / Hint / Reset te sturen (DCMD)

Alle berichten zijn JSON, net als bij de boxen.
"""
import json
import queue
import time
import tkinter as tk
import uuid

import paho.mqtt.client as mqtt

import config

GROUP = config.GROUP_ID
DEVICE = config.DEVICE_NAME
BOXES = ["Box %d" % n for n in range(1, config.AANTAL_BOXEN + 1)]
COMMANDS = (config.METRIC_START, config.METRIC_ACTIVEER, config.METRIC_HINT, config.METRIC_RESET)


def now_ms():
    return int(time.time() * 1000)


def command_payload(name):
    """DCMD-payload met één Boolean-commando op true (zelfde JSON-formaat als de boxen)."""
    t = now_ms()
    return json.dumps({
        "timestamp": t,
        "metrics": [{"name": name, "timestamp": t, "datatype": 11, "booleanValue": True}],
    })


def metric_value(m):
    """Waarde uit een JSON-metric halen, ongeacht het type."""
    for key in ("booleanValue", "intValue", "longValue", "stringValue", "floatValue", "doubleValue"):
        if key in m:
            return m[key]
    return None


class PlcSim:
    def __init__(self):
        self.events = queue.Queue()        # MQTT-thread -> GUI-thread
        self.state = {b: {"Online": False, "Stand": "-", "Modus": "-", "Opgelost": False} for b in BOXES}

        self.root = tk.Tk()
        self.root.title("PLC-simulator (%s)" % GROUP)
        self.auto_var = tk.BooleanVar(value=True)
        self._build()

        config.check_mqtt_settings()
        self.client = mqtt.Client(client_id="plc-sim-" + uuid.uuid4().hex[:8])
        self.client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
        self.client.tls_set()
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = lambda c, u, rc: self.events.put(("status", "verbinding verbroken"))
        self.client.on_message = self._on_message

    # ---------------- GUI ----------------
    def _build(self):
        top = tk.Frame(self.root, padx=8, pady=6)
        top.pack(fill="x")
        self.status_lbl = tk.Label(top, text="MQTT: verbinden...", anchor="w")
        self.status_lbl.pack(side="left")
        tk.Checkbutton(top, text="Opgelost automatisch doorsturen naar de volgende box",
                       variable=self.auto_var).pack(side="right")

        grid = tk.Frame(self.root, padx=8)
        grid.pack(fill="x")
        for col, head in enumerate(["Box", "Online", "Stand", "Modus", "Opgelost", "Commando's"]):
            tk.Label(grid, text=head, font=("Segoe UI", 9, "bold")).grid(row=0, column=col, padx=6, sticky="w")
        self.cells = {}
        for row, box in enumerate(BOXES, start=1):
            tk.Label(grid, text=box).grid(row=row, column=0, padx=6, sticky="w")
            for col, key in enumerate(["Online", "Stand", "Modus", "Opgelost"], start=1):
                lbl = tk.Label(grid, width=9, anchor="w")
                lbl.grid(row=row, column=col, padx=6, sticky="w")
                self.cells[(box, key)] = lbl
            btns = tk.Frame(grid)
            btns.grid(row=row, column=5, sticky="w")
            for name in COMMANDS:
                tk.Button(btns, text=name.split("/")[-1], takefocus=0,
                          command=lambda b=box, n=name: self.send(b, n)).pack(side="left", padx=1)
        self._refresh()

        self.log_box = tk.Text(self.root, height=14, width=90, state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=8, pady=8)

    def _refresh(self):
        for box in BOXES:
            s = self.state[box]
            self.cells[(box, "Online")].configure(text="ja" if s["Online"] else "nee",
                                                  fg="green" if s["Online"] else "red")
            self.cells[(box, "Stand")].configure(text={1: "ACTIEF", 0: "INACTIEF"}.get(s["Stand"], "-"))
            self.cells[(box, "Modus")].configure(text=s["Modus"])
            self.cells[(box, "Opgelost")].configure(text="JA" if s["Opgelost"] else "nee",
                                                    fg="green" if s["Opgelost"] else "black")

    def log(self, text):
        line = time.strftime("%H:%M:%S ") + text
        print(line)
        self.log_box.configure(state="normal")
        self.log_box.insert("end", line + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _poll_events(self):
        """Berichten van de MQTT-thread verwerken in de GUI-thread."""
        while not self.events.empty():
            kind, *data = self.events.get()
            if kind == "status":
                self.status_lbl.configure(text="MQTT: " + data[0])
            elif kind == "message":
                self._handle(*data)
        self.root.after(50, self._poll_events)

    # ---------------- MQTT ----------------
    def _on_connect(self, client, userdata, flags, rc):
        if rc != 0:
            self.events.put(("status", "geweigerd (code %d)" % rc))
            return
        base = "spBv1.0/" + GROUP + "/"
        client.subscribe([(base + "NBIRTH/+", 1), (base + "NDEATH/+", 1),
                          (base + "DBIRTH/+/" + DEVICE, 1), (base + "DDATA/+/" + DEVICE, 1)])
        self.events.put(("status", "verbonden met " + config.MQTT_HOST))

    def _on_message(self, client, userdata, msg):
        self.events.put(("message", msg.topic, msg.payload))

    def send(self, box, name):
        topic = "spBv1.0/%s/DCMD/%s/%s" % (GROUP, box, DEVICE)
        self.client.publish(topic, command_payload(name), 1, False)
        self.log("-> %s: %s" % (box, name))

    def _handle(self, topic, raw):
        tokens = topic.split("/")
        if len(tokens) < 4 or tokens[3] not in self.state:
            return                                   # geen van onze boxen
        kind, box = tokens[2], tokens[3]
        s = self.state[box]

        if kind == "NBIRTH":
            s["Online"] = True
            self.log("%s online" % box)
        elif kind == "NDEATH":
            s["Online"] = False
            self.log("%s OFFLINE (NDEATH)" % box)
        elif kind in ("DBIRTH", "DDATA"):
            try:
                metrics = json.loads(raw.decode("utf-8")).get("metrics", [])
            except (ValueError, UnicodeDecodeError):
                self.log("Ongeldige JSON van %s" % box)
                return
            s["Online"] = True
            for m in metrics:
                name, value = m.get("name"), metric_value(m)
                if name == config.METRIC_STAND:
                    s["Stand"] = value
                elif name == config.METRIC_MODE:
                    s["Modus"] = value
                elif name == config.METRIC_OPGELOST:
                    was = s["Opgelost"]
                    s["Opgelost"] = bool(value)
                    # Alleen bij een DDATA die van false naar true gaat (niet bij een rebirth)
                    if kind == "DDATA" and value and not was:
                        self._box_solved(box)
        self._refresh()

    def _box_solved(self, box):
        n = BOXES.index(box) + 1
        if n == len(BOXES):
            self.log("%s opgelost: ESCAPE VOLTOOID!" % box)
            return
        nxt = BOXES[n]
        if self.auto_var.get():
            self.log("%s opgelost -> %s activeren" % (box, nxt))
            self.send(nxt, config.METRIC_ACTIVEER)
        else:
            self.log("%s opgelost (automatisch doorsturen staat uit)" % box)

    # ---------------- Start ----------------
    def run(self):
        self.client.connect_async(config.MQTT_HOST, config.MQTT_PORT, config.MQTT_KEEPALIVE)
        self.client.loop_start()
        self.root.after(50, self._poll_events)
        print("PLC-simulator draait. Sluit het venster om te stoppen.")
        try:
            self.root.mainloop()
        finally:
            self.client.disconnect()
            self.client.loop_stop()


if __name__ == "__main__":
    PlcSim().run()
