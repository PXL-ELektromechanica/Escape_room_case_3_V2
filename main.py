#!/usr/bin/python
"""Startpunt: Sparkplug B node op een Raspberry Pi (of gesimuleerd op Windows)."""


"""
DCMD example:
Topic: spBv1.0/SchoolLab/DCMD/Python Raspberry Pi/IO
Payload: 
{
  "metrics": [
    {
      "name": "Outputs/e",
      "datatype": 11,
      "booleanValue": true
    }
  ]
}

or 

{
  "metrics": [
    { "name": "Outputs/e", "datatype": 11, "booleanValue": true },
    { "name": "Outputs/g", "datatype": 11, "booleanValue": true },
    { "name": "Outputs/h", "datatype": 11, "booleanValue": false }
  ]
}

NCMD example:
Topic: spBv1.0/SchoolLab/NCMD/Python Raspberry Pi
Payload:
{
  "metrics": [
    {
      "name": "Node Control/Rebirth",
      "datatype": 11,
      "booleanValue": true
    }
  ]
}

"""
import time

import config  # zet ./core/ op het zoekpad, importeer dit altijd eerst
import gpio_io
from node import SparkplugNode


def main():
    gpio_io.setup_pins()

    node = SparkplugNode()
    node.start()  # verbinden, abonneren en births publiceren

    # Event handlers pas na de births activeren
    gpio_io.watch_inputs(node.publish_input)

    if gpio_io.SIMULATION:
        print("RPi.GPIO niet beschikbaar, simulatiemodus actief")
        gpio_io.start_simulator_console()

    print("Sparkplug is running. Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopping...")
    finally:
        gpio_io.cleanup()
        node.stop()
        print("Stopped.")


if __name__ == "__main__":
    main()