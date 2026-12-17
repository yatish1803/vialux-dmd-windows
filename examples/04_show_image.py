"""04 - Display your own image file (PNG/BMP/TIFF, exactly 1280x800).

    python examples/04_show_image.py path\\to\\mask.png          # binary (threshold 128)
    python examples/04_show_image.py path\\to\\photo.png --grey  # 8-bit grey via PWM

Images are never resized (a wrong size is rejected) so every pixel maps to one mirror.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if not args:
    raise SystemExit(__doc__)
GREY, SIM = "--grey" in sys.argv, "--sim" in sys.argv

with connect("sim" if SIM else "alp") as dmd:
    img = pt.from_image(args[0], binary=not GREY, w=dmd.width, h=dmd.height)
    print(dmd.show(img, bitplanes=8 if GREY else 1))
    if not SIM:
        input("Showing. Press Enter to stop... ")
print("DMD halted and released.")
