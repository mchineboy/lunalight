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
CREST, LIT, SHADED, UNDERSIDE = 220, 222, 225, 252
FIRST_CAVERN = 6  # level; every second level until 10, then all of them


@dataclass
class Terrain:
    """Cells are keyed by screen offset and hold (screen code, colour)."""

    cells: dict[int, tuple[int, int]] = field(default_factory=dict)
    stars: dict[int, tuple[int, int]] = field(default_factory=dict)
    heights: list[int] = field(default_factory=list)
    pads: list[tuple[int, int]] = field(default_factory=list)  # (height, column)
    used: int = 0
    roof: int = 0  # lower row of the cavern's roof, 0 without a cavern
    mouth: tuple[int, int] = (0, 0)  # columns from the pad outwards, direction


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
    add_cavern(result, level, lookup)
    return result


def add_cavern(result: Terrain, level: int, lookup: bytes) -> None:
    """Roof over the low pad, as src/cavern.s does it after the painter."""
    if level < FIRST_CAVERN or (level < 10 and level % 2):
        return
    low = [index for index, (height, _) in enumerate(result.pads) if 0 < height < 5]
    if not low:
        return
    index = low[-1]
    height, first = result.pads[index]
    cells, heights = result.cells, result.heights
    floor = BASE_ROW - height
    roof = result.roof = floor - (5 if level >= 18 else 6)
    cover = 3 if level >= 14 else 2

    left = first - (result.pads[index - 1][1] + 4 if index else 0)
    right = (result.pads[index + 1][1] if index < 4 else COLUMNS) - first - 4
    if right > left:
        step, room, edge, wall = 1, right, first + 4, first - 1
    else:
        step, room, edge, wall = -1, left, first - 1, first + 4
    result.mouth = (room, step)
    for column in range(edge, edge + step * room, step):
        top = BASE_ROW - heights[column]
        if top > floor:
            continue
        for row in range(top, floor + 1):
            cell = row * COLUMNS + column
            cells[cell] = (32, cells[cell][1])
        cells[(floor + 1) * COLUMNS + column] = (CREST, lookup[32])
    for column in (wall, wall - step):
        if not 0 <= column < COLUMNS or any(
            0 <= column - pad < 4 for _, pad in result.pads
        ):
            break
        top = BASE_ROW - heights[column]
        if top < roof - 1:
            continue
        cells[(roof - 1) * COLUMNS + column] = (CREST, lookup[32])
        for row in range(roof, max(top, roof) + 1):
            cells[row * COLUMNS + column] = (
                lookup[4 + ((column ^ row) & 3)],
                lookup[33],
            )
    for distance in range(1, cover + 1):
        column = wall + step * distance
        tip = distance == cover
        upper, lower = CREST, UNDERSIDE
        if tip:
            upper = SHADED if step > 0 else LIT
            lower = UNDERSIDE + (2 if step > 0 else 1)
        cells[(roof - 1) * COLUMNS + column] = (upper, lookup[32])
        cells[roof * COLUMNS + column] = (lower, lookup[33])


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
