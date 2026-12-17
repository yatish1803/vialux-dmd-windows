"""Common interface shared by the hardware, simulator and remote backends."""
from __future__ import annotations

import numpy as np


class DMDBase:
    width: int = 1280
    height: int = 800

    # --- to implement ----------------------------------------------------------
    def info(self) -> dict: ...

    def play(self, frames: np.ndarray, picture_time_us: int = 0, illuminate_time_us: int = 0,
             bitplanes: int = 1, loop: bool = True, repeat: int = 1, trigger_in: bool = False,
             uninterrupted: bool = False) -> dict:
        """Upload a stack (N, H, W) and start projection.

        bitplanes=1 : binary frames, any pixel > 0 is ON (packed 1 bit/px on the wire).
        bitplanes=2..8: uint8 grey frames, PWM grey levels (MSB aligned).
        picture_time_us / illuminate_time_us = 0 -> ALP default (30 Hz, max contrast).
        loop=True -> AlpProjStartCont (infinite); else AlpProjStart with `repeat`.
        trigger_in=True -> ALP_SLAVE: each frame advances on an external trigger edge.
        uninterrupted=True -> binary frames with no dark phase between them (ALP_BIN_UNINTERRUPTED).
        """
        ...

    def progress(self) -> dict:
        """Counters of the running sequence (AlpProjInquireEx ALP_PROJ_PROGRESS).

        Keys: sequence_counter (iterations left after the current one), sequence_underflow,
        frame_counter (frames left in the current iteration), frames_per_sequence,
        picture_time_us, waiting_sequences, flags (C.ALP_FLAG_*). The counters count
        down once per displayed frame, updated after the frame's IlluminateTime; over USB
        the reading is already a few ms old. See vialux_dmd.triggers for counting triggers.
        """
        ...

    def wait(self): ...
    def halt(self): ...
    def close(self): ...

    # --- convenience -----------------------------------------------------------
    def show(self, image: np.ndarray, bitplanes: int = 1) -> dict:
        """Show one static image until halt()/next call."""
        return self.play(np.asarray(image)[None], bitplanes=bitplanes, loop=True)

    def all_on(self) -> dict:
        return self.show(np.ones((self.height, self.width), np.uint8))

    def all_off(self) -> dict:
        return self.show(np.zeros((self.height, self.width), np.uint8))

    def _as_stack(self, frames) -> np.ndarray:
        f = np.asarray(frames)
        if f.ndim == 2:
            f = f[None]
        if f.shape[1:] != (self.height, self.width):
            raise ValueError(f"frames must be (N, {self.height}, {self.width}); got {f.shape}")
        return f

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
