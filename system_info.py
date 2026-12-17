"""Informatie over het systeem voor de NBIRTH-parameters."""
import platform
import subprocess

import gpio_io


def _run_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL)
        return out.decode(errors="replace").strip()
    except Exception:
        return "unknown"


def get_system_info():
    if gpio_io.SIMULATION or platform.system() != "Linux":
        return {
            "sw": platform.platform(),
            "hw": "simulation",
            "rev": "n/a",
            "serial": "n/a",
        }
    return {
        "sw": _run_cmd("uname -a"),
        "hw": _run_cmd("cat /proc/cpuinfo | grep Hardware"),
        "rev": _run_cmd("cat /proc/cpuinfo | grep Revision"),
        "serial": _run_cmd("cat /proc/cpuinfo | grep Serial"),
    }