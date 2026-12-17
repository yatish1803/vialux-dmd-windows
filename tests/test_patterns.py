"""Hardware-free tests. Run:  python -m pytest -q   (or VS Code Testing panel)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vialux_dmd import connect, patterns as pt  # noqa: E402
from vialux_dmd import constants as C  # noqa: E402

W, H = 1280, 800
ALL = {
    "solid": pt.solid(), "checker": pt.checkerboard(1), "stripes": pt.stripes(8, angle_deg=30),
    "circle": pt.circle(100), "annulus": pt.annulus(50, 80), "crosshair": pt.crosshair(),
    "grid": pt.spot_grid(), "quadrant": pt.quadrant(3), "lee": pt.lee_hologram(1.0, 0.0),
    "rect": pt.rect(10, 20, 30, 40),
}


@pytest.mark.parametrize("name", ALL)
def test_shape_and_binary(name):
    p = ALL[name]
    assert p.shape == (H, W) and p.dtype == np.uint8 and set(np.unique(p)) <= {0, 1}


def test_checkerboard_mirror_level():
    p = pt.checkerboard(1)
    assert p[0, 0] == 0 and p[0, 1] == 1 and p[1, 0] == 1 and p.mean() == 0.5


def test_stripes_period_and_duty():
    p = pt.stripes(8, duty=0.25)
    assert list(p[0, :16]) == [1, 1, 0, 0, 0, 0, 0, 0] * 2


def test_phase_shift_stack():
    s = pt.phase_shifted_stripes(16, 4)
    assert s.shape == (4, H, W) and not np.array_equal(s[0], s[1])


def test_quadrant_orientation():
    assert pt.quadrant(0)[0, 0] == 1 and pt.quadrant(0)[-1, -1] == 0
    assert pt.quadrant(3)[-1, -1] == 1


def test_lee_amplitude_controls_duty():
    lo = pt.lee_hologram(0.2, 0.0).mean()
    hi = pt.lee_hologram(1.0, 0.0).mean()
    assert lo < hi and abs(hi - 0.5) < 0.02  # amplitude 1 -> 50 % duty


def test_packbits_matches_alp_binary_topdown():
    """ALP_DATA_BINARY_TOPDOWN: bit7 of each byte = left-most pixel; 160 bytes per 1280-px row."""
    p = pt.stripes(8)
    packed = np.packbits(p > 0, axis=1)
    assert packed.shape == (H, W // 8) and packed[0, 0] == 0b11110000


def test_sim_roundtrip_exact():
    with connect("sim") as d:
        stack = np.random.default_rng(0).integers(0, 2, (5, H, W), dtype=np.uint8)
        r = d.play(stack, picture_time_us=1000)
        assert r["frames"] == 5 and np.array_equal(d.frames, stack)
        with pytest.raises(ValueError):
            d.play(np.zeros((1, 10, 10)))


def test_from_image_rejects_wrong_size(tmp_path):
    from PIL import Image
    f = tmp_path / "small.png"
    Image.new("L", (100, 100)).save(f)
    with pytest.raises(ValueError):
        pt.from_image(str(f))


def test_save_load_roundtrip(tmp_path):
    f = tmp_path / "c.png"
    pt.save_png(pt.checkerboard(4), str(f))
    assert np.array_equal(pt.from_image(str(f)), pt.checkerboard(4))


def test_constants_match_vendor_header():
    """Every constant we use must equal the value in docs/vendor/alp.h (ALP-5.1)."""
    import re
    hdr = (Path(__file__).resolve().parents[1] / "docs" / "vendor" / "alp.h").read_text(errors="ignore")
    vendor = {m[0]: int(m[1]) for m in re.findall(r"#define\s+(ALP_[A-Z0-9_]+)\s+(\d+)L?\b", hdr)}
    ours = {k: v for k, v in C.NAMES.items() if k in vendor}
    assert len(ours) > 50
    assert {k: v for k, v in ours.items() if vendor[k] != v} == {}
    assert C.DMD_TYPES[vendor["ALP_DMDTYPE_WXGA_S450"]][1:] == (1280, 800)
