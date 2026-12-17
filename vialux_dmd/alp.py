"""ctypes wrapper for the ViALUX ALP-5.x API on Windows (alp51.dll / alp50.dll).

Verified against the ALP-5.1 Windows header (docs/vendor/alp.h, version 29):
  * functions are __stdcall  -> ctypes.WinDLL
  * `long` / ALP_ID are 32-bit on Windows -> c_int32 / c_uint32
"""
from __future__ import annotations

import ctypes as ct
import os
import platform

import numpy as np

from . import constants as C
from .base import DMDBase

I32, U32 = ct.c_int32, ct.c_uint32
_VERSIONS = ("5.1", "5.0")
_DLL = {"5.1": "alp51.dll", "5.0": "alp50.dll"}

# Exports that can write board EEPROM (I2C) or drive a high-power LED (wrong LED type can
# overload it, per the Quick Start Guide). Blocked so they can never be called from here.
_FORBIDDEN = ("AlpI2CWrite", "AlpLedAlloc", "AlpLedInit", "AlpLedControl", "AlpLedControlEx")


class ALPError(RuntimeError):
    def __init__(self, what: str, code: int):
        self.code = code
        super().__init__(f"{what} failed: {C.ERRORS.get(code, code)}")


def find_dll() -> str:
    """ALP_DLL env var, else the ViALUX registry entry, else the default install folder."""
    if os.environ.get("ALP_DLL"):
        return os.environ["ALP_DLL"]
    if platform.system() != "Windows":
        raise OSError("The real ALP backend needs Windows (x64). Use connect('sim') elsewhere.")
    import winreg
    roots = []
    for v in _VERSIONS:
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, rf"SOFTWARE\ViALUX\ALP-{v}") as k:
                    roots.append((v, winreg.QueryValueEx(k, "Path")[0]))
            except OSError:
                pass
        roots.append((v, rf"C:\Program Files\ALP-{v}"))
    tried = []
    for v, root in roots:
        p = os.path.join(root, f"ALP-{v} API", "x64", _DLL[v])
        tried.append(p)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(
        "alp51.dll not found. Install ALP-5.1 (http://www.vialux.de/support/download/ALP51_install.exe) "
        "or set ALP_DLL to the full path of alp51.dll.\nTried:\n  " + "\n  ".join(tried))


class AlpProjProgress(ct.Structure):
    """tAlpProjProgress from alp.h (AlpProjInquireEx, ALP_PROJ_PROGRESS).

    ALP_ID and `unsigned long` are both 32-bit on Windows, so 9 x uint32 = 36 bytes.
    """
    _fields_ = [("CurrentQueueId", U32), ("SequenceId", U32), ("nWaitingSequences", U32),
                ("nSequenceCounter", U32), ("nSequenceCounterUnderflow", U32),
                ("nFrameCounter", U32), ("nPictureTime", U32), ("nFramesPerSubSequence", U32),
                ("nFlags", U32)]


def _forbidden(name):
    def f(*_a, **_k):
        raise RuntimeError(f"{name} is blocked by vialux_dmd for board safety")
    return f


