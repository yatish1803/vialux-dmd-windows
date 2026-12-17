"""06 - Grating scan for diffraction-order experiments (camera in the Fourier plane).

Steps through grating periods and/or angles; at each step it waits for Enter so you can
grab a camera frame (or use --dwell to advance automatically). Writes a CSV log of what
was displayed and when.

    python examples/06_grating_scan.py --periods 4 6 8 12 16 --angles 0 90
    python examples/06_grating_scan.py --periods 8 --angles 0 15 30 45 --dwell 2
"""
import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--periods", type=float, nargs="+", default=[4, 8, 16])
ap.add_argument("--angles", type=float, nargs="+", default=[0.0])
ap.add_argument("--duty", type=float, default=0.5)
ap.add_argument("--dwell", type=float, default=0, help="seconds per step (0 = wait for Enter)")
ap.add_argument("--sim", action="store_true")
a = ap.parse_args()

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)
log = out / f"grating_scan_{datetime.now():%Y%m%d_%H%M%S}.csv"

with connect("sim" if a.sim else "alp") as dmd, open(log, "w", newline="") as f:
    wr = csv.writer(f)
    wr.writerow(["step", "time_iso", "period_mirrors", "angle_deg", "duty"])
    steps = [(p, ang) for ang in a.angles for p in a.periods]
    for i, (p, ang) in enumerate(steps, 1):
        dmd.show(pt.stripes(p, a.duty, ang, w=dmd.width, h=dmd.height))
        wr.writerow([i, datetime.now().isoformat(timespec="milliseconds"), p, ang, a.duty])
        f.flush()
        print(f"[{i}/{len(steps)}] period {p:g} mirrors, angle {ang:g} deg")
        if a.sim:
            continue
        if a.dwell > 0:
            time.sleep(a.dwell)
        elif input("  capture, then Enter (q = quit) ").strip().lower() == "q":
            break
print(f"log: {log}\nDMD halted and released.")
