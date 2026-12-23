"""Raster-scan the DMD with one square or circular spot at a time.

Examples:
    python examples/11_shape_scan.py --shape square
    python examples/11_shape_scan.py --shape circle --picture-time-us 100000
    python examples/11_shape_scan.py --sim
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shape", choices=("square", "circle"), default="square")
    parser.add_argument("--picture-time-us", type=int, default=100_000,
                        help="time for each scan position (default: 100000)")
    parser.add_argument("--sim", action="store_true", help="use the simulator (no hardware)")
    parser.add_argument("--serial", type=int, default=0, help="ALP serial number (0 = first found)")
    args = parser.parse_args(argv)
    if args.picture_time_us <= 0:
        parser.error("--picture-time-us must be greater than zero")

    backend_options = {} if args.sim else {"serial": args.serial}
    with connect("sim" if args.sim else "alp", **backend_options) as dmd:
        frames = pt.scan(args.shape, w=dmd.width, h=dmd.height)
        result = dmd.play(frames, picture_time_us=args.picture_time_us, loop=True)
        spot_size = math.gcd(dmd.width, dmd.height)
        print(
            f"Scanning {args.shape}: {result['frames']} positions, "
            f"spot side/diameter {spot_size} mirrors, "
            f"{result['picture_time_us']} us per position."
        )
        if args.sim:
            print("Simulation only: the sequence is stored but not timed or displayed.")
        else:
            try:
                input("Press Enter to stop the scan... ")
            except (EOFError, KeyboardInterrupt):
                print()
            dmd.all_off()
    print("DMD halted and released.")


if __name__ == "__main__":
    main()
