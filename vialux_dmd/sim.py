"""Hardware-free simulator with the same API (DLP650LNIR: 1280 x 800).

Use it to develop and test scripts without the DMD. `self.frames` holds exactly what
would have been uploaded, so you can inspect or save it. `trigger()` stands in for an
edge on the board's TRIGGER_IN pin, so trigger-driven scripts can be tried too.
"""
from __future__ import annotations

import threading
import time

import numpy as np

from . import constants as C
from .base import DMDBase

CONT_SEQUENCE_START = 2**20 - 1   # AlpProjStartCont: initial sequence counter (API description)


class SimDMD(DMDBase):
    def __init__(self, width: int = 1280, height: int = 800):
        self.width, self.height = width, height
        self.frames: np.ndarray | None = None
        self.projecting = False
        self.last_timing: dict = {}
        self._lock = threading.Lock()
        self._prog: dict | None = None
        self._trigger_in = False
        self._picture_s = 0.0
        self._last_edge = float("-inf")

    def info(self) -> dict:
        return {"backend": "sim", "dmd_type": "DLP650LNIR WXGA S450 (simulated)", "serial": 0,
                "width": self.width, "height": self.height, "projecting": self.projecting}

    def play(self, frames, picture_time_us=0, illuminate_time_us=0, bitplanes=1,
             loop=True, repeat=1, trigger_in=False, uninterrupted=False) -> dict:
        f = self._as_stack(frames)
        self.frames = (f > 0).astype(np.uint8) if bitplanes == 1 else f.astype(np.uint8)
        pt = picture_time_us or 33334
        with self._lock:
            self.projecting = True
            self._trigger_in = trigger_in
            self._picture_s = pt / 1e6
            self._last_edge = float("-inf")
            self._prog = {
                "sequence_counter": CONT_SEQUENCE_START if loop else repeat - 1,
                "sequence_underflow": 0, "frame_counter": len(f) - 1,
                "frames_per_sequence": len(f), "picture_time_us": pt, "waiting_sequences": 0,
                "flags": C.ALP_FLAG_SEQUENCE_INDEFINITE if loop else 0,
            }
        self.last_timing = {"frames": len(f), "picture_time_us": pt,
                            "illuminate_time_us": illuminate_time_us or pt,
                            "min_picture_time_us": None}  # only the real ALP library knows this
        return self.last_timing

    def progress(self) -> dict:
        with self._lock:
            if not self.projecting or self._prog is None:
                return {"sequence_counter": 0, "sequence_underflow": 0, "frame_counter": 0,
                        "frames_per_sequence": 0, "picture_time_us": 0, "waiting_sequences": 0,
                        "flags": C.ALP_FLAG_QUEUE_IDLE}
            return dict(self._prog)

    def trigger(self) -> bool:
        """Simulate one active edge on TRIGGER_IN (only does something after play(trigger_in=True)).

        Like the board, an edge that comes before the current PictureTime has elapsed is
        ignored. Returns True if the edge advanced a frame.
        """
        with self._lock:
            if not (self.projecting and self._trigger_in):
                return False
            now = time.perf_counter()
            if now - self._last_edge < self._picture_s:
                return False
            self._last_edge = now
            p = self._prog
            if p["frame_counter"] > 0:
                p["frame_counter"] -= 1
                return True
            p["frame_counter"] = p["frames_per_sequence"] - 1
            if p["sequence_counter"] > 0:
                p["sequence_counter"] -= 1
            elif p["flags"] & C.ALP_FLAG_SEQUENCE_INDEFINITE:
                p["sequence_counter"] = CONT_SEQUENCE_START
                p["sequence_underflow"] = CONT_SEQUENCE_START + 1
            else:   # last frame of a finite sequence: projection ends
                self.projecting = False
            return True

    def wait(self):
        self.projecting = False

    def halt(self):
        self.projecting = False

    def close(self):
        self.halt()
