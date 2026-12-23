"""Interactive DMD control REPL.

Run `python examples/10_repl.py` (or add `--sim` to try without hardware).
Type `help` in the REPL for commands.
"""
import argparse
import math
import shlex
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402

HELP = """Commands:
  on                 Show all mirrors ON
  off                Show all mirrors OFF
  toggle             Switch between all ON and all OFF
  blink <hz>         Alternate ON/OFF continuously at <hz> full cycles per second
  scan <shape> [factor=1] [seconds=0.1]
                     Raster-scan with HCF-sized spots scaled by factor
  stop               Halt projection (the last mirror pattern remains)
  status             Show the current REPL mode
  info               Show DMD information
  help               Show this help
  quit               Set all mirrors OFF and exit

While blinking or scanning, use `on`, `off`, `stop`, or `quit` to change modes.
The requested blink frequency is rounded to the nearest microsecond per frame.
"""


def frame_time_us_for_frequency(frequency_hz: float) -> int:
    if not math.isfinite(frequency_hz) or frequency_hz <= 0:
        raise ValueError("frequency must be a finite number greater than zero")
    half_cycle_us = 500_000 / frequency_hz
    if half_cycle_us < 1:
        raise ValueError("frequency is too high for microsecond frame timing")
    if not math.isfinite(half_cycle_us) or half_cycle_us > 2**31 - 1:
        raise ValueError("frequency is too low for the ALP timing field")
    return round(half_cycle_us)


def scan_frames(shape: str, factor: int, w: int, h: int) -> tuple[np.ndarray, int]:
    if shape not in ("square", "circle"):
        raise ValueError("shape must be 'square' or 'circle'")
    if factor < 1:
        raise ValueError("factor must be a positive integer")
    if w <= 0 or h <= 0:
        raise ValueError("chip dimensions must be positive")

    base_size = math.gcd(w, h)
    spot_size = base_size * factor
    if spot_size > max(w, h):
        raise ValueError(f"factor is too large; maximum for this chip is {max(w, h) // base_size}")
    if factor == 1:
        return pt.scan(shape, w=w, h=h), spot_size

    columns, rows = w // base_size, h // base_size
    frames = np.zeros((columns * rows, h, w), dtype=np.uint8)
    if shape == "circle":
        local_y, local_x = np.ogrid[:spot_size, :spot_size]
        center = (spot_size - 1) / 2
        circle_mask = (
            (local_x - center) ** 2 + (local_y - center) ** 2 <= (spot_size / 2) ** 2
        )

    for frame_index in range(len(frames)):
        row, column = divmod(frame_index, columns)
        x0 = column * base_size + (base_size - spot_size) // 2
        y0 = row * base_size + (base_size - spot_size) // 2
        x1, y1 = x0 + spot_size, y0 + spot_size
        clipped_x0, clipped_x1 = max(0, x0), min(w, x1)
        clipped_y0, clipped_y1 = max(0, y0), min(h, y1)
        cell = frames[frame_index, clipped_y0:clipped_y1, clipped_x0:clipped_x1]
        if shape == "square":
            cell[:] = 1
        else:
            cell[:] = circle_mask[
                clipped_y0 - y0:clipped_y1 - y0,
                clipped_x0 - x0:clipped_x1 - x0,
            ]
    return frames, spot_size


def seconds_per_position_to_us(seconds: float) -> int:
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("seconds per position must be finite and greater than zero")
    if seconds > (2**31 - 1) / 1_000_000:
        raise ValueError("time per position exceeds the ALP timing field")
    picture_time_us = round(seconds * 1_000_000)
    if picture_time_us < 1:
        raise ValueError("time per position must be at least one microsecond")
    return picture_time_us


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--sim", action="store_true", help="use the simulator (no hardware)")
    parser.add_argument("--serial", type=int, default=0, help="ALP serial number (0 = first found)")
    args = parser.parse_args(argv)

    backend_options = {} if args.sim else {"serial": args.serial}
    with connect("sim" if args.sim else "alp", **backend_options) as dmd:
        dmd.all_off()
        mode = "OFF"
        print("All mirrors OFF. Type `help` for commands.")
        if args.sim:
            print("Simulation only: no physical output or timed animation.")
        while True:
            try:
                parts = shlex.split(input("dmd> "))
            except (EOFError, KeyboardInterrupt):
                print()
                break
            except ValueError as exc:
                print(f"Input error: {exc}")
                continue

            if not parts:
                continue
            command = parts[0].lower()

            if command in ("quit", "exit", "q"):
                if len(parts) != 1:
                    print("Usage: quit")
                    continue
                break
            if command in ("help", "?"):
                if len(parts) != 1:
                    print("Usage: help")
                    continue
                print(HELP)
            elif command in ("on", "off", "toggle"):
                if len(parts) != 1:
                    print(f"Usage: {command}")
                    continue
                turn_on = command == "on" or (command == "toggle" and mode != "ON")
                if turn_on:
                    dmd.all_on()
                    mode = "ON"
                else:
                    dmd.all_off()
                    mode = "OFF"
                print(f"All mirrors {mode}.")
            elif command == "blink":
                if len(parts) != 2:
                    print("Usage: blink <hz>")
                    continue
                try:
                    frequency_hz = float(parts[1])
                    frame_time_us = frame_time_us_for_frequency(frequency_hz)
                except ValueError as exc:
                    print(f"Invalid frequency: {exc}")
                    continue
                frames = np.stack((
                    np.ones((dmd.height, dmd.width), dtype=np.uint8),
                    np.zeros((dmd.height, dmd.width), dtype=np.uint8),
                ))
                result = dmd.play(frames, picture_time_us=frame_time_us, loop=True)
                actual_frame_time_us = result["picture_time_us"]
                actual_hz = 500_000 / actual_frame_time_us
                mode = f"BLINKING at {actual_hz:g} Hz"
                print(f"{mode} ({actual_frame_time_us} us per frame).")
            elif command == "scan":
                if len(parts) < 2 or len(parts) > 4:
                    print("Usage: scan <square|circle> [factor=1] [seconds_per_position=0.1]")
                    continue
                shape = parts[1].lower()
                try:
                    factor = int(parts[2]) if len(parts) >= 3 else 1
                    seconds = float(parts[3]) if len(parts) == 4 else 0.1
                    frames, spot_size = scan_frames(shape, factor, dmd.width, dmd.height)
                    picture_time_us = seconds_per_position_to_us(seconds)
                except ValueError as exc:
                    print(f"Invalid scan: {exc}")
                    continue
                result = dmd.play(frames, picture_time_us=picture_time_us, loop=True)
                actual_seconds = result["picture_time_us"] / 1_000_000
                mode = f"SCANNING {shape} (spot size {spot_size}, factor {factor})"
                print(f"{mode}: {result['frames']} positions, {actual_seconds:g} s per position.")
            elif command == "stop":
                if len(parts) != 1:
                    print("Usage: stop")
                    continue
                dmd.halt()
                mode = "STOPPED"
                print("Projection halted; the last mirror pattern remains.")
            elif command == "status":
                if len(parts) != 1:
                    print("Usage: status")
                    continue
                print(f"Mode: {mode}")
            elif command == "info":
                if len(parts) != 1:
                    print("Usage: info")
                    continue
                for key, value in dmd.info().items():
                    print(f"{key:28s} {value}")
            else:
                print(f"Unknown command: {command}. Type `help` for commands.")

        dmd.all_off()
    print("All mirrors OFF; DMD halted and released.")


if __name__ == "__main__":
    main()
