"""08 - Binary Lee hologram: put a phase pattern (here a vortex / tilt / lens) into the +1 order.

    python examples/08_lee_hologram.py --kind vortex --charge 1
    python examples/08_lee_hologram.py --kind lens --focal-mm 500 --wavelength-nm 930

Block all orders except +1 with an iris in the Fourier plane of a 4f system.
Carrier grating period and angle set where the +1 order lands.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--kind", choices=["vortex", "lens", "flat"], default="vortex")
ap.add_argument("--charge", type=int, default=1, help="vortex topological charge")
ap.add_argument("--focal-mm", type=float, default=500, help="lens focal length in mm")
ap.add_argument("--wavelength-nm", type=float, default=930)
ap.add_argument("--pitch-um", type=float, default=10.8, help="DMD mirror pitch (DLP650LNIR: 10.8 um)")
ap.add_argument("--period", type=float, default=8)
ap.add_argument("--angle", type=float, default=45)
ap.add_argument("--sim", action="store_true")
a = ap.parse_args()

with connect("sim" if a.sim else "alp") as dmd:
    w, h = dmd.width, dmd.height
    x, y = np.meshgrid(np.arange(w) - w / 2, np.arange(h) - h / 2)
    r2_m2 = (x ** 2 + y ** 2) * (a.pitch_um * 1e-6) ** 2          # r^2 in m^2
    lam, f = a.wavelength_nm * 1e-9, a.focal_mm * 1e-3
    phase = {"vortex": a.charge * np.arctan2(y, x),
             "lens": -np.pi * r2_m2 / (lam * f),                 # thin lens: -pi r^2 / (lambda f)
             "flat": np.zeros((h, w))}[a.kind]
    holo = pt.lee_hologram(1.0, phase, a.period, a.angle, w, h)
    out = Path(__file__).resolve().parent / "output"
    out.mkdir(exist_ok=True)
    pt.save_png(holo, str(out / f"lee_{a.kind}.png"))
    print(dmd.show(holo))
    if not a.sim:
        input("Showing. Press Enter to stop... ")
print("DMD halted and released.")
