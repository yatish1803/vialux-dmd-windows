"""ALP API constants.

Values transcribed from "ALP-4.3 API description.pdf", chapter 5.3 (Constant values),
cross-checked against ALP4lib 1.1.0 (which targets ALP 4.x and 5.x). ALP-5.x keeps
these numeric values; only new features add constants.
"""

ALP_DEFAULT = 0
ALP_ENABLE = 1
ALP_INVALID_ID = 0xFFFFFFFF

# --- return codes -----------------------------------------------------------
ALP_OK = 0
ERRORS = {
    1001: "ALP_NOT_ONLINE: device not found / not ready",
    1002: "ALP_NOT_IDLE: device busy",
    1003: "ALP_NOT_AVAILABLE: id not valid",
    1004: "ALP_NOT_READY: device already allocated / busy",
    1005: "ALP_PARM_INVALID: parameter out of range",
    1006: "ALP_ADDR_INVALID: user data access not valid",
    1007: "ALP_MEMORY_FULL: not enough on-board memory",
    1008: "ALP_SEQ_IN_USE: sequence is being displayed",
    1009: "ALP_HALTED: interrupted by AlpDevHalt",
    1010: "ALP_ERROR_INIT: initialisation error",
    1011: "ALP_ERROR_COMM: USB communication error",
    1012: "ALP_DEVICE_REMOVED: device was disconnected",
    1013: "ALP_NOT_CONFIGURED: FPGA not configured",
    1014: "ALP_LOADER_VERSION: update ALP drivers and restart the device",
    1018: "ALP_ERROR_POWER_DOWN: waking up from power-down failed",
    1019: "ALP_DRIVER_VERSION: driver version mismatch",
    1020: "ALP_SDRAM_INIT: SDRAM initialisation failed",
}

# --- device inquire / control (AlpDevInquire, AlpDevControl) ----------------
ALP_DEVICE_NUMBER = 2000
ALP_VERSION = 2001
ALP_AVAIL_MEMORY = 2003
ALP_SYNCH_POLARITY = 2004
ALP_TRIGGER_EDGE = 2005
ALP_LEVEL_HIGH = 2006
ALP_LEVEL_LOW = 2007
ALP_EDGE_FALLING = 2008
ALP_EDGE_RISING = 2009
ALP_USB_CONNECTION = 2016
ALP_DEV_DMDTYPE = 2021
ALP_DDC_FPGA_TEMPERATURE = 2050   # 1/256 °C
ALP_APPS_FPGA_TEMPERATURE = 2051  # 1/256 °C
ALP_PCB_TEMPERATURE = 2052        # 1/256 °C
ALP_DEV_DISPLAY_HEIGHT = 2057
ALP_DEV_DISPLAY_WIDTH = 2058
ALP_PWM_LEVEL = 2063
ALP_DEV_DMD_MODE = 2064
ALP_DMD_RESUME = 0
ALP_DMD_POWER_FLOAT = 1

DMD_TYPES = {
    1: ("XGA", 1024, 768),
    3: ("DLP9500 1080p", 1920, 1080),
    4: ("DLP7000 XGA", 1024, 768),
    6: ("XGA 0.55X", 1024, 768),
    7: ("DLP9600 WUXGA", 1920, 1200),
    8: ("DLP9000 WQXGA 400 MHz", 2560, 1600),
    9: ("DLP9000X WQXGA 480 MHz", 2560, 1600),
    10: ("DLP6500 1080p FLQ", 1920, 1080),
    11: ("DLP6500 1080p S600", 1920, 1080),
    12: ("DLP650LNIR WXGA S450", 1280, 800),
    255: ("disconnected", 0, 0),
}

# --- sequence inquire / control (AlpSeqInquire, AlpSeqControl) --------------
ALP_SEQ_REPEAT = 2100
ALP_FIRSTFRAME = 2101
ALP_LASTFRAME = 2102
ALP_BITNUM = 2103
ALP_BIN_MODE = 2104
ALP_BIN_NORMAL = 2105
ALP_BIN_UNINTERRUPTED = 2106
ALP_DATA_FORMAT = 2110
ALP_DATA_MSB_ALIGN = 0
ALP_DATA_LSB_ALIGN = 1
ALP_DATA_BINARY_TOPDOWN = 2   # packed 1 bit/pixel, bit7 = left-most, top row first
ALP_DATA_BINARY_BOTTOMUP = 3
ALP_BITPLANES = 2200
ALP_PICNUM = 2201
ALP_PICTURE_TIME = 2203
ALP_ILLUMINATE_TIME = 2204
ALP_SYNCH_DELAY = 2205
ALP_SYNCH_PULSEWIDTH = 2206
ALP_TRIGGER_IN_DELAY = 2207
ALP_MAX_SYNCH_DELAY = 2209
ALP_MAX_TRIGGER_IN_DELAY = 2210
ALP_MIN_PICTURE_TIME = 2211
ALP_MIN_ILLUMINATE_TIME = 2212
ALP_MAX_PICTURE_TIME = 2213
ALP_ON_TIME = 2214
ALP_OFF_TIME = 2215

# --- projection inquire / control (AlpProjInquire, AlpProjControl) ----------
ALP_PROJ_MODE = 2300
ALP_MASTER = 2301
ALP_SLAVE = 2302
ALP_PROJ_STATE = 2400
ALP_PROJ_ACTIVE = 1200
ALP_PROJ_IDLE = 1201
ALP_PROJ_INVERSION = 2306
ALP_PROJ_UPSIDE_DOWN = 2307
ALP_PROJ_STEP = 2329
ALP_PROJ_WAIT_UNTIL = 2323
ALP_PROJ_WAIT_PIC_TIME = 0
ALP_PROJ_WAIT_ILLU_TIME = 1
ALP_PROJ_PROGRESS = 2318          # AlpProjInquireEx -> tAlpProjProgress

# tAlpProjProgress::nFlags (bit mask)
ALP_FLAG_QUEUE_IDLE = 1
ALP_FLAG_SEQUENCE_ABORTING = 2
ALP_FLAG_SEQUENCE_INDEFINITE = 4
ALP_FLAG_FRAME_FINISHED = 8

NAMES = {k: v for k, v in globals().items() if k.startswith("ALP_") and isinstance(v, int)}
