"""02 - All ON / all OFF toggle. Press Enter to switch, q + Enter to quit.

    python examples/02_all_on_off.py
Laser: start blocked/low. ON sends light to the ON direction (+12 deg tilt), OFF to the other.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect  # noqa: E402

SIM = "--sim" in sys.argv

with connect("sim" if SIM else "alp") as dmd:
    state = True
    while True:
        dmd.all_on() if state else dmd.all_off()
        print("ALL ON " if state else "ALL OFF", end="  ")
        if SIM or input("[Enter = toggle, q = quit] ").strip().lower() == "q":
            break
        state = not state
print("DMD halted and released.")
