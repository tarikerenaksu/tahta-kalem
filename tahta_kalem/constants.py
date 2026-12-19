"""Exact constants, enums, color tables, ink sizes, hitboxes, and physics
parameters for TahtaKalem interactive whiteboard.
"""

from enum import IntEnum
from typing import Dict, List, Tuple


class PenStyle(IntEnum):
    MARKER = 0        # Tahta Kalemi
    STYLOGRAPH = 1    # Kesik Uçlu Kalem
    HIGHLIGHTER = 2   # Fosforlu Kalem


class DrawState(IntEnum):
    PEN = 0
    ERASER = 1
    LINE = 3
    DASH_LINE = 4
    ARROW = 5
    RECTANGLE = 6
    ELLIPSE = 7
    TRIANGLE = 8
    NO_PEN = 9
    CURTAIN = 10
    LASER = 11


class GestureDirection(IntEnum):
    ABSENT = 0
    LEFT = 1
    RIGHT = 2
    UP = 3
    DOWN = 4


# Pen style Turkish display names
PEN_STYLE_NAMES: Dict[PenStyle, str] = {
    PenStyle.MARKER: "Tahta Kalemi",
    PenStyle.STYLOGRAPH: "Kesik Uçlu Kalem",
    PenStyle.HIGHLIGHTER: "Fosforlu Kalem",
}

# ShapeSize mapping for InkSize 1..6
INK_TO_SHAPE_SIZE: Dict[int, int] = {
    1: 1,
    2: 2,
    3: 3,
    4: 5,
    5: 10,
    6: 22,
}

# Ink (width, height) per PenStyle and InkSize (1..6)
# Ink dimensions per pen style:
# Marker (0): Ellipse, Identity
# Stylograph (1): Ellipse, rotated 45 deg (fine calligraphic nib: 0.75x2.25 .. 8x35)
# Highlighter (2): Rectangle, IsHighlighter=True (broad highlighter: 5x10 .. 30x60)
INK_DIMENSIONS: Dict[PenStyle, Dict[int, Tuple[float, float]]] = {
    PenStyle.MARKER: {
        1: (1.0, 1.0),
        2: (2.0, 2.0),
        3: (3.0, 3.0),
        4: (5.0, 5.0),
        5: (10.0, 10.0),
        6: (22.0, 22.0),
    },
    PenStyle.STYLOGRAPH: {
        1: (0.75, 2.25),
        2: (1.25, 3.75),
        3: (1.75, 6.0),
        4: (2.25, 9.0),
        5: (5.0, 20.0),
        6: (8.0, 35.0),
    },
    PenStyle.HIGHLIGHTER: {
        1: (5.0, 10.0),
        2: (8.0, 16.0),
        3: (11.0, 22.0),
        4: (14.0, 28.0),
        5: (20.0, 40.0),
        6: (30.0, 60.0),
    },
}

# Preset colors (A, R, G, B) per PenStyle and ColorNo (1..6)
PRESET_COLORS: Dict[PenStyle, Dict[int, Tuple[int, int, int, int]]] = {
    PenStyle.MARKER: {
        1: (255, 255, 0, 0),      # Red
        2: (255, 0, 0, 255),      # Blue
        3: (255, 0, 110, 0),      # Green
        4: (255, 255, 115, 0),    # Orange
        5: (255, 0, 0, 0),        # Black
        6: (255, 255, 255, 255),  # White
    },
    PenStyle.STYLOGRAPH: {
        1: (255, 230, 27, 27),    # Red (#FFE61B1B)
        2: (255, 0, 0, 157),      # Blue (#FF00009D)
        3: (255, 0, 110, 0),      # Green (#FF006E00)
        4: (255, 255, 152, 0),    # Orange (#FFFF9800)
        5: (255, 20, 20, 20),     # Black (#FF141414)
        6: (255, 255, 255, 255),  # White
    },
    PenStyle.HIGHLIGHTER: {
        1: (255, 255, 0, 255),    # Red/Magenta (#FFFF00FF)
        2: (255, 1, 255, 255),    # Cyan/Blue (#FF01FFFF)
        3: (255, 0, 255, 1),      # Green (#FF00FF01)
        4: (255, 255, 255, 1),    # Yellow (#FFFFFF01)
        5: (255, 0, 0, 0),        # Black
        6: (255, 255, 255, 255),  # White
    },
}

