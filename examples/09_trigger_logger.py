"""09 - Trigger logger: see every external trigger the DMD accepts, live, in a window.

Each accepted edge on TRIGGER_IN (X1 pin 7) advances one frame in ALP_SLAVE mode. This
script polls the board's frame counter and, for every trigger, prints a timestamped line,
writes it to a CSV in examples/output/, and updates a small window (flashing light, count,
rate, timeline, event table).

    python examples/09_trigger_logger.py                          # GUI, rising edge
    python examples/09_trigger_logger.py --picture-time-us 5000   # accept edges up to 200 Hz
    python examples/09_trigger_logger.py --no-gui                 # terminal + CSV only
    python examples/09_trigger_logger.py --sim                    # no hardware: fake edges

Before wiring a photodiode: TRIGGER_IN is a logic input (2.5 V or 5 V, set by jumper J1)
with a pull-up and a Schmitt trigger. Feed it from a comparator powered at that voltage,
never the raw photodiode, and share GND (X1 pin 10). See the V5095 Technical Reference.

Limits (see vialux_dmd/triggers.py): timestamps are PC-side, ms accuracy. Edges closer
together than the picture time are ignored by the board and cannot be logged. Each
trigger shows its frame for the illuminate time, then the mirrors go dark until the next.
"""
import argparse
import csv
import random
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402
from vialux_dmd import constants as C  # noqa: E402
from vialux_dmd.triggers import TriggerMonitor  # noqa: E402

FRAME_NAMES = ["TL", "TR", "BL", "BR"]   # pt.quadrant(0..3)
FRAME_COLOURS = ["#2a78d6", "#e8862a", "#2fa36b", "#c4458f"]

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("--edge", choices=["rising", "falling"], default="rising")
ap.add_argument("--picture-time-us", type=int, default=0,
                help="frame period; also the minimum spacing between accepted edges "
                     "(0 = ALP default, 33334 us = 30 Hz)")
ap.add_argument("--illuminate-time-us", type=int, default=0,
                help="how long each triggered frame is shown (0 = as long as possible)")
ap.add_argument("--poll-ms", type=float, default=0.5, help="pause between counter reads")
ap.add_argument("--no-gui", action="store_true", help="terminal and CSV only")
ap.add_argument("--duration", type=float, default=0, help="stop after N seconds (0 = run until stopped)")
ap.add_argument("--sim", action="store_true", help="simulator with fake trigger edges")
ap.add_argument("--sim-rate", type=float, default=3.0, help="mean fake trigger rate in Hz (--sim)")
a = ap.parse_args()

out = Path(__file__).resolve().parent / "output"
out.mkdir(exist_ok=True)
log_path = out / f"trigger_log_{datetime.now():%Y%m%d_%H%M%S}.csv"


class Logger:
    """Drains monitor events: prints them, writes the CSV, remembers recent ones."""

    def __init__(self, mon: TriggerMonitor, csv_file):
        self.mon = mon
        self.wr = csv.writer(csv_file)
        self.f = csv_file
        self.wr.writerow(["trigger", "time_iso", "t_s", "dt_ms", "frame_index", "frame_name", "batch"])
        self.last_t = None
        self.recent = deque(maxlen=20000)   # (t, frame) for rate + timeline

    def drain(self) -> list:
        new = []
        while not self.mon.events.empty():
            ev = self.mon.events.get_nowait()
            dt_ms = "" if self.last_t is None else f"{(ev.t - self.last_t) * 1e3:.1f}"
            self.last_t = ev.t
            name = FRAME_NAMES[ev.frame % len(FRAME_NAMES)]
            self.wr.writerow([ev.n, ev.wall.isoformat(timespec="milliseconds"), f"{ev.t:.4f}",
                              dt_ms, ev.frame, name, ev.batch])
            line = f"{ev.wall:%H:%M:%S.%f}"[:-3] + f"  trigger #{ev.n:<6} frame {ev.frame} ({name})"
            if dt_ms:
                line += f"  dt {dt_ms} ms"
            if ev.batch > 1:
                line += f"  [{ev.batch} in one poll, same timestamp]"
            print(line, flush=True)
            self.recent.append((ev.t, ev.frame))
            new.append((ev, dt_ms, name))
        if new:
            self.f.flush()
        return new

    def rate(self, now: float, window: float = 5.0) -> float:
        span = min(window, now)
        if span <= 0:
            return 0.0
        return sum(1 for t, _ in self.recent if t > now - window) / span


def run_gui(dmd, mon: TriggerMonitor, logger: Logger, limit_text: str):
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("DMD trigger logger" + (" (SIMULATOR)" if a.sim else ""))
    root.minsize(760, 560)
    big = ("Segoe UI", 30, "bold")
    mid = ("Segoe UI", 12)

    top = ttk.Frame(root, padding=10)
    top.pack(fill="x")
    lamp = tk.Canvas(top, width=70, height=70, highlightthickness=0)
    lamp.pack(side="left", padx=(0, 16))
    lamp_dot = lamp.create_oval(5, 5, 65, 65, fill="#555555", outline="#333333", width=2)
    count_var = tk.StringVar(value="0 triggers")
    ttk.Label(top, textvariable=count_var, font=big).pack(side="left")
    stats = ttk.Frame(top)
    stats.pack(side="right")
    rate_var, frame_var, since_var = tk.StringVar(), tk.StringVar(value="last frame: -"), tk.StringVar()
    for v in (rate_var, frame_var, since_var):
        ttk.Label(stats, textvariable=v, font=mid).pack(anchor="e")

    info_var = tk.StringVar()
    ttk.Label(root, textvariable=info_var, padding=(10, 0), foreground="#444444").pack(anchor="w")
    ttk.Label(root, text=limit_text, padding=(10, 2), foreground="#a05a00").pack(anchor="w")

    TL_W, TL_H, TL_SPAN = 740, 70, 10.0
    timeline = tk.Canvas(root, width=TL_W, height=TL_H, bg="white", highlightthickness=1,
                         highlightbackground="#cccccc")
    timeline.pack(fill="x", padx=10, pady=6)

    cols = ("n", "time", "t_s", "dt_ms", "frame", "batch")
    heads = ("#", "time", "t (s)", "dt (ms)", "frame", "batch")
    tree = ttk.Treeview(root, columns=cols, show="headings", height=12)
    for c, h, w in zip(cols, heads, (70, 120, 90, 90, 90, 60)):
        tree.heading(c, text=h)
        tree.column(c, width=w, anchor="e")
    tree.pack(fill="both", expand=True, padx=10)

    bottom = ttk.Frame(root, padding=10)
    bottom.pack(fill="x")
    status_var = tk.StringVar(value=f"log: {log_path}")
    status = ttk.Label(bottom, textvariable=status_var)
    status.pack(side="left")
    state = {"lamp_off_at": 0.0, "closing": False}

    def close():
        if state["closing"]:
            return
        state["closing"] = True
        root.destroy()

    ttk.Button(bottom, text="Stop", command=close).pack(side="right")
    ttk.Button(bottom, text="Clear table", command=lambda: tree.delete(*tree.get_children())).pack(side="right", padx=6)
    if a.sim:
        ttk.Button(bottom, text="Fake trigger", command=dmd.trigger).pack(side="right")
    root.protocol("WM_DELETE_WINDOW", close)

    def draw_timeline(now: float):
        timeline.delete("all")
        w = max(timeline.winfo_width(), 100)
        x_of = lambda t: w - 30 - (now - t) / TL_SPAN * (w - 60)  # noqa: E731
        timeline.create_line(30, TL_H - 18, w - 30, TL_H - 18, fill="#999999")
        for s in range(0, int(TL_SPAN) + 1, 2):
            x = x_of(now - s)
            timeline.create_line(x, TL_H - 18, x, TL_H - 14, fill="#999999")
            timeline.create_text(x, TL_H - 6, text="now" if s == 0 else f"-{s}s", fill="#666666",
                                 font=("Segoe UI", 8))
        for t, frame in reversed(logger.recent):
            if t < now - TL_SPAN:
                break
            x = x_of(t)
            timeline.create_line(x, 6, x, TL_H - 20, width=2, fill=FRAME_COLOURS[frame % len(FRAME_COLOURS)])

    def tick():
        if state["closing"]:
            return
        now = time.perf_counter() - mon.t0
        new = logger.drain()
        for ev, dt_ms, name in new:
            tree.insert("", 0, values=(ev.n, f"{ev.wall:%H:%M:%S.%f}"[:-3], f"{ev.t:.3f}", dt_ms,
                                       f"{ev.frame} ({name})", ev.batch if ev.batch > 1 else ""))
        rows = tree.get_children()
        if len(rows) > 1000:
            tree.delete(*rows[1000:])
        if new:
            ev, _, name = new[-1]
            state["lamp_off_at"] = now + 0.15
            lamp.itemconfigure(lamp_dot, fill="#2ecc40")
            count_var.set(f"{ev.n} trigger" + ("" if ev.n == 1 else "s"))
            frame_var.set(f"last frame: {ev.frame} ({name})")
        elif now > state["lamp_off_at"]:
            lamp.itemconfigure(lamp_dot, fill="#555555")
        rate_var.set(f"rate: {logger.rate(now):.2f} Hz (last 5 s)")
        since_var.set("since last: -" if logger.last_t is None else f"since last: {now - logger.last_t:.2f} s")
        info_var.set(f"ALP_SLAVE, {a.edge} edge, polling {mon.poll_rate():.0f}/s"
                     f" (timestamp resolution ~{1e3 / max(mon.poll_rate(), 1):.1f} ms)")
        draw_timeline(now)
        if mon.error:
            status_var.set(f"STOPPED: {mon.error}")
            status.configure(foreground="#c0392b")
        if a.duration and now >= a.duration:
            close()
            return
        root.after(30, tick)

    root.after(30, tick)
    root.mainloop()


