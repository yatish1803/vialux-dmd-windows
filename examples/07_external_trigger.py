"""07 - External trigger: each rising edge on the trigger input advances one frame.

    python examples/07_external_trigger.py

Wire your trigger source (e.g. camera exposure-out, function generator) to the V5095
trigger input - see docs/vendor/V5095 Technical Reference.pdf for the connector pinout
and voltage levels before connecting anything. Uses ALP_SLAVE mode.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402
from vialux_dmd import constants as C  # noqa: E402

SIM = "--sim" in sys.argv

with connect("sim" if SIM else "alp") as dmd:
    w, h = dmd.width, dmd.height
    frames = [pt.quadrant(i, w, h) for i in range(4)]
    if not SIM:
        dmd.dev_control(C.ALP_TRIGGER_EDGE, C.ALP_EDGE_RISING)
    print(dmd.play(frames, trigger_in=True, loop=True))
    print("Waiting for trigger edges: quadrants TL -> TR -> BL -> BR.")
    if not SIM:
        input("Press Enter to stop... ")
print("DMD halted and released.")