# ColorSelector 6x4 Cartela (R, G, B) swatches
COLOR_SELECTOR_COLS: List[Tuple[int, int]] = [(23, 53), (53, 83), (83, 113), (113, 143)]
COLOR_SELECTOR_ROWS: List[Tuple[int, int]] = [(16, 51), (51, 81), (81, 111), (111, 141), (141, 171), (171, 205)]
COLOR_SELECTOR_GRID: List[List[Tuple[int, int, int]]] = [
    [(94, 124, 139), (136, 196, 64), (28, 230, 0), (246, 64, 44)],
    [(157, 157, 157), (204, 221, 30), (70, 175, 74), (235, 20, 96)],
    [(88, 89, 91), (255, 236, 22), (0, 150, 135), (156, 26, 177)],
    [(122, 85, 71), (255, 193, 0), (0, 187, 213), (96, 0, 128)],
    [(142, 86, 46), (255, 152, 0), (16, 147, 245), (102, 51, 185)],
    [(255, 85, 5), (230, 27, 27), (0, 77, 230), (61, 77, 183)],
]

# Eraser presets (width, height, rotation_deg=170.0)
ERASER_SIZES: Dict[int, Tuple[int, int]] = {
    1: (20, 32),
    2: (50, 83),
    3: (100, 160),
    4: (180, 288),
}
GESTURE_ERASER_SIZE: Tuple[int, int] = (62, 103)
ERASER_ANGLE_DEG: float = 170.0

# DashLine dash/gap unit length keyed by ShapeSize (dash/gap unit length per shape size)
DASH_LENGTH_BY_SHAPE_SIZE: Dict[int, int] = {
    1: 5,
    2: 10,
    3: 15,
    5: 20,
    10: 25,
    22: 35,
}

# Arrowhead (angle_offset_deg, barb_length_px) keyed by ShapeSize (arrowhead angle and barb length per shape size)
ARROW_PARAMS_BY_SHAPE_SIZE: Dict[int, Tuple[float, float]] = {
    1: (25.0, 14.0),
    2: (23.0, 17.0),
    3: (24.0, 20.0),
    5: (25.0, 30.0),
    10: (30.0, 40.0),
    22: (35.0, 70.0),
}

# Toolbar / Menu geometry constants (toolbar layout geometry)
TOOLBAR_CANVAS_WIDTH = 400
TOOLBAR_BORDER_LEFT = 177
TOOLBAR_BORDER_TOP = 10
TOOLBAR_BORDER_WIDTH = 46
TOOLBAR_MINIMIZED_HEIGHT = 76
TOOLBAR_EXPANDED_BASE_HEIGHT = 223
TOOLBAR_ICON_SIZE = 42
TOOLBAR_TITLEBAR_HEIGHT = 30
TOOLBAR_SUBMENU_FLIP_OFFSET = 470
MAX_FAVOURITES = 20

# Size selection ring positions inside GridSubMenuPenRight / Left
SIZE_RING_GEOMETRY: Dict[int, Tuple[int, int, int, int, str]] = {
    1: (16, 113, 15, 15, "size1selection.png"),
    2: (32, 112, 18, 17, "size2selection.png"),
    3: (50, 110, 20, 20, "size3selection.png"),
    4: (70, 108, 25, 23, "size4selection.png"),
    5: (94, 106, 27, 26, "size5selection.png"),
    6: (121, 105, 30, 28, "size6selection.png"),
}

# Pen main toolbar icon filenames per (PenStyle, ColorNo)
# ColorNo 7 = colorful (cartela), 0 = NoPen
PEN_ICON_FILES: Dict[PenStyle, Dict[int, str]] = {
    PenStyle.MARKER: {
        1: "markerred.png",
        2: "markerblue.png",
        3: "markergreen.png",
        4: "markerorange.png",
        5: "markerblack.png",
        6: "markerwhite.png",
        7: "markercolorful.png",
        0: "markernopen.png",
    },
    PenStyle.STYLOGRAPH: {
        1: "stylographred.png",
        2: "stylographblue.png",
        3: "stylographgreen.png",
        4: "stylographorange.png",
        5: "stylographblack.png",
        6: "stylographwhite.png",
        7: "stylographcolorful.png",
        0: "stylographnopen.png",
    },
    PenStyle.HIGHLIGHTER: {
        1: "highlighterred.png",
        2: "highlighterblue.png",
        3: "highlightergreen.png",
        4: "highlighterorange.png",
        5: "highlighterblack.png",
        6: "highlighterwhite.png",
        7: "highlightercolorful.png",
        0: "highlighternopen.png",
    },
}

# Submenu background images per PenStyle and side
PEN_SUBMENU_FILES: Dict[PenStyle, Tuple[str, str]] = {
    PenStyle.MARKER: ("submenumarkerright.png", "submenumarkerleft.png"),
    PenStyle.STYLOGRAPH: ("submenustylographright.png", "submenustylographleft.png"),
    PenStyle.HIGHLIGHTER: ("submenuhighlighterright.png", "submenuhighlighterleft.png"),
}

