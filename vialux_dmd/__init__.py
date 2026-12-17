"""Control a ViALUX V-Module (V-650L02 / DLP650LNIR) from Windows via the ALP-5.x API.

    from vialux_dmd import connect, patterns
    with connect() as dmd:              # real hardware (alp51.dll)
        dmd.show(patterns.checkerboard(8))
    with connect("sim") as dmd:         # no hardware: simulator
        ...
"""
from . import patterns
from .base import DMDBase
from .sim import SimDMD


def connect(target: str = "alp", **kw) -> DMDBase:
    """'alp' -> real DMD via alp51.dll (Windows x64). 'sim' -> simulator."""
    if target == "sim":
        return SimDMD()
    from .alp import ALPDevice
    return ALPDevice(**kw)


__all__ = ["connect", "patterns", "DMDBase", "SimDMD"]
