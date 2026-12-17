"""Escape room box 3: de puzzels van case 3 in de structuur van case 1.

Structuur:
    compat.py   MicroPython-tijdfuncties (ticks_ms, sleep_ms, ...) + reset-signaal
    hw.py       gedeelde hardware-API (LCD, matrix, potmeters, RGB-leds, drukknop, buzzer)
    sim_gui.py  tkinter-venster dat de hardware van box 3 nabootst
    game.py     spelverloop
    puzzel1-3   de puzzels zelf (RGB-kleurmatch, dotmatrix timing, weerstand)
De originele Pico/Wokwi-code van case 3 staat in de map wokwi/.
"""
