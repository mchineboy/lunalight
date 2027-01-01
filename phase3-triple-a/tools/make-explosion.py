#!/usr/bin/env python3
"""Draw the crash explosion and write it as sprite shapes for src/boom.s.

The explosion is 48x42 pixels, four multicolour sprites in a square. Each of its
frames is painted from arithmetic: a cluster of puffs bursts out of the centre, cools
and breaks up into smoke, while sparks fly ahead of it. A frame has three shades,
and src/boom.s gives every frame its own three colours. Two pieces of the lander, a leg
and a chunk of cabin, follow in four positions each; they are ordinary one-colour
sprites that tumble away from the blast.

The shapes load at $A000, in RAM under the BASIC ROM. The CPU reads ROM there, but the
VIC reads the RAM. They are ordered by quarter, then by frame:

    pointer = 128 + frame + FRAMES * (0 top left, 1 top right, 2 bottom left, 3 bottom right)
    pointer = 176 + position for the leg, 180 + position for the cabin

usage: make-explosion.py OUT.prg [PREVIEW.png]
"""

from __future__ import annotations

import math
import random
import struct
import sys
import zlib
from pathlib import Path

LOAD = 0xA000
LIMIT = 0xAE40                 # the sprites of lsprite.prg start in the next slot
FRAMES = 12
WIDE, HIGH = 24, 42            # multicolour pixels are two screen pixels wide
SEED = 1985

# Colours of the dark, middle and bright shade in each frame; src/boom.s holds the
# same table and tools/verify-bank2.py compares the two.
PALETTES = [
    (7, 1, 1), (8, 7, 1), (8, 7, 1), (2, 8, 7), (2, 8, 7), (9, 8, 7),
    (9, 2, 8), (9, 2, 8), (11, 9, 8), (11, 9, 12), (11, 12, 15), (11, 12, 15),
]

# Strokes of the two pieces, in pixels from the centre of their sprite.
LEG = [
    ((-9, -2), (5, -2)), ((-9, 2), (5, 0)), ((-4, -2), (1, 1)), ((5, -5), (5, 4)),
    ((6, -5), (6, 4)), ((-9, -3), (-9, 3)),
]
CABIN = [
    ((-7, -4), (-2, -7)), ((-2, -7), (5, -6)), ((5, -6), (7, 0)), ((7, 0), (3, 1)),
    ((3, 1), (4, 5)), ((4, 5), (-1, 3)), ((-1, 3), (-5, 6)), ((-5, 6), (-7, -4)),
    ((-4, -3), (0, -4)), ((0, -4), (0, 0)), ((0, 0), (-4, 0)), ((-4, 0), (-4, -3)),
]
POSITIONS = 4


def smooth_noise(seed: int):
    """Value noise between 0 and 1 over screen pixels."""
    rng = random.Random(seed)
    grid = [[rng.random() for _ in range(32)] for _ in range(32)]

    def at(x: float, y: float) -> float:
        column, row = math.floor(x), math.floor(y)
        fx, fy = x - column, y - row
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        corner = lambda i, j: grid[(row + j) % 32][(column + i) % 32]
        top = corner(0, 0) * (1 - fx) + corner(1, 0) * fx
        low = corner(0, 1) * (1 - fx) + corner(1, 1) * fx
        return top * (1 - fy) + low * fy

    return at


