"""05 - Play a sequence: a grating that steps through 4 phase shifts, looped.

    python examples/05_sequence.py                 # 4 frames, 100 ms each
    python examples/05_sequence.py --pt 1000       # 1 ms per frame (1 kHz)

Shows how to upload a stack (N, H, W) and set the frame time. The returned
'min_picture_time_us' is the fastest the board allows for this sequence.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--pt", type=int, default=100_000, help="picture time in microseconds")
ap.add_argument("--period", type=float, default=16)
ap.add_argument("--steps", type=int, default=4)
ap.add_argument("--sim", action="store_true")
a = ap.parse_args()

with connect("sim" if a.sim else "alp") as dmd:
    stack = pt.phase_shifted_stripes(a.period, a.steps, w=dmd.width, h=dmd.height)
    print(dmd.play(stack, picture_time_us=a.pt, loop=True))
    if not a.sim:
        input("Looping. Press Enter to stop... ")
print("DMD halted and released.")
