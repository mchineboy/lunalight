"""Reference model of the terrain generator in src/terrain.s.

It was written from the BASIC generator that the module replaced (lines 1101-1195
of src/lunalight.bas in commit faaa90d) and checked against that build's screen, so
the 6502 code is held to the ground the game has always drawn: the same random
bytes and level must give the same cells.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

COLUMNS = 40
BASE_ROW = 25  # a column of height h starts at row 25-h; row 24 is the status bar
LOOKUP_OFFSET = 0x0740  # the painter's table inside the $8800 character page
PAD_SURFACE = 100
PAD_TRUSS = (229, 230, 230, 231)
CRATER = 251


@dataclass
class Terrain:
    """Cells are keyed by screen offset and hold (screen code, colour)."""

    cells: dict[int, tuple[int, int]] = field(default_factory=dict)
    stars: dict[int, tuple[int, int]] = field(default_factory=dict)
    heights: list[int] = field(default_factory=list)
    pads: list[tuple[int, int]] = field(default_factory=list)  # (height, column)
    used: int = 0


def load_lookup(charset_prg: Path) -> bytes:
    """The 64-byte painter table from the built character set."""
    start = 2 + LOOKUP_OFFSET
    return charset_prg.read_bytes()[start : start + 64]


def generate(table: bytes, level: int, lookup: bytes) -> Terrain:
    result = Terrain()

    def rnd() -> int:
        value = table[result.used]
        result.used += 1
        return value

    def scaled(count: int) -> int:
        return rnd() * count // 256

    for _ in range(26):
        column = scaled(COLUMNS)
        value = rnd()
        code = 250 if value > 223 else 248
        result.stars[column + COLUMNS * (value & 7)] = (
            code,
            lookup[56 + (value & 24) // 8],
        )

    heights = [0] * COLUMNS
    height, run, target = 3, 0, 0
    for column in range(COLUMNS):
        if run <= 0:
            target = 1 + scaled(12)
            run = 3 + scaled(5)
            if target == height:
                target = 13 - height
        step = (target > height) - (target < height)
        if rnd() < 64:
            step *= 2
        height = min(12, max(1, height + step))
        heights[column] = height
        run -= 1
    for column in range(COLUMNS):
        value = rnd()
        if value < 36 + level * 16:
            heights[column] += (value & 2) - 1
        heights[column] = min(12, max(2, heights[column]))

    order = scaled(5)
    for index in range(1, 6):
        first = 8 * index - 7 + scaled(3)
        band = index + order
        if band > 5:
            band -= 5
        if (band == 4 and level > 2) or (band == 5 and level > 4):
            result.pads.append((0, first))
            continue
        if band in (1, 3):
            height = 9 + scaled(4)
        elif band in (2, 5):
            height = 3 + (rnd() & 1)
        else:
            height = 5 + scaled(4)
        for column in range(first, first + 4):
            heights[column] = height
        for distance in (1, 2):
            if height > 8:
                slope = height - distance
            elif height < 4:
                slope = height + distance * 2
            else:
                slope = height + distance // 2
            if first - distance >= 0:
                heights[first - distance] = slope
            if first + 3 + distance < COLUMNS:
                heights[first + 3 + distance] = slope
        result.pads.append((height, first))
    for height, first in result.pads:
        if height:
            heights[first : first + 4] = [height - 1] * 4
    for column in range(1, COLUMNS - 1):
        heights[column] = min(
            heights[column], max(heights[column - 1], heights[column + 1])
        )
    result.heights = heights

    for column, height in enumerate(heights):
        left = heights[column - 1] if column else height
        right = heights[column + 1] if column < COLUMNS - 1 else height
        slope = 0
        if left < height:
            slope = 2 if left < height - 1 else 1
        if right < height:
            slope = 5 if slope else (4 if right < height - 1 else 3)
        top = (BASE_ROW - height) * COLUMNS + column
        if slope:
            result.cells[top] = (lookup[40 + slope], lookup[48 + slope])
        else:
            result.cells[top] = (lookup[rnd() & 3], lookup[32])
        deepest = height - 1
        for depth in range(1, deepest + 1):
            shade = min(depth, 7)
            result.cells[top + depth * COLUMNS] = (
                lookup[shade * 4 + (rnd() & 3)],
                lookup[32 + shade],
            )
        value = rnd()
        if value < 48:
            depth = 1 + value // 16
            if depth <= deepest:
                cell = top + depth * COLUMNS
                result.cells[cell] = (CRATER, result.cells[cell][1])
        if slope in (2, 4):
            result.cells[top + COLUMNS] = (lookup[40 + slope] + 1, lookup[48 + slope])

    for height, first in result.pads:
        if not height:
            continue
        top = (BASE_ROW - height) * COLUMNS + first
        for index in range(4):
            result.cells[top + index] = (PAD_SURFACE, 7 if index in (0, 3) else 5)
            result.cells[top + COLUMNS + index] = (PAD_TRUSS[index], 12)
    return result


def differences(
    terrain: Terrain, screen: bytes, colours: bytes
) -> list[tuple[str, int, int, tuple[int, int], tuple[int, int]]]:
    """Cells of a live display that differ, as (kind, row, column, seen, wanted).

    Skips what other code draws over the ground: the status bar in row 24, the
    attract banner in row 0 and the dashboard in rows 1-5 from column 28.
    """
    wrong = []
    for row in range(12, 24):
        for column in range(COLUMNS):
            cell = row * COLUMNS + column
            seen = (screen[cell], colours[cell] & 15)
            wanted = terrain.cells.get(cell, (32, seen[1]))
            if seen != wanted:
                wrong.append(("ground", row, column, seen, wanted))
    for row in range(1, 8):
        for column in range(28 if row < 6 else COLUMNS):
            cell = row * COLUMNS + column
            seen = (screen[cell], colours[cell] & 15)
            wanted = terrain.stars.get(cell, (32, seen[1]))
            if seen != wanted:
                wrong.append(("star", row, column, seen, wanted))
    return wrong