def run_terminal(mon: TriggerMonitor, logger: Logger):
    print("Logging triggers. Ctrl+C to stop.")
    try:
        while True:
            logger.drain()
            if mon.error:
                print(f"STOPPED: {mon.error}")
                break
            if a.duration and time.perf_counter() - mon.t0 >= a.duration:
                break
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    logger.drain()


with connect("sim" if a.sim else "alp") as dmd, open(log_path, "w", newline="") as f:
    frames = [pt.quadrant(i, dmd.width, dmd.height) for i in range(4)]
    if not a.sim:
        dmd.dev_control(C.ALP_TRIGGER_EDGE, C.ALP_EDGE_RISING if a.edge == "rising" else C.ALP_EDGE_FALLING)
    timing = dmd.play(frames, picture_time_us=a.picture_time_us, illuminate_time_us=a.illuminate_time_us,
                      trigger_in=True, loop=True)
    mon = TriggerMonitor(dmd, poll_interval_s=a.poll_ms / 1e3).start()   # baseline before the first edge
    pt_ms = timing["picture_time_us"] / 1e3
    limit = (f"Picture time {pt_ms:g} ms: the board ignores edges less than {pt_ms:g} ms apart "
             f"(max {1e3 / pt_ms:.0f} Hz). Ignored edges are not logged.")
    print(f"{timing}\n{limit}\nFrames: {', '.join(f'{i}={n}' for i, n in enumerate(FRAME_NAMES))}"
          f"\nCSV: {log_path}")

    stop_fake = threading.Event()
    if a.sim:   # fake photodiode: edges at random intervals around --sim-rate
        def fake_edges():
            while not stop_fake.wait(random.uniform(0.3, 1.7) / a.sim_rate):
                dmd.trigger()
        threading.Thread(target=fake_edges, daemon=True).start()

    logger = Logger(mon, f)
    try:
        if a.no_gui:
            run_terminal(mon, logger)
        else:
            run_gui(dmd, mon, logger, limit)
    finally:
        stop_fake.set()
        mon.stop()
        logger.drain()
    total = mon.counter.total
print(f"{total} trigger(s) logged to {log_path}\nDMD halted and released.")
