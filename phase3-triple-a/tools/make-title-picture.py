#!/usr/bin/env python3
"""Paint the title picture and pack it for src/title.s.

usage: make-title-picture.py OUT.inc [PREVIEW.png]

Everything is drawn here from arithmetic: the chrome logo, the Earth, the lunar
horizon, the stars and the large lander. No image files are involved.

The picture is 160x152 multicolour pixels, character rows 0-18. Colour 0 is the
black background, so each 4x8 cell gets three colours of its own. OUT.inc holds
three packed streams, the scroll text, and the star cells that may twinkle.
"""
import itertools
import math
import random
import struct
import sys
import zlib

W, H = 160, 152
PALETTE = [
    (0, 0, 0), (255, 255, 255), (104, 55, 43), (112, 164, 178),
    (111, 61, 134), (88, 141, 67), (53, 40, 121), (184, 199, 111),
    (111, 79, 37), (67, 57, 0), (154, 103, 89), (68, 68, 68),
    (108, 108, 108), (154, 210, 132), (108, 94, 181), (149, 149, 149),
]
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


# ------------------------------------------------------------ arithmetic
def clamp(value, low=0.0, high=1.0):
    return low if value < low else high if value > high else value


def smooth(start, end, value):
    t = clamp((value - start) / (end - start))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def lattice(x, y, key=0):
    """Repeatable 0-1 hash."""
    value = (x * 374761393 + y * 668265263 + key * 974711) & 0xFFFFFFFF
    value = ((value ^ (value >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((value ^ (value >> 16)) & 0xFFFF) / 65535


def noise(x, y, key=0):
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u = u * u * (3 - 2 * u)
    v = v * v * (3 - 2 * v)
    top = lattice(i, j, key) + (lattice(i + 1, j, key) - lattice(i, j, key)) * u
    low = lattice(i, j + 1, key) + (lattice(i + 1, j + 1, key) - lattice(i, j + 1, key)) * u
    return top + (low - top) * v


def fractal(x, y, key=0, octaves=5):
    total, weight = 0, 0.5
    for octave in range(octaves):
        total += weight * noise(x, y, key + octave)
        x *= 2.03
        y *= 2.03
        weight *= 0.5
    return total


# ----------------------------------------------------------------- Earth
# Coordinates in the picture are 320x152, so shapes are drawn with square pixels.
EARTH_X, EARTH_Y, EARTH_R = 238, 98, 45
EARTH_COLOURS = (0, 6, 14, 3, 1, 5, 13, 9, 8, 11, 15)


def earth(x, y):
    dx, dy = (x - EARTH_X) / EARTH_R, (y - EARTH_Y) / EARTH_R
    squared = dx * dx + dy * dy
    if squared >= 1:                    # a halo of air on the lit side
        glow = math.exp(-(math.sqrt(squared) - 1) * 13) * 0.62
        glow = glow * clamp(0.55 - dx * 0.6 - dy * 0.7)
        return 60 * glow, 105 * glow, 235 * glow
    z = math.sqrt(1 - squared)
    lit = smooth(-0.02, 0.75, clamp(dx * -0.56 + dy * -0.52 + z * 0.64))
    tilt = 0.5
    across = dx * math.cos(tilt) - dy * math.sin(tilt)
    down = dx * math.sin(tilt) + dy * math.cos(tilt)
    lon, lat = math.atan2(across, z), math.asin(clamp(down, -1, 1))
    land = fractal(lon * 1.7 + 4.3, lat * 1.9 + 8.1, 11)
    cloud = fractal(
        lon * 2.4 + 1.5 * fractal(lon * 2 + 3, lat * 3, 5) + 9,
        lat * 5.2 + 1.2 * fractal(lon * 2, lat * 2 + 7, 6), 23,
    )
    colour = mix((22, 70, 190), (70, 125, 225), smooth(0.35, 0.52, land) * 0.7)
    if land > 0.565:
        colour = mix((70, 130, 60), (150, 115, 70), smooth(0.58, 0.70, land))
    if abs(lat) > 1.15:
        colour = (245, 250, 255)
    colour = mix(colour, (255, 255, 255), smooth(0.49, 0.60, cloud))
    colour = mix(colour, (130, 180, 255), clamp((1 - z) ** 3 * 0.9))
    return tuple(value * (lit * 1.12) for value in colour)


# ------------------------------------------------------------------ Moon
HORIZON = 112.0


def scatter_craters():
    """Craters as (x, z, radius), filed by the unit squares they touch."""
    rng = random.Random(1969)
    craters = []
    for _ in range(420):
        radius = min(0.10 * (rng.random() ** -0.5), 0.8)
        craters.append((rng.uniform(-24, 24), rng.uniform(1.8, 16), radius))
    craters += [
        (-2.1, 3.5, 0.9), (2.7, 3.1, 0.62), (1.1, 5.4, 1.1), (-6.5, 7.0, 1.7),
        (6.6, 6.0, 1.3), (0.3, 2.8, 0.3), (-5.2, 3.9, 0.55), (4.2, 9.5, 1.6),
        (-2.6, 8.3, 1.3), (4.9, 3.7, 0.4),
    ]
    grid = {}
    for crater in craters:
        x, z, reach = crater[0], crater[1], crater[2] * 1.6
        for i in range(math.floor(x - reach), math.floor(x + reach) + 1):
            for j in range(math.floor(z - reach), math.floor(z + reach) + 1):
                grid.setdefault((i, j), []).append(crater)
    return grid


CRATERS = scatter_craters()


def ground(x, z):
    height = 0.20 * fractal(x * 0.7, z * 0.7, 41, 3) + 0.008 * fractal(x * 6, z * 6, 47, 2)
    for cx, cz, radius in CRATERS.get((math.floor(x), math.floor(z)), ()):
        d = math.hypot(x - cx, z - cz) / radius
        if d < 1.6:
            if d < 0.95:
                profile = max(-0.30, -0.50 + 0.62 * (d / 0.95) ** 2.2)
            else:
                profile = 0.12 * math.exp(-((d - 0.95) / 0.22) ** 2)
            height += profile * radius
    return height


def horizon(x):
    bend = (x - 150) / 190
    hills = 5.5 * max(0, fractal(x * 0.028 + 2, 1, 61, 4) - 0.42) * 3.2
    return HORIZON + 5 * bend * bend * 1.6 - hills - 1.3 * fractal(x * 0.16, 3, 67, 3)


def moon(x, y):
    """Brightness of the ground, or None above the horizon."""
    edge = horizon(x)
    if y < edge:
        return None
    z = 2.3 / (max(0, (y - edge) / 42.0) * 0.86 + 0.15)
    across = (x - 160) * 0.0125 * z
    step = 0.012 * z
    here = ground(across, z)
    slope_x = (ground(across + step, z) - here) / step
    slope_z = (ground(across, z + step) - here) / step
    length = math.sqrt(slope_x * slope_x + 1 + slope_z * slope_z)
    light = clamp((-slope_x * -0.74 + 1 * 0.42 + -slope_z * 0.38) / length)
    albedo = 0.78 + 0.5 * (fractal(across * 1.3, z * 1.3, 71, 4) - 0.5)
    shade = clamp(0.02 + max(0, light - 0.12) ** 1.15 * 1.75 * albedo)
    if y - edge < 1.3:
        shade = max(shade, 0.62)
    return shade * (1 - smooth(131, 150.5, y))      # black by the text panel


# ------------------------------------------------------------------ logo
# Outlines on a 10x12 grid; even-odd filling cuts the hole in the A.
LETTERS = {
    "L": [[(0, 0), (3.3, 0), (3.3, 8.8), (10, 8.8), (8.8, 12), (0, 12)]],
    "U": [[(0, 0), (3.3, 0), (3.3, 8.8), (6.7, 8.8), (6.7, 0), (10, 0),
           (10, 10), (8, 12), (2, 12), (0, 10)]],
    "N": [[(0, 0), (3.4, 0), (6.7, 6), (6.7, 0), (10, 0), (10, 12),
           (6.9, 12), (3.3, 5.6), (3.3, 12), (0, 12)]],
    "A": [[(2, 0), (8, 0), (10, 2), (10, 12), (6.7, 12), (6.7, 8.6),
           (3.3, 8.6), (3.3, 12), (0, 12), (0, 2)],
          [(3.3, 3.1), (6.7, 3.1), (6.7, 5.9), (3.3, 5.9)]],
    "I": [[(0, 0), (3.6, 0), (3.6, 12), (0, 12)]],
    "G": [[(2, 0), (10, 0), (8.8, 3.2), (3.3, 3.2), (3.3, 8.8), (6.7, 8.8),
           (6.7, 7.6), (5, 7.6), (5, 5), (10, 5), (10, 10), (8, 12), (2, 12),
           (0, 10), (0, 2)]],
    "H": [[(0, 0), (3.3, 0), (3.3, 4.4), (6.7, 4.4), (6.7, 0), (10, 0),
           (10, 12), (6.7, 12), (6.7, 7.6), (3.3, 7.6), (3.3, 12), (0, 12)]],
    "T": [[(0, 0), (10, 0), (8.9, 3.2), (6.65, 3.2), (6.65, 12), (3.35, 12),
           (3.35, 3.2), (1.1, 3.2)]],
}
LOGO_X, LOGO_Y, LOGO_H = 25, 8, 40
# The three colours allowed in each character row of the logo, top to bottom.
LOGO_ROWS = ((14, 6, 1), (3, 6, 1), (3, 1, 6), (8, 9, 1), (7, 8, 9), (9,))
# Sky, horizon and ground reflected in chrome, as (height, colour) stops.
CHROME = (
    (0, (66, 56, 142)), (0.12, (108, 94, 181)), (0.2, (108, 94, 181)),
    (0.201, (95, 138, 160)), (0.3, (112, 164, 178)), (0.42, (112, 164, 178)),
    (0.58, (255, 255, 255)), (0.6, (255, 255, 255)), (0.601, (67, 57, 0)),
    (0.7, (85, 68, 18)), (0.8, (111, 79, 37)), (0.801, (125, 97, 50)),
    (0.93, (184, 199, 111)), (1, (184, 199, 111)),
)


def inside(outline, x, y):
    result = False
    previous = outline[-1]
    for point in outline:
        (a, b), (c, d) = point, previous
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            result = not result
        previous = point
    return result


def in_logo(x, y):
    if not LOGO_Y <= y < LOGO_Y + LOGO_H:
        return False
    left = LOGO_X
    for letter in "LUNALIGHT":
        width, units, advance = (11, 3.6, 16) if letter == "I" else (28, 10, 32)
        if left <= x < left + width:
            u = (x - left) / (width / units)
            v = (y - LOGO_Y) * 12 / LOGO_H
            return sum(inside(outline, u, v) for outline in LETTERS[letter]) == 1
        left += advance
    return False


def chrome(t):
    for (start, first), (end, second) in zip(CHROME, CHROME[1:]):
        if t <= end:
            return mix(first, second, (t - start) / (end - start))
    return CHROME[-1][1]


def logo(x, y):
    if in_logo(x, y):
        if not in_logo(x - 2, y) or not in_logo(x, y - 1.3):
            return (255, 255, 255) if y < LOGO_Y + 32 else (184, 199, 111)
        colour = chrome((y - LOGO_Y) / LOGO_H)
        if not in_logo(x + 2, y) or not in_logo(x, y + 1.3):
            return mix(colour, (0, 0, 0), 0.25)
        return colour
    for depth in (1, 2, 3):
        if in_logo(x - 2 * depth * 0.8, y - depth):
            return (53, 40, 121) if y < LOGO_Y + 24 else (67, 57, 0)
    return None


# -------------------------------------------------------------- painting
SUBPIXELS = [(sx, sy) for sx in (0.5, 1.5) for sy in (0.25, 0.75)]
GREYS = (0, 11, 12, 15, 1)
GREY_LEVELS = (0, 68, 108, 149, 255)


def dither(colour, x, y, allowed):
    """Best pair of allowed colours, mixed by an ordered pattern."""
    threshold = (BAYER[y & 3][x & 3] + 0.5) / 16
    best = None
    for a in allowed:
        for b in allowed:
            if b < a:
                continue
            first, second = PALETTE[a], PALETTE[b]
            delta = [q - p for p, q in zip(first, second)]
            norm = sum(v * v for v in delta)
            share = 0 if norm == 0 else clamp(
                sum((u - p) * v for u, p, v in zip(colour, first, delta)) / norm
            )
            error = sum((u - (p + v * share)) ** 2 for u, p, v in zip(colour, first, delta))
            error += norm * 0.09 * (share * (1 - share) * 4)
            if best is None or error < best[0]:
                best = (error, a, b, share)
    _, a, b, share = best
    if sum(PALETTE[a]) > sum(PALETTE[b]):
        a, b, share = b, a, 1 - share
    return b if share > threshold else a


def dither_grey(level, x, y):
    threshold = (BAYER[y & 3][x & 3] + 0.5) / 16
    for i in range(4):
        low, high = GREY_LEVELS[i], GREY_LEVELS[i + 1]
        if level < high:
            return GREYS[i + 1] if (level - low) / (high - low) > threshold else GREYS[i]
    return 1


def paint_pixel(x, y):
    points = [(2 * x + sx, y + sy) for sx, sy in SUBPIXELS]
    letters = [logo(px, py) for px, py in points]
    covered = [colour for colour in letters if colour]
    if covered:
        if len(covered) < 2:
            return 0
        colour = tuple(sum(c[i] for c in covered) / 4 for i in range(3))
        return dither(colour, x, y, (0,) + LOGO_ROWS[min(5, (y - LOGO_Y) // 8)])
    shades = [moon(px, py) for px, py in points]
    total = [0, 0, 0]
    for (px, py), shade in zip(points, shades):
        colour = earth(px, py) if shade is None else (shade * 255, shade * 252, shade * 250)
        for i in range(3):
            total[i] += colour[i] / 4
    if moon(2 * x + 1, y + 0.5) is not None:
        return dither_grey(total[0], x, y)
    return dither(tuple(total), x, y, EARTH_COLOURS) if max(total) > 6 else 0


def paint():
    picture = [[paint_pixel(x, y) for x in range(W)] for y in range(H)]
    rng = random.Random(85)
    for _ in range(74):
        x, y = rng.randrange(W), rng.randrange(0, 118)
        colour = rng.choice((15, 15, 12, 12, 12, 11, 11, 1, 14, 3))
        clear = math.hypot(2 * x - EARTH_X, y - EARTH_Y) > EARTH_R + 8
        if picture[y][x] == 0 and clear and moon(2 * x + 1, y + 1) is None:
            picture[y][x] = colour
    return picture


def png(path, picture):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(
            ">I", zlib.crc32(kind + data))

    rows = []
    for line in picture:
        rows += [b"\0" + b"".join(bytes(PALETTE[v]) * 4 for v in line)] * 2
    header = struct.pack(">IIBBBBB", W * 4, len(rows), 8, 2, 0, 0, 0)
    with open(path, "wb") as handle:
        handle.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


# ----------------------------------------------------- three colours a cell
DISTANCE = [
    [sum(w * (a - b) ** 2 for w, a, b in zip((3, 5, 2.5), first, second)) for second in PALETTE]
    for first in PALETTE
]


def convert(picture):
    """Bitmap, screen matrix, colour memory and the picture as it will look."""
    bitmap, matrix, colours = bytearray(6080), bytearray(760), bytearray(760)
    shown = [line[:] for line in picture]
    previous = (0, 0, 0)
    for index in range(760):
        top, left = index // 40 * 8, index % 40 * 4
        cell = [picture[top + y][left + x] for y in range(8) for x in range(4)]
        counts = {}
        for colour in cell:
            if colour:
                counts[colour] = counts.get(colour, 0) + 1
        chosen = sorted(counts, key=lambda c: -counts[c])
        if len(chosen) > 3:
            chosen = list(min(
                itertools.combinations(chosen[:7], 3),
                key=lambda trio: sum(
                    min(DISTANCE[c][0], *(DISTANCE[c][k] for k in trio)) * n
                    for c, n in counts.items()
                ),
            ))
        # Keep a colour in the slot it had in the cell before: that packs better.
        slots = [None] * 3
        for colour in list(chosen):
            if colour in previous and slots[previous.index(colour)] is None:
                slots[previous.index(colour)] = colour
                chosen.remove(colour)
        for i in range(3):
            if slots[i] is None:
                slots[i] = chosen.pop(0) if chosen else previous[i]
        previous = tuple(slots)
        table = [0] + slots
        matrix[index] = slots[0] << 4 | slots[1]
        colours[index] = slots[2]
        usable = [0] + [i for i in (1, 2, 3) if table[i] in counts]
        for y in range(8):
            value = 0
            for x in range(4):
                colour = cell[y * 4 + x]
                code = min(usable, key=lambda i: DISTANCE[colour][table[i]])
                value = value << 2 | code
                shown[top + y][left + x] = table[code]
            bitmap[index * 8 + y] = value
    return bitmap, matrix, colours, shown


# --------------------------------------------------------------- lander
# An Apollo lunar module from the front, after photographs of the real one: docking port
# and aerials, sloped windows, hatch, thrusters, ladder, foil and splayed legs, with the
# game's world flag. 24x42 multicolour pixels, two sprites wide and two high.
# d = shared dark grey,
# c = the sprite's own colour, w = shared white.
LANDER = '''
..........wccd..........
..........wddd......ww..
.www.......cd......wcd..
wcccd...wwwwwwww....d...
wcccd..wddwccddccd..d...
.ccd..wdddwccddcccd.d...
..d..wddddwwwddccccd....
..d..wcccdwddddccccd.w..
..w..wwcddwwwddddccdwcd.
.wcdddwwddwccdddcccd.d..
..d..wwwwwwccdwwwwwd.w..
..w..wccccwccdccccddwcd.
.wcdwcccccwwwwwccccdd...
..d.wccccwddddddcccdd...
....wccccwdcccddcccdd...
....wccccwdcwcddcccdd...
....wccccwdcccddcccdd...
....wccccwddddddcccdd...
....wwcccwwwwwwwccddd...
.....dddddddddddddd.....
....wwwwwwwwwwwwwwww....
....wcwwwwwwwcwccwcd....
....wcw...wddwccwccd....
....wcw.w.wwwccwcdcd....
....wcw...wddcwccwcd....
...wc.wwwwwwwwccwd.cd...
...wc.dddddddcdcdd.cd...
...wc.dcdddwwcdcwd.cd...
...wcdwwwwwwwcccccdcd...
...wc.dddddddddddd.cd...
..wcdddddddwwdddddddcd..
..wc.....wddddd.....cd..
..wc....wddwwddd....cd..
..wc....wddddddd....cd..
..wc.......ww.......cd..
.wc........dd........cd.
.wc........ww........cd.
.wc........dd........cd.
.wc........ww........cd.
.wc.......wccd.......cd.
wwcc......cccd......cccd
dddd......dddd......dddd
'''.split()

# Blue, behind the gap left for the flag's field. Seven lines below the top of the lander
# and twelve pixels in; src/title.s places it.
BACKING = {
    15: "..wwwwww................",
    16: "..ww..ww................",
    17: "..wwwwww................",
}

FLAMES = [flame.split() for flame in ('''
....wwww....
....wwww....
...cwwwwc...
...cwwwwc...
...cwwwwc...
...ccwwcc...
....cwwc....
....cwwc....
....cwwc....
....ccc.....
.....cc.....
.....cc.....
.....c......
......c.....
............
.....c......
............
............
............
............
............
''', '''
....wwww....
...cwwwwc...
...cwwwwc...
..ccwwwwcc..
..ccwwwwcc..
...cwwwwc...
...cwwwwc...
...ccwwcc...
....cwwc....
....cwwc....
....cwwc....
....cccc....
.....cc.....
.....cc.....
.....cc.....
......c.....
.....c......
............
......c.....
............
............
''', '''
....wwww....
....wwww....
...cwwwwc...
..ccwwwwc...
...cwwwwcc..
...cwwwwc...
...ccwwcc...
....cwwcc...
...ccwwc....
....cwwc....
....ccc.....
.....ccc....
....cc......
.....cc.....
......c.....
....c.......
......c.....
............
.....c......
............
............
''')]
GLINTS = [
    ["........................"] * 7
    + ["...........w............"] * 2 + ["..........www..........."] * 1
    + [".........wwwww.........."] + ["..........www..........."]
    + ["...........w............"] * 2 + ["........................"] * 7,
    ["...........w............"] * 7
    + ["..........www..........."] * 2 + [".........wwwww.........."]
    + ["..wwwwwwwwwwwwwwwwwww..."] + [".........wwwww.........."]
    + ["..........www..........."] * 2 + ["...........w............"] * 7,
]

SCROLL = (
    "welcome to lunalight     written by s.hardison     contributors: t.hardison"
    "     joystick in port 2: left and right turn the ship, fire burns the engine"
    "     land upright on a pad, falling at 5 or less and drifting at 2 or less"
    "     the flag marks the fuel     f1 pauses     mit license 1985-2026          "
)


def multicolour(rows):
    data = bytearray()
    for row in rows:
        for start in range(0, 12, 4):
            value = 0
            for mark in row[start:start + 4]:
                value = value << 2 | ".dcw".index(mark)
            data.append(value)
    return bytes(data) + b"\0"


def hires(rows):
    return b"".join(
        int(row.replace("w", "1").replace(".", "0"), 2).to_bytes(3, "big") for row in rows
    ) + b"\0"


def sprites():
    assert len(LANDER) == 42 and all(len(row) == 24 for row in LANDER)
    shapes = [
        multicolour([row[left:left + 12] for row in LANDER[top:top + 21]])
        for top in (0, 21) for left in (0, 12)
    ]
    shapes += [multicolour(flame) for flame in FLAMES]
    shapes += [hires(glint) for glint in GLINTS]
    shapes.append(hires([BACKING.get(row, "." * 24) for row in range(21)]))
    assert all(len(shape) == 64 for shape in shapes)
    return b"".join(shapes)


# -------------------------------------------------------------- packing
class Bits:
    """Bits and whole bytes share one stream, in the order the 6502 asks for them."""

    def __init__(self):
        self.data = bytearray()
        self.slot = self.room = 0

    def bit(self, value):
        if not self.room:
            self.slot, self.room = len(self.data), 8
            self.data.append(0)
        self.room -= 1
        self.data[self.slot] |= value << self.room

    def gamma(self, value):
        for shift in range(value.bit_length() - 2, -1, -1):
            self.bit(1)
            self.bit(value >> shift & 1)
        self.bit(0)


def gamma_bits(value):
    return 2 * value.bit_length() - 1


def plan(raw):
    """Cheapest mix of literals and matches, worked out from the end backwards."""
    size = len(raw)
    seen, matches = {}, [[] for _ in range(size)]
    for i in range(size - 1):
        earlier = seen.setdefault(bytes(raw[i:i + 2]), [])
        longest = 1
        for j in reversed(earlier):
            if i - j > 4095:
                break
            length = 2
            while i + length < size and length < 255 and raw[j + length] == raw[i + length]:
                length += 1
            if length > longest:
                matches[i].append((i - j, length))
                longest = length
            if longest >= 255:
                break
        if i and raw[i] == raw[i - 1]:
            length = 1
            while i + length < size and length < 255 and raw[i - 1 + length] == raw[i + length]:
                length += 1
            if length > 1:
                matches[i].append((1, length))
        earlier.append(i)
    powers = {1 << bit for bit in range(1, 8)} | {(1 << bit) - 1 for bit in range(2, 8)}
    cost = [0] * (size + 1)
    choices = [None] * size
    for i in range(size - 1, -1, -1):
        best, choice = cost[i + 1] + 9, ("L", 1)
        for offset, longest in matches[i]:
            near = offset <= 128
            tries = {longest, *range(2, min(longest, 20) + 1)}
            for length in tries | {power for power in powers if power <= longest}:
                if not near and length < 3:
                    continue
                bits = 1 + (8 if near else 13) + gamma_bits(length - 1) + cost[i + length]
                if bits < best:
                    best, choice = bits, ("M", offset, length)
        cost[i], choices[i] = best, choice
    return choices


def crunch(raw):
    choices = plan(raw)
    out = Bits()
    at = 0
    while at < len(raw):
        choice = choices[at]
        if choice[0] == "L":
            out.bit(0)
            out.data.append(raw[at])
            at += 1
            continue
        _, offset, length = choice
        out.bit(1)
        out.gamma(length - 1)
        offset -= 1
        if offset < 128:
            out.data.append(offset)
        else:
            out.data.append(0x80 | offset >> 5)
            for shift in range(4, -1, -1):
                out.bit(offset >> shift & 1)
        at += length
    out.bit(1)                          # a length over 8 bits ends the stream
    for _ in range(8):
        out.bit(1)
        out.bit(0)
    return bytes(out.data)


def uncrunch(data):
    """Python copy of src/title.s's unpacker, used to check every stream."""
    out = bytearray()
    at = buffer = room = 0

    def byte():
        nonlocal at
        at += 1
        return data[at - 1]

    def bit():
        nonlocal buffer, room
        if not room:
            buffer, room = byte(), 8
        room -= 1
        return buffer >> room & 1

    while True:
        if not bit():
            out.append(byte())
            continue
        length = 1
        while bit():
            length = length * 2 + bit()
            if length > 255:
                return bytes(out)
        offset = byte()
        if offset & 0x80:
            offset &= 0x7F
            for _ in range(5):
                offset = offset * 2 + bit()
        for _ in range(length + 1):
            out.append(out[-offset - 1])


def twinkles(bitmap, matrix):
    """Cells that hold one star pixel and nothing else, spread across the sky."""
    found = []
    for cell in range(7 * 40, 13 * 40):
        pixels = [
            value >> shift & 3
            for value in bitmap[cell * 8:cell * 8 + 8] for shift in (0, 2, 4, 6)
        ]
        lit = [pixel for pixel in pixels if pixel]
        if len(lit) == 1 and lit[0] < 3 and cell % 40 < 23:
            found.append(cell)
    step = len(found) / 8
    return [found[int(i * step)] for i in range(8)]


def main():
    bitmap, matrix, colours, shown = convert(paint())
    streams = {
        # Row 19 stays black while src/title.s changes to text mode, so its 320
        # bytes are zero. The sprite shapes follow at $F900.
        "art_bitmap": bytes(bitmap) + bytes(320) + sprites(),
        "art_matrix": bytes(matrix),
        "art_colour": bytes(colours),
    }
    lines = ["; Written by tools/make-title-picture.py. Do not edit."]

    def table(label, data):
        lines.append(f"{label}:")
        for start in range(0, len(data), 16):
            lines.append("    .byte " + ", ".join(f"${v:02x}" for v in data[start:start + 16]))

    total = 0
    for name, raw in streams.items():
        packed = crunch(raw)
        assert uncrunch(packed) == raw, name
        table(name, packed)
        total += len(packed)
    table("art_scroll", bytes(ord(ch) - 96 if ch.isalpha() else ord(ch) for ch in SCROLL) + b"\xff")
    stars = twinkles(bitmap, matrix)
    table("star_lo", [0xFC00 + cell & 255 for cell in stars])
    table("star_hi", [0xFC00 + cell >> 8 for cell in stars])
    table("star_normal", [matrix[cell] for cell in stars])
    with open(sys.argv[1], "w") as handle:
        handle.write("\n".join(lines) + "\n")
    if len(sys.argv) > 2:
        png(sys.argv[2], shown)
    print(f"{sys.argv[1]}: picture packed to {total} bytes")


if __name__ == "__main__":
    main()
