"""Informatie over het systeem voor de NBIRTH-parameters."""
import platform
import subprocess

from pi_hw import SIMULATIE


def _run_cmd(cmd):
    try:
        out = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL)
        return out.decode(errors="replace").strip()
    except Exception:
        return "unknown"


def get_system_info():
    if SIMULATIE or platform.system() != "Linux":
        return {
            "sw": platform.platform(),
            "hw": "simulation",
            "rev": "n/a",
            "serial": "n/a",
        }
    return {
        "sw": _run_cmd("uname -a"),
        "hw": _run_cmd("tr -d '\\0' < /proc/device-tree/model"),
        "rev": _run_cmd("grep Revision /proc/cpuinfo"),
        "serial": _run_cmd("grep Serial /proc/cpuinfo"),
    }
