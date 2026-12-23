"""Binary pattern generators. All return uint8 arrays of 0/1 with shape (H, W).

Default size 1280 x 800 = DLP650LNIR (V-650L02). Pass w=, h= for other DMDs
(e.g. DLP9000: w=2560, h=1600). Coordinates: x = column (0 = left), y = row (0 = top).
"""
from __future__ import annotations

import math

import numpy as np

W, H = 1280, 800


def _xy(w, h):
    return np.meshgrid(np.arange(w, dtype=np.float64), np.arange(h, dtype=np.float64))


# ---- basics -----------------------------------------------------------------------------
def solid(on: bool = True, w: int = W, h: int = H) -> np.ndarray:
    """All mirrors ON (1) or OFF (0)."""
    return np.full((h, w), int(on), np.uint8)


def checkerboard(period: int = 1, w: int = W, h: int = H) -> np.ndarray:
    """Squares of `period` mirrors. period=1 = mirror-level checkerboard (strong diffraction)."""
    x, y = _xy(w, h)
    return (((x // period) + (y // period)) % 2).astype(np.uint8)


def rect(x0: int, y0: int, x1: int, y1: int, w: int = W, h: int = H) -> np.ndarray:
    """ON inside [x0, x1) x [y0, y1)."""
    m = np.zeros((h, w), np.uint8)
    m[y0:y1, x0:x1] = 1
    return m


def circle(radius: float = 200, cx: float | None = None, cy: float | None = None,
           invert: bool = False, w: int = W, h: int = H) -> np.ndarray:
    """Filled disc (aperture). invert=True -> ON outside (beam block)."""
    x, y = _xy(w, h)
    cx = (w - 1) / 2 if cx is None else cx
    cy = (h - 1) / 2 if cy is None else cy
    m = (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2
    return (m ^ invert).astype(np.uint8)


def annulus(r_in: float, r_out: float, cx: float | None = None, cy: float | None = None,
            w: int = W, h: int = H) -> np.ndarray:
    """Ring aperture (e.g. Bessel-beam generation in the Fourier plane)."""
    return circle(r_out, cx, cy, w=w, h=h) & (1 - circle(r_in, cx, cy, w=w, h=h))


# ---- gratings ---------------------------------------------------------------------------
def stripes(period: float = 8, duty: float = 0.5, angle_deg: float = 0.0, phase: float = 0.0,
            w: int = W, h: int = H) -> np.ndarray:
    """Binary grating. period in mirrors, angle 0 = vertical lines, phase in periods (0..1)."""
    x, y = _xy(w, h)
    a = np.deg2rad(angle_deg)
    u = (x * np.cos(a) + y * np.sin(a)) / period + phase
    return ((u % 1.0) < duty).astype(np.uint8)


def phase_shifted_stripes(period: float = 16, steps: int = 4, angle_deg: float = 0.0,
                          w: int = W, h: int = H) -> np.ndarray:
    """Stack (steps, H, W) of the same grating shifted by 1/steps period (phase-shifting)."""
    return np.stack([stripes(period, 0.5, angle_deg, k / steps, w, h) for k in range(steps)])


def lee_hologram(amplitude: np.ndarray | float = 1.0, phase: np.ndarray | float = 0.0,
                 period: float = 8, angle_deg: float = 45.0, w: int = W, h: int = H) -> np.ndarray:
    """Binary Lee hologram: encodes a complex field into the +1 order of a carrier grating.

    amplitude: 0..1 (array (H, W) or scalar) -> local duty cycle via arcsin.
    phase: radians (array or scalar) -> local fringe shift.
    Select the +1 order with an iris in the Fourier plane.
    """
    x, y = _xy(w, h)
    a = np.deg2rad(angle_deg)
    carrier = 2 * np.pi * (x * np.cos(a) + y * np.sin(a)) / period
    amp = np.clip(np.broadcast_to(amplitude, (h, w)), 0, 1)
    q = np.arcsin(amp) / np.pi  # half-width of the ON window, in periods
    return (np.cos(carrier - np.broadcast_to(phase, (h, w))) >= np.cos(np.pi * q)).astype(np.uint8)


# ---- alignment / calibration --------------------------------------------------------------
def crosshair(thickness: int = 3, w: int = W, h: int = H) -> np.ndarray:
    """Centre cross + 1-mirror border: find the DMD centre and edges on a camera."""
    m = np.zeros((h, w), np.uint8)
    cx, cy, t = w // 2, h // 2, thickness // 2
    m[cy - t:cy + t + 1, :] = 1
    m[:, cx - t:cx + t + 1] = 1
    m[0, :] = m[-1, :] = m[:, 0] = m[:, -1] = 1
    return m


def spot_grid(pitch: int = 100, size: int = 4, w: int = W, h: int = H) -> np.ndarray:
    """Square spots of `size` mirrors every `pitch` mirrors (distortion / magnification check)."""
    m = np.zeros((h, w), np.uint8)
    for y0 in range(pitch // 2, h, pitch):
        for x0 in range(pitch // 2, w, pitch):
            m[y0 - size // 2:y0 + (size + 1) // 2, x0 - size // 2:x0 + (size + 1) // 2] = 1
    return m


def scan(shape: str = "square", w: int = W, h: int = H) -> np.ndarray:
    """Stack a raster scan of square or circular spots across the chip.

    Each spot's side length or diameter is gcd(w, h), so the chip is split into
    an exact grid and scanned left-to-right, then top-to-bottom. Returns (N, H, W).
    """
    if shape not in ("square", "circle"):
        raise ValueError("shape must be 'square' or 'circle'")
    if w <= 0 or h <= 0:
        raise ValueError("chip dimensions must be positive")

    size = math.gcd(w, h)
    columns, rows = w // size, h // size
    frames = np.zeros((columns * rows, h, w), np.uint8)
    if shape == "circle":
        y, x = np.ogrid[:size, :size]
        center = (size - 1) / 2
        circle_mask = ((x - center) ** 2 + (y - center) ** 2 <= (size / 2) ** 2)

    frame_index = 0
    for row in range(rows):
        y0 = row * size
        for column in range(columns):
            x0 = column * size
            cell = frames[frame_index, y0:y0 + size, x0:x0 + size]
            if shape == "square":
                cell[:] = 1
            else:
                cell[:] = circle_mask
            frame_index += 1
    return frames


def quadrant(index: int, w: int = W, h: int = H) -> np.ndarray:
    """One quadrant ON: 0 = top-left, 1 = top-right, 2 = bottom-left, 3 = bottom-right."""
    m = np.zeros((h, w), np.uint8)
    ys = slice(0, h // 2) if index < 2 else slice(h // 2, h)
    xs = slice(0, w // 2) if index % 2 == 0 else slice(w // 2, w)
    m[ys, xs] = 1
    return m


def text_label(text: str, w: int = W, h: int = H, scale: int = 8) -> np.ndarray:
    """Large text (needs Pillow). Handy to check image orientation through the optics."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("L", (w // scale, h // scale), 0)
    ImageDraw.Draw(img).text((2, 2), text, fill=255, font=ImageFont.load_default())
    return (np.asarray(img.resize((w, h), Image.NEAREST)) > 127).astype(np.uint8)


# ---- files --------------------------------------------------------------------------------
def from_image(path: str, threshold: int = 128, binary: bool = True,
               w: int = W, h: int = H) -> np.ndarray:
    """Load an image exactly as stored (no resampling). Must already be w x h pixels.

    binary=True -> 0/1 by threshold. binary=False -> uint8 grey (for bitplanes=8).
    """
    from PIL import Image
    a = np.asarray(Image.open(path).convert("L"))
    if a.shape != (h, w):
        raise ValueError(f"{path}: {a.shape[1]}x{a.shape[0]} px, DMD needs {w}x{h} (not resampled on purpose)")
    return (a >= threshold).astype(np.uint8) if binary else a


def save_png(pattern: np.ndarray, path: str) -> None:
    """Save a 0/1 or grey pattern as PNG (0/1 is scaled to 0/255 for viewing)."""
    from PIL import Image
    p = np.asarray(pattern)
    Image.fromarray((p * 255).astype(np.uint8) if p.max() <= 1 else p.astype(np.uint8)).save(path)
