#!/usr/bin/env python3
"""Build the RAM character set at VIC-bank-2 $8800, shared by title and flight.

The normal C64 character ROM is copied first, so ordinary PETSCII text keeps
working. The title then gets its chunky logo and star glyphs, and flight gets
the lunar surface: dithered rock, slopes, craters, pad trusses and faint stars.

The rock is lit from the upper left, where the Earth hangs. Every rock glyph is
dithered from one continuous brightness curve, so the surface fades with depth
even though each character cell can hold only one colour: the pixel density in a
cell compensates for the luminance of the grey it is painted in.

Codes 64-99 are three identical dial faces for src/dials.s, which also draws the
needles into them. The game never prints those graphics characters.

Codes 192-239 (reversed graphics, which the game never prints) hold:

    192-219  rock body, four variants for each of the depths 1-7
    220-221  level crest
    222-224  lit slope, rising right: 45 degrees, steep top, steep bottom
    225-227  shaded slope, falling right: the same three
    228      peak, lower on both sides
    229-231  pad truss: left, middle, right
    232-239  not glyphs: a 64-byte lookup table BASIC reads at $8F40 (36672)

Table layout, indexed by the terrain painter in src/lunalight.bas:

    +0   glyph by depth*4 + (random and 3)
    +32  colour by depth
    +40  crest glyph by shape    (0 level, 1-2 lit, 3-4 shaded, 5 peak)
    +48  crest colour by shape
    +56  star colour by (random and 3)
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path


LOAD_ADDRESS = 0x8800
CHARSET_BYTES = 256 * 8

# The title writes these codes directly into the screen matrix; PETSCII text
# continues to use the copied ROM glyphs.  Keep them out of the $80-$8f range:
# BASIC's printed function-key keycaps use screen codes there.
LOGO_CODES = {
    "l": 240,
    "u": 241,
    "n": 242,
    "a": 243,
    "i": 244,
    "g": 245,
    "h": 246,
    "t": 247,
}
STAR_DIM = 248
STAR_BRIGHT = 249
# Flight-only extras: a small sparkle for the sky and a crater for the rock.
STAR_SPARKLE = 250
CRATER = 251

ROCK = 192
CREST = 220
LIT = 222
SHADED = 225
PEAK = 228
TRUSS = 229
TABLE_CODE = 232
TABLE_ADDRESS = LOAD_ADDRESS + TABLE_CODE * 8


def glyph(rows: list[str]) -> bytes:
    if len(rows) != 8 or any(len(row) != 8 for row in rows):
        raise ValueError("glyphs must be eight rows of eight pixels")
    return bytes(sum((pixel == "#") << (7 - x) for x, pixel in enumerate(row))
                 for row in rows)


GLYPHS = {
    LOGO_CODES["l"]: glyph([
        "##......", "##......", "##......", "##......",
        "##......", "##......", "#######.", "........",
    ]),
    LOGO_CODES["u"]: glyph([
        "##....##", "##....##", "##....##", "##....##",
        "##....##", "###..###", ".######.", "........",
    ]),
    LOGO_CODES["n"]: glyph([
        "##....##", "###...##", "####..##", "##.##.##",
        "##..####", "##...###", "##....##", "........",
    ]),
    LOGO_CODES["a"]: glyph([
        ".######.", "##....##", "##....##", "########",
        "##....##", "##....##", "##....##", "........",
    ]),
    LOGO_CODES["i"]: glyph([
        ".######.", "...##...", "...##...", "...##...",
        "...##...", "...##...", ".######.", "........",
    ]),
    LOGO_CODES["g"]: glyph([
        ".######.", "##....##", "##......", "##..####",
        "##....##", "##....##", ".######.", "........",
    ]),
    LOGO_CODES["h"]: glyph([
        "##....##", "##....##", "##....##", "########",
        "##....##", "##....##", "##....##", "........",
    ]),
    LOGO_CODES["t"]: glyph([
        "########", "...##...", "...##...", "...##...",
        "...##...", "...##...", "...##...", "........",
    ]),
    STAR_DIM: glyph([
        "........", "........", "........", "........",
        "....#...", "........", "........", "........",
    ]),
    STAR_BRIGHT: glyph([
        "........", "....#...", "...###..", ".#######",
        "...###..", "....#...", "........", "........",
    ]),
}


GLYPHS[STAR_SPARKLE] = glyph([
    "........", "........", "....#...", "...###..",
    "....#...", "........", "........", "........",
])
GLYPHS[TRUSS] = glyph([
    "########", ".#######", "..##..##", "..##..##",
    "...#####", "...#####", "....####", "....####",
])
GLYPHS[TRUSS + 1] = glyph([
    "########", "########", "##..##..", "..##..##",
    "########", "########", "########", "########",
])
GLYPHS[TRUSS + 2] = glyph([
    "########", "#######.", "##..##..", "##..##..",
    "#####...", "#####...", "####....", "####....",
])

# One dial, four cells by three. The module expects twelve codes a dial, running down
# each column, and finds needle pixels from the middle of this face.
DIAL = 64
DIAL_FACE = (
    "................................",
    "...........##########...........",
    ".........###...##...###.........",
    ".......###.....##.....###.......",
    "......##.#............#.##......",
    ".....##...#..........#...##.....",
    "....##....................##....",
    "...##......................##...",
    "...#........................#...",
    "..####....................####..",
    "..#..........................#..",
    "..#..........................#..",
    ".##..........................##.",
    ".##..........................##.",
    ".#............####............#.",
    ".#.##.........####.........##.#.",
    ".#............####............#.",
    ".##..........................##.",
    ".##..........................##.",
    "..#..........................#..",
    "..#..........................#..",
    "..####....................####..",
    "...#........................#...",
    "...#........................#...",
)
for dial in range(3):
    for cell in range(12):
        left, top = cell // 3 * 8, cell % 3 * 8
        GLYPHS[DIAL + dial * 12 + cell] = glyph(
            [row[left:left + 8] for row in DIAL_FACE[top:top + 8]]
        )

WHITE, DARK_GREY, MID_GREY, LIGHT_GREY = 1, 11, 12, 15
# Approximate VIC-II luminance on a 0-255 scale.
LUMA = {WHITE: 255, LIGHT_GREY: 159, MID_GREY: 120, DARK_GREY: 80}
DEPTH_COLOURS = (LIGHT_GREY, MID_GREY, MID_GREY, MID_GREY,
                 DARK_GREY, DARK_GREY, DARK_GREY, DARK_GREY)
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def noise(x: int, y: int, key: int) -> float:
    """Repeatable 0-1 hash, so the build is byte-for-byte reproducible."""
    value = (x * 374761393 + y * 668265263 + key * 2147483647) & 0xFFFFFFFF
    value = ((value ^ (value >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((value ^ (value >> 16)) & 0xFF) / 255


def rock(depth: int, variant: int, colour: int, scale: float = 1.0) -> bytes:
    """One cell of rock whose dither density matches the depth's brightness."""
    rows = []
    for y in range(8):
        brightness = max(26, 150 - 26 * (depth + y / 8))
        density = scale * brightness / LUMA[colour]
        bits = 0
        for x in range(8):
            ordered = (BAYER[y & 3][x & 3] + 0.5) / 16
            clump = noise(x // 2 + variant * 5, y // 2, depth * 7 + variant)
            bits = bits << 1 | (0.6 * ordered + 0.4 * clump < density)
        rows.append(bits)
    return bytes(rows)


def slope(fill: bytes, inside, edge: int) -> bytes:
    """Clip a rock cell to a slope and draw a solid edge along it.

    ``inside(x, y)`` is the distance into the rock; negative is sky. The edge is
    always solid, which keeps the sprite/background collision contour unbroken
    whatever the dither behind it does.
    """
    rows = []
    for y in range(8):
        bits = 0
        for x in range(8):
            distance = inside(x, y)
            lit = 0 <= distance < edge or (
                distance >= edge and fill[y] >> (7 - x) & 1
            )
            bits = bits << 1 | bool(lit)
        rows.append(bits)
    return bytes(rows)


def crater() -> bytes:
    art = ("........", ".####...", "#....#..", "#.....#.",
           ".#...##.", "..####..", "........", "........")
    rows = bytearray(rock(2, 3, MID_GREY))
    for y, line in enumerate(art):
        for x, pixel in enumerate(line):
            if pixel == "#":
                rows[y] |= 0x80 >> x
            elif "#" in line[:x] and "#" in line[x:]:
                rows[y] &= ~(0x80 >> x) & 0xFF
    return bytes(rows)


def lunar_glyphs() -> dict[int, bytes]:
    glyphs = {
        ROCK + (depth - 1) * 4 + variant: rock(depth, variant, DEPTH_COLOURS[depth])
        for depth in range(1, 8)
        for variant in range(4)
    }
    for variant in range(2):
        glyphs[CREST + variant] = b"\xff" + rock(0, variant, LIGHT_GREY, 0.82)[1:]
    lit = rock(0, 2, WHITE, 0.85)
    shaded = rock(0, 3, MID_GREY, 0.8)
    glyphs[LIT] = slope(lit, lambda x, y: x - (7 - y), 2)
    glyphs[LIT + 1] = slope(lit, lambda x, y: x - (7 - y // 2), 2)
    glyphs[LIT + 2] = slope(lit, lambda x, y: x - (3 - y // 2), 2)
    glyphs[SHADED] = slope(shaded, lambda x, y: y - x, 1)
    glyphs[SHADED + 1] = slope(shaded, lambda x, y: y // 2 - x, 1)
    glyphs[SHADED + 2] = slope(shaded, lambda x, y: y // 2 + 4 - x, 1)
    glyphs[PEAK] = slope(
        rock(0, 0, LIGHT_GREY, 0.82), lambda x, y: y - abs(2 * x - 7) // 2, 2
    )
    glyphs[CRATER] = crater()
    return glyphs


def terrain_table() -> bytes:
    table = bytearray(64)
    table[0:4] = bytes((CREST, CREST + 1, CREST, CREST + 1))
    table[4:32] = bytes(range(ROCK, ROCK + 28))
    table[32:40] = bytes(DEPTH_COLOURS)
    table[40:46] = bytes((CREST, LIT, LIT + 1, SHADED, SHADED + 1, PEAK))
    table[48:54] = bytes(
        (LIGHT_GREY, WHITE, WHITE, MID_GREY, MID_GREY, LIGHT_GREY)
    )
    table[56:60] = bytes((WHITE, LIGHT_GREY, MID_GREY, DARK_GREY))
    return bytes(table)


def chargen_path() -> Path:
    """Locate the C64 chargen ROM image shipped with VICE.

    Distro packages, Homebrew and the CI job that restores the ROMs from the
    upstream tarball into ``$XDG_DATA_HOME/vice`` all place the file somewhere
    different, so search the usual data roots instead of a fixed list.
    """
    candidates: list[Path] = []
    if configured := os.environ.get("C64_CHARGEN"):
        candidates.append(Path(configured))

    roots: list[Path] = []
    if vice_data := os.environ.get("VICE_DATA_DIR"):
        roots.append(Path(vice_data))
    data_home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    roots.extend([
        Path(data_home) / "vice",
        Path("/opt/homebrew/share/vice"),
        Path("/usr/local/share/vice"),
        Path("/usr/share/vice"),
        Path("/usr/share/games/vice"),
        Path("/usr/lib/vice"),
    ])
    for root in roots:
        candidates.append(root / "C64" / "chargen-901225-01.bin")
        candidates.append(root / "C64" / "chargen")

    for cellar in (Path("/opt/homebrew/Cellar/vice"), Path("/usr/local/Cellar/vice")):
        candidates.extend(sorted(cellar.glob("*/share/vice/C64/chargen*")))

    for candidate in candidates:
        if candidate.is_file() and candidate.stat().st_size >= CHARSET_BYTES:
            return candidate
    raise SystemExit(
        "could not find VICE chargen ROM; set C64_CHARGEN to "
        "chargen-901225-01.bin"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    charset = bytearray(chargen_path().read_bytes()[:CHARSET_BYTES])
    for code, bitmap in {**GLYPHS, **lunar_glyphs()}.items():
        charset[code * 8:(code + 1) * 8] = bitmap
    charset[TABLE_CODE * 8:TABLE_CODE * 8 + 64] = terrain_table()
    args.output.write_bytes(bytes((LOAD_ADDRESS & 0xFF, LOAD_ADDRESS >> 8)) + charset)
    print(f"{args.output}: ${LOAD_ADDRESS:04X}-${LOAD_ADDRESS + CHARSET_BYTES - 1:04X}")


if __name__ == "__main__":
    main()
