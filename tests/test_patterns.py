"""Hardware-free tests. Run:  python -m pytest -q   (or VS Code Testing panel)."""
import sys
import time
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


def test_square_scan_raster_tiles_chip():
    frames = pt.scan("square", w=12, h=8)
    assert frames.shape == (6, 8, 12)
    assert np.all(frames.sum(axis=0) == 1)
    assert frames[0, :4, :4].all() and not frames[0, 4:, :].any()


def test_circle_scan_stays_in_raster_cell():
    frames = pt.scan("circle", w=12, h=8)
    occupied = frames.sum(axis=0)
    assert frames.shape == (6, 8, 12)
    assert occupied.max() == 1 and occupied[1, 1] == 1 and occupied[0, 0] == 0


def test_scan_rejects_unknown_shape():
    with pytest.raises(ValueError, match="shape must be"):
        pt.scan("triangle", w=12, h=8)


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
    """Compare constants against the local ALP-5.1 header when available."""
    import re
    header = Path(__file__).resolve().parents[1] / "docs" / "vendor" / "alp.h"
    if not header.is_file():
        pytest.skip("local docs/vendor/alp.h is not available")
    hdr = header.read_text(errors="ignore")
    vendor = {m[0]: int(m[1]) for m in re.findall(r"#define\s+(ALP_[A-Z0-9_]+)\s+(\d+)L?\b", hdr)}
    ours = {k: v for k, v in C.NAMES.items() if k in vendor}
    assert len(ours) > 50
    assert {k: v for k, v in ours.items() if vendor[k] != v} == {}
    assert C.DMD_TYPES[vendor["ALP_DMDTYPE_WXGA_S450"]][1:] == (1280, 800)


# --- trigger logging (ALP_PROJ_PROGRESS) -------------------------------------------------
def test_progress_struct_matches_api_layout():
    """tAlpProjProgress offsets from the ALP-5.1 API description (struct table)."""
    import ctypes as ct
    from vialux_dmd.alp import AlpProjProgress
    assert ct.sizeof(AlpProjProgress) == 36
    assert AlpProjProgress.nSequenceCounter.offset == 12
    assert AlpProjProgress.nSequenceCounterUnderflow.offset == 16
    assert AlpProjProgress.nFrameCounter.offset == 20


def _sim_triggered(frames=4, picture_time_us=1):
    dmd = connect("sim")
    dmd.play([pt.quadrant(i) for i in range(frames)], picture_time_us=picture_time_us,
             trigger_in=True, loop=True)
    return dmd


def test_counter_counts_sim_triggers_and_frames():
    from vialux_dmd.triggers import TriggerCounter
    dmd = _sim_triggered()
    c = TriggerCounter(dmd.progress())
    assert c.update(dmd.progress()) == 0
    for _ in range(6):
        time.sleep(0.001)
        assert dmd.trigger()
    assert c.update(dmd.progress()) == 6 and c.total == 6
    assert [c.frame_index(k) for k in range(1, 7)] == [0, 1, 2, 3, 0, 1]


def test_counter_handles_continuous_wraparound():
    from vialux_dmd.triggers import TriggerCounter, SEQUENCE_CYCLE
    base = {"frames_per_sequence": 4, "flags": C.ALP_FLAG_SEQUENCE_INDEFINITE}
    c = TriggerCounter({**base, "sequence_counter": 0, "frame_counter": 1})
    assert c.update({**base, "sequence_counter": 0, "frame_counter": 0}) == 1
    # counter restarts at 2^20 - 1 / frame 3: exactly one more frame shown
    assert c.update({**base, "sequence_counter": SEQUENCE_CYCLE - 1, "frame_counter": 3}) == 1
    assert c.total == 2 and c.resyncs == 0


def test_counter_ignores_unexplained_jump_and_idle():
    from vialux_dmd.triggers import TriggerCounter
    base = {"frames_per_sequence": 4, "flags": 0}
    c = TriggerCounter({**base, "sequence_counter": 10, "frame_counter": 2})
    assert c.update({**base, "sequence_counter": 500, "frame_counter": 2}) == 0 and c.resyncs == 1
    assert c.update({"frames_per_sequence": 0, "sequence_counter": 0, "frame_counter": 0,
                     "flags": C.ALP_FLAG_QUEUE_IDLE}) == 0
    with pytest.raises(RuntimeError):
        TriggerCounter(connect("sim").progress())


def test_sim_ignores_edges_within_picture_time():
    dmd = _sim_triggered(picture_time_us=1_000_000)
    assert dmd.trigger() and not dmd.trigger()


def test_monitor_reports_events_in_order():
    from vialux_dmd.triggers import TriggerMonitor
    dmd = _sim_triggered()
    mon = TriggerMonitor(dmd, poll_interval_s=0.0002).start()
    try:
        for _ in range(5):
            dmd.trigger()
            time.sleep(0.005)
        deadline = time.time() + 2
        while mon.events.qsize() < 5 and time.time() < deadline:
            time.sleep(0.01)
        evs = [mon.events.get_nowait() for _ in range(mon.events.qsize())]
    finally:
        mon.stop()
    assert [e.n for e in evs] == [1, 2, 3, 4, 5]
    assert [e.frame for e in evs] == [0, 1, 2, 3, 0]
    assert all(b.t >= a.t for a, b in zip(evs, evs[1:])) and mon.error is None