class ALPDevice(DMDBase):
    """Real hardware via alp51.dll. Use as a context manager so the DMD is always released."""

    def __init__(self, serial: int = C.ALP_DEFAULT, dll: str | None = None):
        if ct.sizeof(ct.c_void_p) != 8:
            raise OSError("Use 64-bit Python (the x64 alp51.dll cannot load into 32-bit Python).")
        self.dll_path = dll or find_dll()
        os.add_dll_directory(os.path.dirname(self.dll_path))
        self._lib = ct.WinDLL(self.dll_path)
        for n in _FORBIDDEN:
            setattr(self._lib, n, _forbidden(n))
        self._dev = U32(C.ALP_INVALID_ID)
        self._seqs: list[U32] = []
        self._chk(self._lib.AlpDevAlloc(I32(serial), I32(C.ALP_DEFAULT), ct.byref(self._dev)), "AlpDevAlloc")
        self.width = self.dev_inquire(C.ALP_DEV_DISPLAY_WIDTH)
        self.height = self.dev_inquire(C.ALP_DEV_DISPLAY_HEIGHT)

    # ---- low level --------------------------------------------------------------------
    @staticmethod
    def _chk(ret: int, what: str):
        if ret != C.ALP_OK:
            raise ALPError(what, ret)

    def dev_inquire(self, kind: int) -> int:
        v = I32(0)
        self._chk(self._lib.AlpDevInquire(self._dev, I32(kind), ct.byref(v)), f"AlpDevInquire({kind})")
        return v.value

    def dev_control(self, kind: int, value: int):
        self._chk(self._lib.AlpDevControl(self._dev, I32(kind), I32(value)), f"AlpDevControl({kind})")

    def proj_inquire(self, kind: int) -> int:
        v = I32(0)
        self._chk(self._lib.AlpProjInquire(self._dev, I32(kind), ct.byref(v)), f"AlpProjInquire({kind})")
        return v.value

    def proj_control(self, kind: int, value: int):
        self._chk(self._lib.AlpProjControl(self._dev, I32(kind), I32(value)), f"AlpProjControl({kind})")

    def seq_control(self, seq: U32, kind: int, value: int):
        self._chk(self._lib.AlpSeqControl(self._dev, seq, I32(kind), I32(value)), f"AlpSeqControl({kind})")

    def seq_inquire(self, seq: U32, kind: int) -> int:
        v = I32(0)
        self._chk(self._lib.AlpSeqInquire(self._dev, seq, I32(kind), ct.byref(v)), f"AlpSeqInquire({kind})")
        return v.value

    # ---- DMDBase ------------------------------------------------------------------------
    def info(self) -> dict:
        t = self.dev_inquire(C.ALP_DEV_DMDTYPE)
        out = {
            "backend": "alp", "dll": self.dll_path,
            "serial": self.dev_inquire(C.ALP_DEVICE_NUMBER),
            "version": self.dev_inquire(C.ALP_VERSION),
            "dmd_type": C.DMD_TYPES.get(t, (f"unknown ({t})",))[0],
            "width": self.width, "height": self.height,
            "free_memory_binary_frames": self.dev_inquire(C.ALP_AVAIL_MEMORY),
            "projecting": self.proj_inquire(C.ALP_PROJ_STATE) == C.ALP_PROJ_ACTIVE,
        }
        for k, name in ((C.ALP_DDC_FPGA_TEMPERATURE, "t_ddc_fpga_C"),
                        (C.ALP_APPS_FPGA_TEMPERATURE, "t_apps_fpga_C"),
                        (C.ALP_PCB_TEMPERATURE, "t_pcb_C")):
            try:
                out[name] = round(self.dev_inquire(k) / 256.0, 2)  # API: 1/256 deg C
            except ALPError:
                pass
        return out

    def play(self, frames, picture_time_us=0, illuminate_time_us=0, bitplanes=1,
             loop=True, repeat=1, trigger_in=False, uninterrupted=False) -> dict:
        frames = self._as_stack(frames)
        n = frames.shape[0]
        self.halt()
        self._free_all()
        seq = U32(0)
        self._chk(self._lib.AlpSeqAlloc(self._dev, I32(bitplanes), I32(n), ct.byref(seq)), "AlpSeqAlloc")
        self._seqs.append(seq)
        if bitplanes == 1:   # 1 bit/pixel packed, bit7 = left-most (8x less USB traffic)
            self.seq_control(seq, C.ALP_DATA_FORMAT, C.ALP_DATA_BINARY_TOPDOWN)
            data = np.ascontiguousarray(np.packbits(frames > 0, axis=2))
            if uninterrupted:
                self.seq_control(seq, C.ALP_BIN_MODE, C.ALP_BIN_UNINTERRUPTED)
        else:                # 8-bit grey, MSB aligned (ALP default)
            data = np.ascontiguousarray(frames.astype(np.uint8))
        self._chk(self._lib.AlpSeqPut(self._dev, seq, I32(0), I32(n), data.ctypes.data_as(ct.c_void_p)), "AlpSeqPut")
        if not loop:
            self.seq_control(seq, C.ALP_SEQ_REPEAT, repeat)
        self.proj_control(C.ALP_PROJ_MODE, C.ALP_SLAVE if trigger_in else C.ALP_MASTER)
        self._chk(self._lib.AlpSeqTiming(self._dev, seq, I32(illuminate_time_us), I32(picture_time_us),
                                         I32(0), I32(0), I32(0)), "AlpSeqTiming")
        start = self._lib.AlpProjStartCont if loop else self._lib.AlpProjStart
        self._chk(start(self._dev, seq), "AlpProjStart")
        return {
            "frames": n,
            "picture_time_us": self.seq_inquire(seq, C.ALP_PICTURE_TIME),
            "illuminate_time_us": self.seq_inquire(seq, C.ALP_ILLUMINATE_TIME),
            "min_picture_time_us": self.seq_inquire(seq, C.ALP_MIN_PICTURE_TIME),
        }

    def progress(self) -> dict:
        p = AlpProjProgress()
        self._chk(self._lib.AlpProjInquireEx(self._dev, I32(C.ALP_PROJ_PROGRESS), ct.byref(p)),
                  "AlpProjInquireEx(ALP_PROJ_PROGRESS)")
        return {
            "sequence_counter": p.nSequenceCounter,
            "sequence_underflow": p.nSequenceCounterUnderflow,
            "frame_counter": p.nFrameCounter,
            "frames_per_sequence": p.nFramesPerSubSequence,
            "picture_time_us": p.nPictureTime,
            "waiting_sequences": p.nWaitingSequences,
            "flags": p.nFlags,
        }

    def wait(self):
        self._chk(self._lib.AlpProjWait(self._dev), "AlpProjWait")

    def halt(self):
        self._lib.AlpProjHalt(self._dev)

    def _free_all(self):
        for s in self._seqs:
            self._lib.AlpSeqFree(self._dev, s)
        self._seqs.clear()

    def close(self):
        if self._dev.value != C.ALP_INVALID_ID:
            self.halt()
            self._free_all()
            self._lib.AlpDevHalt(self._dev)
            self._lib.AlpDevFree(self._dev)
            self._dev = U32(C.ALP_INVALID_ID)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass
