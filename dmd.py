#!/usr/bin/env python3
"""Command-line DMD control (Windows). Run from the repo folder.

  python dmd.py info
  python dmd.py on                           # all mirrors ON
  python dmd.py off                          # all mirrors OFF
  python dmd.py checker --period 1
  python dmd.py stripes --period 8 --angle 45
  python dmd.py circle --radius 150
  python dmd.py annulus --r-in 100 --r-out 120
  python dmd.py crosshair
  python dmd.py grid --pitch 100
  python dmd.py image mask.png               # must be exactly 1280x800
  python dmd.py image photo.png --grey 8     # 8-bit grey (PWM)
  python dmd.py seq .\\frames --pt 1000       # folder of PNGs, 1000 us per frame, looped
  python dmd.py --sim stripes --save s.png   # simulator (no hardware) + save a preview

The pattern is shown until you press Enter (or Ctrl+C); then the DMD is halted and
released cleanly. (The ALP API only lets a program release the device when it is idle.)
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vialux_dmd import connect, patterns as pt  # noqa: E402


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sim", action="store_true", help="use the simulator (no hardware)")
    ap.add_argument("--serial", type=int, default=0, help="ALP serial number (0 = first found)")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--save", help="also save the pattern as PNG")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name):
        return sub.add_parser(name, parents=[common])

    for c in ("info", "on", "off", "crosshair"):
        add(c)
    s = add("checker"); s.add_argument("--period", type=int, default=1)
    s = add("stripes"); s.add_argument("--period", type=float, default=8)
    s.add_argument("--angle", type=float, default=0); s.add_argument("--duty", type=float, default=0.5)
    s = add("circle"); s.add_argument("--radius", type=float, default=200)
    s.add_argument("--cx", type=float); s.add_argument("--cy", type=float)
    s.add_argument("--invert", action="store_true")
    s = add("annulus"); s.add_argument("--r-in", type=float, required=True)
    s.add_argument("--r-out", type=float, required=True)
    s = add("grid"); s.add_argument("--pitch", type=int, default=100); s.add_argument("--size", type=int, default=4)
    s = add("image"); s.add_argument("path")
    s.add_argument("--grey", type=int, default=0, help="bitplanes 2..8 (0 = binary)")
    s = add("seq"); s.add_argument("folder")
    s.add_argument("--pt", type=int, default=0, help="picture time in us (0 = ALP default, 30 Hz)")
    s.add_argument("--once", action="store_true", help="play once instead of looping")
    return ap


def make_pattern(a, w, h):
    if a.cmd in ("on", "off"):
        return pt.solid(a.cmd == "on", w, h)
    if a.cmd == "checker":
        return pt.checkerboard(a.period, w, h)
    if a.cmd == "stripes":
        return pt.stripes(a.period, a.duty, a.angle, w=w, h=h)
    if a.cmd == "circle":
        return pt.circle(a.radius, a.cx, a.cy, a.invert, w, h)
    if a.cmd == "annulus":
        return pt.annulus(a.r_in, a.r_out, w=w, h=h)
    if a.cmd == "crosshair":
        return pt.crosshair(w=w, h=h)
    if a.cmd == "grid":
        return pt.spot_grid(a.pitch, a.size, w, h)
    return None


def main():
    a = build_parser().parse_args()
    with connect("sim" if a.sim else "alp", **({} if a.sim else {"serial": a.serial})) as dmd:
        w, h = dmd.width, dmd.height
        if a.cmd == "info":
            for k, v in dmd.info().items():
                print(f"{k:28s} {v}")
            return

        img = make_pattern(a, w, h)
        if img is not None:
            res = dmd.show(img)
        elif a.cmd == "image":
            img = pt.from_image(a.path, binary=not a.grey, w=w, h=h)
            res = dmd.show(img, bitplanes=a.grey or 1)
        else:  # seq
            files = sorted(p for p in Path(a.folder).iterdir()
                           if p.suffix.lower() in (".png", ".bmp", ".tif", ".tiff"))
            if not files:
                raise SystemExit(f"no images in {a.folder}")
            stack = np.stack([pt.from_image(str(f), w=w, h=h) for f in files])
            res = dmd.play(stack, picture_time_us=a.pt, loop=not a.once)
            if a.once:
                dmd.wait()
                print(res, "\nsequence finished")
                return

        if a.save and img is not None:
            pt.save_png(img, a.save)
        print(res)
        if a.sim:
            return
        try:
            input("Showing on the DMD. Press Enter to stop... ")
        except KeyboardInterrupt:
            pass
    print("DMD halted and released.")


if __name__ == "__main__":
    main()