# Gesture quadrant icons & wedge colors per PenStyle
# Tuple: (left_icon, left_rgb, up_icon, up_rgb, right_icon, right_rgb, down_icon, down_rgb)
GESTURE_THEME: Dict[PenStyle, dict] = {
    PenStyle.MARKER: {
        "left": ("gesturemarkerred.png", (255, 0, 0)),
        "up": ("gesturemarkerblack.png", (20, 20, 20)),
        "right": ("gesturemarkerblue.png", (0, 0, 255)),
        "down": ("gestureeraser.png", (13, 148, 136)),
    },
    PenStyle.STYLOGRAPH: {
        "left": ("gesturestylographred.png", (230, 27, 27)),
        "up": ("gesturestylographblack.png", (20, 20, 20)),
        "right": ("gesturestylographblue.png", (0, 0, 157)),
        "down": ("gestureeraser.png", (13, 148, 136)),
    },
    PenStyle.HIGHLIGHTER: {
        "left": ("gesturehighlighterred.png", (255, 0, 255)),
        "up": ("gesturehighlighteryellow.png", (255, 255, 1)),
        "right": ("gesturehighlighterblue.png", (1, 255, 255)),
        "down": ("gestureeraser.png", (13, 148, 136)),
    },
}

# All 46 favorite tags -> icon filename (bundled icon filenames)
FAV_ICON_FILES: Dict[str, str] = {
    "MarkerRed": "favmarkerred.png",
    "MarkerBlue": "favmarkerblue.png",
    "MarkerGreen": "favmarkergreen.png",
    "MarkerOrange": "favmarkerorange.png",
    "MarkerBlack": "favmarkerblack.png",
    "MarkerWhite": "favmarkerwhite.png",
    "MarkerColorFul": "favmarkercolorful.png",
    "MarkerNoPen": "favmarkernopen.png",
    "StylographRed": "favstylographred.png",
    "StylographBlue": "favstylographblue.png",
    "StylographGreen": "favstylographgreen.png",
    "StylographOrange": "favstylographorange.png",
    "StylographBlack": "favstylographblack.png",
    "StylographWhite": "favstylographwhite.png",
    "StylographColorFul": "favstylographcolorful.png",
    "StylographNoPen": "favstylographnopen.png",
    "HighlighterRed": "favhighlighterred.png",
    "HighlighterBlue": "favhighlighterblue.png",
    "HighlighterGreen": "favhighlightergreen.png",
    "HighlighterYellow": "favhighlighteryellow.png",
    "HighlighterBlack": "favhighlighterblack.png",
    "HighlighterWhite": "favhighlighterwhite.png",
    "HighlighterColorFul": "favhighlightercolorful.png",
    "HighlighterNoPen": "favhighlighternopen.png",
    "Size1": "favsize1.png",
    "Size2": "favsize2.png",
    "Size3": "favsize3.png",
    "Size4": "favsize4.png",
    "Size5": "favsize5.png",
    "Size6": "favsize6.png",
    "Undo": "favundo.png",
    "Redo": "favredo.png",
    "Curtain": "favcurtain.png",
    "Eraser1": "faveraser1.png",
    "Eraser2": "faveraser2.png",
    "Eraser3": "faveraser3.png",
    "Eraser4": "faveraser4.png",
    "Line": "favline.png",
    "DashLine": "favdashline.png",
    "Arrow": "favarrow.png",
    "Rectangle": "favrectangle.png",
    "Ellipse": "favellipse.png",
    "Triangle": "favtriangle.png",
    "Library": "favlibrary.png",
    "Background": "favbackground.png",
}

# Physics & Gesture constants (motion physics & gesture thresholds)
FLICK_DAMPING = 0.998
SUMMON_DAMPING = 0.9976
SUMMON_VELOCITY_GAIN = 4.9
REFERENCE_SCREEN_WIDTH = 1920.0
GESTURE_ACTIVATION_RADIUS = 125.0
GESTURE_MAX_OPACITY = 0.85
GESTURE_SHORT_MIN_OPACITY = 0.05
SIDE_ARROW_DOUBLE_CLICK_MS = 1000
SIDE_ARROW_RESHOW_MS = 5000
LONG_PRESS_FAV_MS = 800  # Touch-friendly long-press duration to add/remove favorites (matches touchscreen hold)

# Default Settings (default pen & startup settings)
DEFAULT_PEN_STYLE = PenStyle.STYLOGRAPH
DEFAULT_COLOR_NO = 2
DEFAULT_INK_SIZE = 3
DEFAULT_INK_COLOR = (255, 0, 0, 157)  # #FF00009D
WEB_LINK_URL = "https://github.com/tarikerenaksu/tahta-kalem"
