"""Count external trigger edges by polling the DMD's sequence progress counters.

In ALP_SLAVE mode (play(..., trigger_in=True)) every trigger edge the board accepts shows
exactly one frame, and the progress counters count down by one. Polling dmd.progress()
and watching the counters therefore gives a log of accepted triggers:

    dmd.play(frames, trigger_in=True, loop=True)
    mon = TriggerMonitor(dmd).start()      # start right after play(), before the first edge
    ev = mon.events.get()                  # TriggerEvent(n=1, t=..., frame=0, ...)

What this can and cannot tell you:
  * Timestamps are taken on the PC when a poll sees the change. The counters update after
    the frame's IlluminateTime and the USB read is a few ms old, so expect ms accuracy, not µs.
  * If several edges arrive between two polls, all of them are counted (batch > 1), but
    they share one timestamp.
  * Edges the board ignored (closer together than PictureTime) never reach the counters
    and cannot be seen here. For µs timing, record the SYNCH_OUT pin (X1 pin 8) instead:
    in slave mode it pulses once for every accepted edge.
"""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta

from . import constants as C

# AlpProjStartCont: the sequence counter runs 2^20-1 .. 0 and then restarts.
SEQUENCE_CYCLE = 2**20


def _position(p: dict) -> int:
    return p["sequence_counter"] * p["frames_per_sequence"] + p["frame_counter"]


class TriggerCounter:
    """Turns successive dmd.progress() readings into a running count of frames shown.

    Meant for continuous sequences (play(loop=True)). Assumes the first reading was taken
    before the first trigger, so trigger k shows frame (k - 1) % frames.
    """

    def __init__(self, first: dict):
        if first["flags"] & C.ALP_FLAG_QUEUE_IDLE or not first["frames_per_sequence"]:
            raise RuntimeError("no sequence running: call play(..., trigger_in=True) first")
        self.frames = first["frames_per_sequence"]
        self._modulus = SEQUENCE_CYCLE * self.frames
        self._last = _position(first)
        self.total = 0
        self.resyncs = 0   # readings that went backwards and could not be explained

    def update(self, p: dict) -> int:
        """Feed one reading; returns how many frames were shown since the previous one."""
        if p["flags"] & C.ALP_FLAG_QUEUE_IDLE:
            return 0
        pos = _position(p)
        n = (self._last - pos) % self._modulus   # counters count down; modulo handles wrap-around
        self._last = pos
        if n > self._modulus // 2:   # counters jumped up without a wrap: don't invent triggers
            self.resyncs += 1
            return 0
        self.total += n
        return n

    def frame_index(self, k: int) -> int:
        """Index of the frame shown by trigger number k (1-based)."""
        return (k - 1) % self.frames


@dataclass
class TriggerEvent:
    n: int            # trigger number since the monitor started (1-based)
    t: float          # seconds since the monitor started (PC clock, when the poll saw it)
    wall: datetime    # same moment as local wall-clock time
    frame: int        # index of the frame this trigger displayed
    batch: int        # triggers seen in the same poll; > 1 means they share this timestamp


class TriggerMonitor:
    """Polls dmd.progress() in a background thread and puts TriggerEvents on `events`.

    poll_interval_s is the pause between polls; the real rate is also limited by the USB
    round trip. `poll_rate()` reports what was achieved. If polling fails (e.g. USB
    unplugged) or the projection stops, the thread ends and `error` says why.
    """

    def __init__(self, dmd, poll_interval_s: float = 0.0005):
        self.dmd = dmd
        self.poll_interval_s = poll_interval_s
        self.events: queue.Queue[TriggerEvent] = queue.Queue()
        self.error: str | None = None
        self.polls = 0
        self.counter: TriggerCounter | None = None
        self.t0 = 0.0
        self.wall0 = datetime.now()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> TriggerMonitor:
        self.counter = TriggerCounter(self.dmd.progress())
        self.t0, self.wall0 = time.perf_counter(), datetime.now()
        self._thread = threading.Thread(target=self._run, name="trigger-monitor", daemon=True)
        self._thread.start()
        return self

    def _run(self):
        c = self.counter
        try:
            while not self._stop.is_set():
                p = self.dmd.progress()
                t = time.perf_counter() - self.t0
                self.polls += 1
                n = c.update(p)
                if n:
                    wall = self.wall0 + timedelta(seconds=t)
                    for k in range(c.total - n + 1, c.total + 1):
                        self.events.put(TriggerEvent(k, t, wall, c.frame_index(k), n))
                if p["flags"] & C.ALP_FLAG_QUEUE_IDLE:
                    self.error = "projection stopped (queue idle)"
                    return
                time.sleep(self.poll_interval_s)
        except Exception as e:  # noqa: BLE001 - reported to the user via .error
            self.error = f"polling failed: {e}"

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def poll_rate(self) -> float:
        dt = time.perf_counter() - self.t0
        return self.polls / dt if dt > 0 else 0.0

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
