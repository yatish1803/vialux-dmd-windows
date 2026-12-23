# vialux-dmd-windows

Python control of a **ViALUX V-650L02** (DLP650LNIR, 1280 × 800, V5095 controller) on **Windows**,
using ViALUX's official **ALP-5.1** API (`alp51.dll`).

Also works for other ALP-5.x V-Modules (DLP9000 etc.): the size is read from the device.

## 1. One-time setup (Windows PC, x86-64)
1. **Install ALP-5.1** (USB driver + `alp51.dll`):
   <http://www.vialux.de/support/download/ALP51_install.exe>
2. Connect the V-Module with the supplied **USB 3** cable directly to a USB 3 port (no hub), then switch on 24 V.
   Check it works in ViALUX **EasyProj**, then **close EasyProj** (only one program can use the DMD).
3. **Install 64-bit Python 3.10+** from python.org (tick *Add python.exe to PATH*).
4. Open this folder in **VS Code** → install the recommended Python extension when asked.
5. Double-click **`setup.bat`**. It creates `.venv`, installs `numpy pillow pytest`, and runs the hardware-free tests (all should pass).
6. In VS Code: `Ctrl+Shift+P` → *Python: Select Interpreter* → `.venv`.

If the DLL isn't found automatically, set it once in the terminal:
```bat
set ALP_DLL=C:\Program Files\ALP-5.1\ALP-5.1 API\x64\alp51.dll
```

## 2. First run (laser OFF or blocked)
```bat
python examples\01_info.py
```
Expected: `dmd_type  DLP650LNIR WXGA S450`, `width 1280`, `height 800`, and temperatures.

## 3. Examples
Run from the terminal, or from VS Code's **Run and Debug** panel (all are pre-configured in `.vscode/launch.json`).
Add `--sim` to any example to run it without hardware.

| File | What it does |
|---|---|
| `examples/01_info.py` | Connect, print DMD type, size, serial, temperatures, free memory |
| `examples/02_all_on_off.py` | Toggle all mirrors ON / OFF with Enter |
| `examples/03_pattern_gallery.py` | Step through test patterns and full-chip square/circle raster scans; saves frames as PNG |
| `examples/04_show_image.py` | Display your own 1280 × 800 image (binary or 8-bit grey) |
| `examples/05_sequence.py` | Loop a sequence (4-step phase-shifted grating) at a chosen frame time |
| `examples/06_grating_scan.py` | Scan grating period and angle for diffraction-order measurements. Logs a CSV |
| `examples/07_external_trigger.py` | Advance frames on an external trigger edge (ALP_SLAVE) |
| `examples/08_lee_hologram.py` | Binary Lee hologram: vortex or lens phase in the +1 order |
| `examples/09_trigger_logger.py` | Log every external trigger the DMD accepts: live window (flashing light, count, rate, timeline, table), terminal lines and a CSV. `--no-gui` for terminal only |
| `examples/10_repl.py` | Interactive REPL for ON/OFF, frequency-based blinking, square/circle scans, and more (`help` for commands) |
| `examples/11_shape_scan.py` | Raster-scan the full chip with one HCF-sized square or circle at a time |

### Logging external triggers (example 09)
In `ALP_SLAVE` mode every accepted edge on TRIGGER_IN (X1 pin 7, GND pin 10) shows one frame. Example 09
polls the board's frame counter (`dmd.progress()`) and turns each change into a timestamped event.
- **Wiring:** TRIGGER_IN is a logic input at the J1 voltage (2.5 V or 5 V), with a pull-up and a Schmitt trigger.
  Drive it from a comparator powered at that voltage, not straight from a photodiode. Common GND. Not hot-plug.
- **Picture time = minimum spacing between edges.** Edges closer together are ignored by the board
  and cannot be logged. Set it with `--picture-time-us` (default 33334 µs = 30 Hz).
- **Timestamps are PC-side** (about 1 ms; the window shows the achieved poll rate). For µs timing, record
  SYNCH_OUT (X1 pin 8), which pulses once per accepted edge in slave mode.
- In your own script: `TriggerMonitor(dmd).start()` from `vialux_dmd.triggers`, right after `dmd.play(..., trigger_in=True)`.

