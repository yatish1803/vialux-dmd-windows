"""Hardware-free simulator with the same API (DLP650LNIR: 1280 x 800).

Use it to develop and test scripts without the DMD. `self.frames` holds exactly what
would have been uploaded, so you can inspect or save it.
"""
from __future__ import annotations

import numpy as np

from .base import DMDBase


class SimDMD(DMDBase):
    def __init__(self, width: int = 1280, height: int = 800):
        self.width, self.height = width, height
        self.frames: np.ndarray | None = None
        self.projecting = False
        self.last_timing: dict = {}

    def info(self) -> dict:
        return {"backend": "sim", "dmd_type": "DLP650LNIR WXGA S450 (simulated)", "serial": 0,
                "width": self.width, "height": self.height, "projecting": self.projecting}

    def play(self, frames, picture_time_us=0, illuminate_time_us=0, bitplanes=1,
             loop=True, repeat=1, trigger_in=False, uninterrupted=False) -> dict:
        f = self._as_stack(frames)
        self.frames = (f > 0).astype(np.uint8) if bitplanes == 1 else f.astype(np.uint8)
        self.projecting = True
        pt = picture_time_us or 33334
        self.last_timing = {"frames": len(f), "picture_time_us": pt,
                            "illuminate_time_us": illuminate_time_us or pt,
                            "min_picture_time_us": None}  # only the real ALP library knows this
        return self.last_timing

    def wait(self):
        self.projecting = False

    def halt(self):
        self.projecting = False

    def close(self):
        self.halt()