def draw() -> list[list[list[int]]]:
    """Return FRAMES pictures of HIGH rows of WIDE shades (0 is transparent)."""
    rng = random.Random(SEED)
    noise = smooth_noise(SEED)
    puffs = [(0.0, 0.0, 9.0, 0.0)]
    for ring, (count, reach, size) in enumerate(((6, 8.5, 8.0), (10, 14.5, 6.6))):
        for index in range(count):
            angle = (index + ring * 0.5 + rng.uniform(-0.25, 0.25)) / count * math.tau
            puffs.append((
                math.cos(angle) * reach * rng.uniform(0.85, 1.1),
                math.sin(angle) * reach * rng.uniform(0.75, 0.92),
                size * rng.uniform(0.85, 1.15),
                rng.uniform(0.0, 0.25),
            ))
    sparks = [
        (rng.uniform(0, math.tau), rng.uniform(17, 27), rng.randint(6, 10))
        for _ in range(14)
    ]

    pictures = []
    for frame in range(FRAMES):
        t = frame / (FRAMES - 1)
        burst = 1 - (1 - min(1.0, t * 2.1 + 0.16)) ** 2.2
        decay = max(0.0, (t - 0.42) / 0.58)
        picture = [[0] * WIDE for _ in range(HIGH)]
        shades = {}
        for row in range(HIGH):
            for column in range(WIDE):
                x, y = column * 2 + 1 - 24, row + 0.5 - 21
                body = behind = light = 0.0
                for px, py, size, late in puffs:
                    grown = max(0.0, burst - late * (1 - burst))
                    radius = size * (0.5 + 0.62 * grown) * (1 - 0.45 * decay ** 2)
                    dx, dy = x - px * grown, y - (py * grown - 2.0 * decay)
                    near = 1 - (dx * dx + dy * dy) / (radius * radius)
                    if near > body:
                        body, behind = near, body
                        # lit from above and to the left, like the ground
                        light = (-dx - 1.3 * dy) / radius
                    elif near > behind:
                        behind = near
                if body <= 0:
                    continue
                grain = noise(x / 4.2 + 9, y / 3.6 + 9 + 2.2 * t)
                # The cloud wears through from its thin places as it cools.
                if grain < 0.74 * decay ** 0.9 - 0.18 * body + 0.05 * (decay > 0):
                    continue
                # Hot in the middle while it burns; creases where two puffs meet.
                centre = 1 - math.hypot(x, y * 1.1) / 24
                crease = min(1.0, (body - behind) * 2.6)
                shades[row, column] = (
                    0.35 * body + 0.30 * light + 0.42 * crease
                    + 0.75 * centre * (1 - decay) + 0.55 * grain
                )
        # Fix how much of the cloud each shade covers: it starts nearly all bright.
        ranked = sorted(shades, key=shades.get)
        dark = int(len(ranked) * (0.12 + 0.24 * min(1.0, t * 2.5)))
        bright = int(len(ranked) * (1 - 0.34 - 0.5 * max(0.0, 1 - t * 4)))
        for place, (row, column) in enumerate(ranked):
            picture[row][column] = 1 if place < dark else 2 if place < bright else 3
        for angle, speed, life in sparks:
            if 1 <= frame <= life:
                run = 1 - (1 - frame / (FRAMES - 1)) ** 2.4
                x = math.cos(angle) * speed * run
                y = math.sin(angle) * speed * 0.88 * run + 15 * t * t
                column, row = int((x + 24) // 2), int(y + 21)
                for r in (row, row + 1):
                    if 0 <= column < WIDE and 0 <= r < HIGH and not picture[r][column]:
                        picture[r][column] = 3 if frame < life - 2 else 2
        pictures.append(picture)
    return pictures


def pack(pictures: list[list[list[int]]]) -> bytes:
    """Cut the frames into sprite shapes, shade 1, 2, 3 as bit pairs 01, 10, 11."""
    shapes = bytearray()
    for quarter in range(4):
        left, top = quarter % 2 * 12, quarter // 2 * 21
        for picture in pictures:
            for row in picture[top : top + 21]:
                for start in range(left, left + 12, 4):
                    a, b, c, d = row[start : start + 4]
                    shapes.append(a << 6 | b << 4 | c << 2 | d)
            shapes.append(0)
    return bytes(shapes)


def draw_piece(strokes: list, turn: float) -> list[list[int]]:
    """Return 21 rows of 24 pixels with the strokes turned by this fraction of a circle."""
    picture = [[0] * 24 for _ in range(21)]
    c, s = math.cos(turn * math.tau), math.sin(turn * math.tau)
    for (x0, y0), (x1, y1) in strokes:
        steps = 3 * max(abs(x1 - x0), abs(y1 - y0), 1)
        for step in range(steps + 1):
            x = x0 + (x1 - x0) * step / steps
            y = y0 + (y1 - y0) * step / steps
            column, row = round(12 + x * c - y * s), round(10 + x * s + y * c)
            if 0 <= column < 24 and 0 <= row < 21:
                picture[row][column] = 1
    return picture


def draw_pieces() -> list[list[list[int]]]:
    return [
        draw_piece(strokes, position / POSITIONS * span)
        for strokes, span in ((LEG, 1.0), (CABIN, 1.0))
        for position in range(POSITIONS)
    ]


def pack_pieces(pieces: list[list[list[int]]]) -> bytes:
    shapes = bytearray()
    for picture in pieces:
        for row in picture:
            for start in range(0, 24, 8):
                shapes.append(int("".join(map(str, row[start : start + 8])), 2))
        shapes.append(0)
    return bytes(shapes)


PREVIEW_RGB = (
    "000000 ffffff 813338 75cec8 8e3c97 56ac4d 2e2c9b edf171 8e5029 553800 c46c71 "
    "4a4a4a 7b7b7b a9ff9f 706deb b2b2b2"
).split()


def preview(
    pictures: list[list[list[int]]], pieces: list[list[list[int]]], path: Path
) -> None:
    """Lay the frames out over black sky and grey ground, then the pieces."""
    zoom, across = 4, 6
    rgb = [bytes.fromhex(code) for code in PREVIEW_RGB]
    rows = []
    for first in range(0, FRAMES, across):
        for y in range(HIGH):
            line = bytearray()
            for frame in range(first, first + across):
                for x in range(WIDE):
                    shade = pictures[frame][y][x]
                    colour = PALETTES[frame][shade - 1] if shade else 12 if y >= 31 else 0
                    line += rgb[colour] * (2 * zoom)
                line += b"\x50\x20\x50" * zoom
            rows += [b"\0" + bytes(line)] * zoom
        rows += [b"\0" + b"\x50\x20\x50" * (len(line) // 3)] * zoom
    width = (len(rows[0]) - 1) // 3
    for y in range(21):
        line = b"".join(
            rgb[15 if dot else 0] * zoom for picture in pieces for dot in picture[y]
        )
        rows += [b"\0" + (line + bytes(3 * width))[: 3 * width]] * zoom
    chunk = lambda tag, data: (
        struct.pack(">I", len(data)) + tag + data
        + struct.pack(">I", zlib.crc32(tag + data))
    )
    header = struct.pack(">IIBBBBB", width, len(rows), 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")
    )


def main() -> None:
    if len(sys.argv) not in (2, 3):
        raise SystemExit("usage: make-explosion.py OUT.prg [PREVIEW.png]")
    pictures = draw()
    pieces = draw_pieces()
    shapes = pack(pictures) + pack_pieces(pieces)
    if LOAD + len(shapes) > LIMIT:
        raise SystemExit("the explosion overruns the sprites that follow it")
    Path(sys.argv[1]).write_bytes(struct.pack("<H", LOAD) + shapes)
    if len(sys.argv) == 3:
        preview(pictures, pieces, Path(sys.argv[2]))
    print(f"{sys.argv[1]}: {FRAMES} frames, ${LOAD:04X}-${LOAD + len(shapes) - 1:04X}")


if __name__ == "__main__":
    main()