## 4. Command line (`dmd.py`)
```bat
python dmd.py info
python dmd.py on
python dmd.py off
python dmd.py checker --period 1
python dmd.py stripes --period 8 --angle 45
python dmd.py circle --radius 150
python dmd.py annulus --r-in 100 --r-out 120
python dmd.py crosshair
python dmd.py grid --pitch 100
python dmd.py image mask.png
python dmd.py image photo.png --grey 8
python dmd.py seq .\frames --pt 1000
python dmd.py --sim stripes --period 8 --save preview.png
```
The pattern is shown until you press **Enter**; then the DMD is halted and released.

## 5. Use it in your own script
```python
from vialux_dmd import connect, patterns as pt

with connect() as dmd:                       # connect("sim") = no hardware
    print(dmd.info())
    dmd.show(pt.stripes(period=8, angle_deg=45))      # one static binary pattern
    dmd.play([pt.quadrant(i) for i in range(4)],      # sequence, 1 ms per frame, looped
             picture_time_us=1000)
    dmd.play(grey_frames, bitplanes=8)                # uint8 grey frames (PWM)
    input("Enter to stop")
# leaving the `with` block halts the DMD and frees it
```
Patterns in `vialux_dmd/patterns.py`: `solid, checkerboard, rect, circle, annulus, stripes,
phase_shifted_stripes, lee_hologram, crosshair, spot_grid, scan, quadrant, text_label, from_image, save_png`.
`scan("square")` and `scan("circle")` return raster frame sequences; spot side/diameter is the HCF of the chip dimensions (160 mirrors on a 1280 × 800 DMD).

## Repo layout
```
vialux_dmd/        library
  alp.py           ctypes wrapper of alp51.dll (Windows x64)
  constants.py     ALP constants (checked against a local vendor header when available)
  patterns.py      pattern generators (uint8 0/1, shape H x W)
  base.py          common API: show / play / halt / info / progress / all_on / all_off
  sim.py           simulator backend (same API, no hardware; trigger() fakes an input edge)
  triggers.py      count accepted trigger edges from the progress counters (TriggerMonitor)
examples/          numbered, runnable examples (output/ is git-ignored)
tests/             hardware-free tests (pytest)
docs/vendor/       optional local-only ViALUX API header and reference docs (not committed)
dmd.py             command line
setup.bat          one-time setup
```

## Safety and good practice
- **Laser off/blocked** for the first runs; a crash or USB disconnect can leave the mirrors parked flat, sending light in an unplanned direction.
- **Never run the ViALUX firmware update utility** unless ViALUX tells you to.
- **LED and EEPROM-write functions are blocked** in this library (`AlpLedAlloc/Init/Control`, `AlpI2CWrite`): a wrong LED type can overload a ViALUX LED, and you don't need them for patterns.
- Only one program can hold the DMD. Close EasyProj / AlpDemo first, and always use `with connect() as dmd:` so it is released even on errors.
- Stop order: halt the pattern → close the program → 24 V off → unplug USB.
- Images are **never resized**: every pixel is one mirror. Wrong-sized images are rejected.

## Troubleshooting
| Error | Fix |
|---|---|
| `alp51.dll not found` | Install ALP-5.1, or `set ALP_DLL=...\x64\alp51.dll` |
| `Use 64-bit Python` | Install 64-bit Python and recreate `.venv` |
| `ALP_NOT_ONLINE (1001)` | Not connected/powered, or another program (EasyProj) holds it |
| `ALP_NOT_READY (1004)` | Device already allocated; close other ALP programs, or power cycle |
| `ALP_ERROR_COMM (1011)` | USB problem: use a direct USB 3 port and the supplied cable, then power cycle |
| `ALP_FIRMWARE_VERSION (1025)` | Board firmware older than the API; contact dlp@vialux.de |
| `ALP_MEMORY_FULL (1007)` | Sequence too long for on-board memory; check `free_memory_binary_frames` in `info` |

## Status
- Pattern generators, simulator, CLI and all examples are tested on macOS in `--sim` mode (26 pytest tests).
- `alp.py` was written against the ALP-5.1 Windows header and API description. **It has not run on real hardware yet.** Start with `01_info.py`.

## License / third-party files
Code in this repo: MIT (see `LICENSE`).
Optional local files in `docs/vendor/` are © ViALUX GmbH (ALP API header and documentation).
They are git-ignored and will not be present in clones; get the latest versions from <https://www.vialux.de>.
