"""01 - First contact. Connects, prints DMD info (type, size, temperatures), releases.

Nothing is displayed. Run this first after installing ALP-5.1:
    python examples/01_info.py
Expected: dmd_type 'DLP650LNIR WXGA S450', width 1280, height 800.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect  # noqa: E402

SIM = "--sim" in sys.argv

with connect("sim" if SIM else "alp") as dmd:
    for k, v in dmd.info().items():
        print(f"{k:28s} {v}")
