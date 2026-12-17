"""03 - Step through a set of test patterns, one per Enter.

    python examples/03_pattern_gallery.py
Each pattern is also saved to examples/output/ so you can compare with the camera image.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402

SIM = "--sim" in sys.argv
OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)

GALLERY = [
    ("crosshair", "crosshair (centre + border)", lambda w, h: pt.crosshair(w=w, h=h)),
    ("checker_1", "checkerboard, 1 mirror", lambda w, h: pt.checkerboard(1, w, h)),
    ("checker_32", "checkerboard, 32 mirrors", lambda w, h: pt.checkerboard(32, w, h)),
    ("stripes_p8", "vertical stripes, period 8", lambda w, h: pt.stripes(8, w=w, h=h)),
    ("stripes_p8_45deg", "stripes at 45 deg, period 8", lambda w, h: pt.stripes(8, angle_deg=45, w=w, h=h)),
    ("circle_r200", "circle aperture r=200", lambda w, h: pt.circle(200, w=w, h=h)),
    ("annulus_150_170", "annulus r=150..170", lambda w, h: pt.annulus(150, 170, w=w, h=h)),
    ("spot_grid_p100", "spot grid, pitch 100", lambda w, h: pt.spot_grid(100, 4, w, h)),
    ("quadrant_TL", "quadrant top-left (orientation)", lambda w, h: pt.quadrant(0, w, h)),
    ("text_TOP_LEFT", "text 'TOP LEFT' (orientation)", lambda w, h: pt.text_label("TOP LEFT", w, h)),
]

with connect("sim" if SIM else "alp") as dmd:
    for i, (tag, name, make) in enumerate(GALLERY, 1):
        img = make(dmd.width, dmd.height)
        dmd.show(img)
        fn = OUT / f"{i:02d}_{tag}.png"
        pt.save_png(img, str(fn))
        print(f"[{i}/{len(GALLERY)}] {name:35s} on-fraction {img.mean():.3f}  -> {fn.name}")
        if not SIM and input("  Enter = next, q = quit ").strip().lower() == "q":
            break
print("DMD halted and released.")
