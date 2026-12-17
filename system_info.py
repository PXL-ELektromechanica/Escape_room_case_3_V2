"""Informatie over het systeem voor de NBIRTH-parameters."""
import platform
import subprocess

<<<<<<< HEAD
import gpio_io
=======
from pi_hw import SIMULATIE
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b


def _run_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL)
        return out.decode(errors="replace").strip()
    except Exception:
        return "unknown"


def get_system_info():
<<<<<<< HEAD
    if gpio_io.SIMULATION or platform.system() != "Linux":
=======
    if SIMULATIE or platform.system() != "Linux":
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
        return {
            "sw": platform.platform(),
            "hw": "simulation",
            "rev": "n/a",
            "serial": "n/a",
        }
    return {
        "sw": _run_cmd("uname -a"),
<<<<<<< HEAD
        "hw": _run_cmd("cat /proc/cpuinfo | grep Hardware"),
        "rev": _run_cmd("cat /proc/cpuinfo | grep Revision"),
        "serial": _run_cmd("cat /proc/cpuinfo | grep Serial"),
    }
=======
        "hw": _run_cmd("tr -d '\\0' < /proc/device-tree/model"),
        "rev": _run_cmd("grep Revision /proc/cpuinfo"),
        "serial": _run_cmd("grep Serial /proc/cpuinfo"),
    }
>>>>>>> 19761254bba1744e856b8ccc92c53d8ecb32075b
