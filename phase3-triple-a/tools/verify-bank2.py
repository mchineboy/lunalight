#!/usr/bin/env python3
"""Verify the canonical VIC-bank-2 package's layout and runtime behaviour.

Static checks read the packaged PRG segments; runtime checks drive VICE through
its binary monitor and record screenshots at the title, flight, pause and
explosion states. Every assertion prints the observed value so a failure names
the offending register or address instead of only the expectation.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import socket
import struct
import subprocess
import sys
import time
import traceback
import zlib
from pathlib import Path
from typing import Any

import terrain_model
from vice_monitor import ViceMonitor, finish_position_update

TITLE_NEEDLES = ("press f7 to start",)
FLIGHT_NEEDLES = ("vel", "fuel", "hor")
ATTRACT_NEEDLE = "attract"
F7 = b"\x88"
F1 = b"\x85"
CURSOR_RIGHT = b"\x1d"
CURSOR_DOWN = b"\x11"
PAUSE_TILE = 134
PAUSE_COLOR = 7
UNPAUSED_TILE = 160
# Procedural terrain paints the lunar glyphs of tools/make-title-charset.py
# (codes 192-231 plus crater 251) across the lower rows, and pad surfaces as
# screen code 100 with a green (5) body flanked by yellow (7) edge cells in
# colour RAM. Pads are placed by the RNG each game, so the harness proves the
# pads are *rendered* rather than asserting fixed positions.
TERRAIN_TILES = frozenset(range(192, 232)) | {251}
# Stars share the background with the terrain, so they latch $D01F like any other
# character. Line 630 ignores collisions until the lander is below Y 120, whose
# top edge is in character row 8, so stars are only safe in rows 0-7.
STAR_TILES = frozenset((248, 250))
STAR_LAST_ROW = 7
# src/dials.s draws the dashboard over whatever stars fall behind it. Each dial has
# twelve glyphs of its own, and the needle is inverted into them.
DASHBOARD = [(row, column) for row in range(1, 6) for column in range(28, 40)]
DIAL_CODE = 64
DIAL_BYTES = 96
READING_ROW = 4
READING_COLUMNS = {"vel": (28, 31), "fuel": (32, 36), "hor": (37, 40)}
PAD_SURFACE_TILE = 100
PAD_BODY_COLOR = 5
PAD_EDGE_COLOR = 7
# The refuel flag lives on sprite 4, pointer slot 243, coloured white and
# unexpanded. Its shape is patched into the spare sprite slot 243 whose
# VIC-bank-2 address is $BCC0. Sprite 5 carries the pennant field from slot 245
# at the same coordinates one priority step behind it, so the outline, emblem and
# mast read as white over blue: the Earth decoration's two-sprite layover, and
# its palette, applied to the flag. The mast and base sit on the front sprite
# against black sky, so the front sprite has to be the lighter of the pair, and
# neither colour may be 11 or 12 because the terrain is painted in those greys.
# The soundtrack belongs to the title screen alone. SYS 26880 points $0314 at
# the player loaded at $6900; SYS 26883 restores the KERNAL vector. SYS 27904 then
# hooks src/sound.s for flight and attract mode: jingles, and an ambience that
# leaves voice 1 to the engine, explosion and typing click.
SOUND_START = 0x6D00
SOUND_PLAYING = SOUND_START + 12
SOUND_EVENT = SOUND_START + 13
LEVEL_UP_NOTES = 5
CRASH_NOTES = 10
TERRAIN_START = 0x7100
DIALS_START = 0x6500
# src/fuel.s, behind the dials: how hard the game is, and the extra fuel it costs.
DIAL_SHAPES = 0x67D3 - DIALS_START  # 13 needle positions, 12 pixels each
STRESS = 0x6870
BURNED = 0x6871
# src/cavern.s: the alarm's remaining frames and tone, the roof's row, and the roof itself.
ALARM_WATCH = 0x7580
ALARM_PITCH = 0x7581
CAVERN_ROOF = 0x7582
CAVERN_START = 0x7A20
# src/dirge.s, the game-over music. Its third byte group is the "still playing" flag.
DIRGE_START = 0x6200
DIRGE_PLAYING = DIRGE_START + 6
# src/boom.s, the picture of the crash.
BOOM_START = 0x5F00
# src/eva.s, the scene after a landing: its mode and running bytes, and its state.
EVA_START = 0x5800
EVA_MODE = EVA_START + 6
EVA_RUNNING = EVA_START + 7
EVA_STATE = 0x7600
EVA_ART = 0x7718
EVA_SUIT, EVA_VISOR, EVA_CLOTH = 184, 185, 252
# The high score outlives CLR here: low, middle, high byte.
SAVED_HIGH_SCORE = 0x7710
MUSIC_START = 0x6900
MUSIC_END = 0x6D00
# The title song, at the bottom of BASIC's string space: src/music.s, segment SONG.
SONG_START = 0x9000
SONG_END = 0x93FF
# Missions and the ending, src/mission.s, behind the song: also in string space.
MISSION_START = 0x9400
MISSION_END = 0x9BFF
MISSION_NUMBER = MISSION_START + 12
MISSION_TARGET = MISSION_START + 13
RNG_START = 0x7800
# src/title.s owns the title's interrupt and hands the music its turns. Behind its
# three entry points it keeps the vector it replaced and its packed streams.
TITLE_START = 0x8000
TITLE_OLD_VECTOR = TITLE_START + 9
TITLE_STREAMS = TITLE_START + 11
TITLE_PICTURE = 0xE000
TITLE_POINTERS = 0xFFF8
# Sprites in the picture's VIC bank: lander, flame (three shapes), corner glint,
# black backing for the cabin windows, command module.
TITLE_SHAPE = 0xE4
TITLE_ENABLE = (0xDF, 0xFF)     # the glint, sprite 5, comes and goes
RNG_TABLE = 0x7C00
# Module addresses are bare decimals in BASIC, so a module that moved without its
# callers would jump into empty RAM, and a stale table base would quietly feed
# the terrain generator constant bytes instead of random ones.
MODULE_CALLS = {
    20: f"sys{EVA_START + 3}:sys{SOUND_START + 3}:sys{DIRGE_START + 3}:clr",
    50: f"hs=peek({SAVED_HIGH_SCORE})",
    725: f"poke{EVA_MODE},sk:sys{EVA_START}",
    830: f"sys{EVA_START + 3}:iflz=.then833",
    135: f"poke{STRESS},df+cg:poke{BURNED},.:",
    3200: f"tg=peek({MISSION_TARGET})",
    3210: f"sys{MISSION_START + 6}",
    3302: f"poke{MISSION_NUMBER},mi",
    3310: f"sys{MISSION_START}",
    3600: f"sys{SOUND_START + 3}:pokev+21,0:print\"{{clr}}\":sys{TITLE_START}:sys{MUSIC_START}",
    3610: f"sys{MISSION_START + 9}:sys{TITLE_START + 6}:sys{MUSIC_START + 3}:sys{SOUND_START}",
    535: f"fe=fe-peek({BURNED}):iffe<1thenfe=.",
    645: "gosub1330",
    1330: f"fe=fe-peek({BURNED}):poke{BURNED},.:iffe<1thenfe=.",
    1805: f"sys{SOUND_START + 9}",
    960: f"sys{EVA_START + 3}:sys{SOUND_START + 3}:sys{DIRGE_START}",
    965: f"peek({DIRGE_PLAYING})",
    967: f"sys{DIRGE_START + 3}",
    970: f"sys{SOUND_START}",
    1320: f"cr=1:gosub1330:sys{SOUND_START + 14}:sys{BOOM_START}:goto710",
    30: f"sys{RNG_START}:sys{TITLE_START}:sys{MUSIC_START}"
    f":gosub1020:sys{TITLE_START + 6}:sys{MUSIC_START + 3}"
    f":sys{SOUND_START}:gosub990",
    40: f"rb={RNG_TABLE}:",
    1020: f"sys{TITLE_START + 3}",
    1072: f"sl=peek({MUSIC_START + 6})+peek({MUSIC_START + 7})*256",
    600: f"poke{DIALS_START + 6},fv+128:poke{DIALS_START + 7},hm+128:fv=int(fe/256)"
    f":poke{DIALS_START + 9},fv:poke{DIALS_START + 8},fe-fv*256:sys{DIALS_START + 3}",
    770: f"ifcrthensys{SOUND_START + 9}:gosub1900",
    982: f"ck=peek({SOUND_PLAYING})",
    1100: f"iflv>1thensys{SOUND_START + 6}",
    1103: f"sys{RNG_START + 3}:poke{TERRAIN_START + 3},lv+(lv>255)*(lv-255)"
    f":sys{MISSION_START + 3}:sys{DIALS_START}:ri=peek({TERRAIN_START + 4})+256*peek({TERRAIN_START + 5})",
    1110: f"hh=peek({TERRAIN_START + 5}+i):cs=peek({TERRAIN_START + 10}+i)",
}
MODULE_ENTRIES = {
    SOUND_START, SOUND_START + 3, SOUND_START + 6, SOUND_START + 9,
    TITLE_START, TITLE_START + 3, TITLE_START + 6,
    DIRGE_START, DIRGE_START + 3, SOUND_START + 14, BOOM_START,
    EVA_START, EVA_START + 3,
    MISSION_START, MISSION_START + 3, MISSION_START + 6, MISSION_START + 9,
    DIALS_START, DIALS_START + 3, MUSIC_START, MUSIC_START + 3, RNG_START, RNG_START + 3, RNG_START + 12,
}
TITLE_D018 = 0x12
FLIGHT_D018 = 0x12
TITLE_CHARSET_ADDRESS = 0x8800
CHARSET_END = 0x8FFF
# MEMSIZ must stay at $A000 on the title as well as in flight. Lowering it to
# the title character page put the top of the descending string heap at $87FF,
# straight over the sprite pointers at $87F8-$87FF, so the forced collection in
# line 840 rewrote them the first time a round ended. The heap is kept clear of the
# title song at $9000 by that collection instead, not by a MEMSIZ guard.
FLIGHT_MEMSIZ = 0xA000
# The lander graphic fills its 24-pixel sprite, so its centre sits half a sprite
# right of the $D000 value the landing verdict reads.
SPRITE_CENTRE_OFFSET = 12
FLAG_SLOT = 243
FLAG_POINTER_INDEX = 4
FLAG_SPRITE_COLOR = 1
FIELD_SLOT = 245
FIELD_POINTER_INDEX = 5
FIELD_SPRITE_COLOR = 6
LEM_FILL_SLOTS = (246, 247, 248, 249, 250)
LEM_FILL_ATTITUDES = dict(zip(LEM_FILL_SLOTS, (187, 188, 189, 193, 194)))
LEM_FILL_POINTER_INDEX = 1
LEM_FILL_SPRITE_COLOR = 0
EXHAUST_POINTER_INDEX = 6
DUST_SLOT = 251
# Rows of the flag shape the pennant (and therefore the field block) occupies.
PENNANT_ROWS = 12
# The cosmetic orbiting command module lives on sprite 7, pointer slot 244,
# light grey. Sprite 7 is otherwise explosion-only, so the flight loop has to
# re-establish it after every round.
MODULE_SLOT = 244
MODULE_POINTER_INDEX = 7
MODULE_SPRITE_COLOR = 15
MODULE_SPRITE_Y = 55
# Shapes patched into spare slots of the original payload by make-shapes.py.
PATCHED_SLOTS = (FLAG_SLOT, MODULE_SLOT, FIELD_SLOT) + LEM_FILL_SLOTS + (DUST_SLOT,)
FLIGHT_POINTERS = {
    2: 253,
    3: 254,
    FIELD_POINTER_INDEX: FIELD_SLOT,
    MODULE_POINTER_INDEX: MODULE_SLOT,
}
# Explosion shapes: the bank-0 fallback shows the original ones on sprites 4-7. The
# canonical build draws its own on sprites 0, 1, 6 and 7 (src/boom.s), 12 frames for
# each quarter, then the two pieces of the lander.
REFERENCE_EXPLOSION_POINTERS = (203, 242)
EXPLOSION_START = 0xA000
EXPLOSION_FRAMES = 12
EXPLOSION_POINTERS = range(128, 128 + EXPLOSION_FRAMES)
# $D015 enable masks the flight loop writes: coast keeps the lander, its black
# interior fill, the two decoration sprites, the flag pair and command module
# (all but exhaust sprite 6 = 191); thrust enables all eight sprites.
COAST_ENABLE = 191
THRUST_ENABLE = 255
# Sprite pointers the source POKEs during flight, the added shapes and explosion.
USED_POINTERS = (
    tuple(range(187, 203))
    + PATCHED_SLOTS
    + (253, 254)
)
# Landing evaluation and explosion presentation must stay identical to the
# bank-0 fallback source; these are the BASIC line numbers that implement them.
LANDING_LINES = (
    630, 635, 640, 641, 642, 644, 649, 650, 670, 680, 690, 695, 696, 700,
    710, 720, 730, 740, 744, 746, 748, 750, 752, 753, 754, 755, 760, 775,
    778, 780, 785, 790, 795, 840,
)
# The bank-2 crash post-mortem must know a crash happened off-pad, and the only
# place that fact exists is the pad-failure fallthrough. Allow exactly that
# marker as a prefix; the bank-0 statement it precedes still has to match
# byte for byte, so the landing decision itself remains unchanged.
LANDING_LINE_PREFIXES = {700: "xz=1:"}
# Crash post-mortem strings. Each crash prints exactly one line: either a cause
# chosen from the crash state or a consequence read from the DATA table, picked
# by a coin flip off the RNG table, so a single descent can only show one tier.
CRASH_CAUSES = (
    "you rearranged the landscape",
    "boulders are not landing pads",
    "you cartwheeled",
    "lems do not land sideways",
    "new crater",
)
CRASH_CONSEQUENCES = (
    "salvage crews found one boot",
    "houston is billing your estate",
    "taxpayers demand an inquiry",
    "your damage deposit is forfeit",
    "next of kin have been notified",
    "underwriters call it pilot error",
    "you also flattened the flag",
    "the parked rover is now scrap",
    "another 100 megabucks well spent",
    "aux tanks are now lunar confetti",
    "your crater needs its own postcode",
    "mission control muted your channel",
    "your flight recorder just resigned",
)


def decode_screen(data: bytes) -> list[str]:
    def decode(value: int) -> str:
        value &= 0x7F
        if value in (0, 32):
            return " "
        if 1 <= value <= 26:
            return chr(value + 96)
        if 65 <= value <= 90:
            return chr(value + 32)
        if 32 <= value <= 63:
            return chr(value)
        return " "

    return [
        "".join(decode(value) for value in data[row : row + 40]).rstrip()
        for row in range(0, 1000, 40)
    ]


def write_png(path: Path, width: int, height: int, pixels: bytes, palette: bytes) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    for row in range(height):
        raw.append(0)
        raw.extend(pixels[row * width : (row + 1) * width])
    table = bytearray(palette[: 256 * 3])
    table.extend(b"\0" * (256 * 3 - len(table)))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
        + chunk(b"PLTE", bytes(table))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


class Report:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.facts: dict[str, Any] = {}
        self.notes: list[str] = []
        self.screenshots: list[str] = []

    def check(self, name: str, passed: bool, observed: Any, expected: Any) -> bool:
        self.checks.append(
            {
                "check": name,
                "passed": bool(passed),
                "observed": observed,
                "expected": expected,
            }
        )
        return bool(passed)

    def equal(self, name: str, observed: Any, expected: Any) -> bool:
        return self.check(name, observed == expected, observed, expected)

    def note(self, text: str) -> None:
        self.notes.append(text)

    @property
    def failures(self) -> list[dict[str, Any]]:
        return [entry for entry in self.checks if not entry["passed"]]


def load_prg(path: Path) -> tuple[int, bytes]:
    data = path.read_bytes()
    if len(data) < 3:
        raise RuntimeError(f"{path}: too short to be a PRG")
    return int.from_bytes(data[:2], "little"), data[2:]


def hexrange(start: int, length: int) -> str:
    return f"${start:04X}-${start + length - 1:04X}"


def static_layout(args: argparse.Namespace, report: Report) -> dict[str, Any]:
    full_addr, full = load_prg(args.prg)
    code_addr, code = load_prg(args.code_prg)
    sprite_addr, sprites = load_prg(args.sprite_prg)
    original_addr, original = load_prg(args.original_sprite_prg)

    code_end = code_addr + len(code) - 1
    sprite_end = sprite_addr + len(sprites) - 1
    bank_base = args.vic_bank * 0x4000
    slot_offsets = {slot: slot * 64 - original_addr for slot in PATCHED_SLOTS}
    flag_block_bank2 = bank_base + FLAG_SLOT * 64
    layout = {
        "full_artifact": hexrange(full_addr, len(full)),
        "code": hexrange(code_addr, len(code)),
        "code_end": f"${code_end:04X}",
        "relocated_sprites": hexrange(sprite_addr, len(sprites)),
        "vic_bank": f"${bank_base:04X}-${bank_base + 0x3FFF:04X}",
        "patched_slots": {
            slot: f"${bank_base + slot * 64:04X}" for slot in PATCHED_SLOTS
        },
        "flag_block_bank2_address": f"${flag_block_bank2:04X}",
    }

    if args.title_prg is not None:
        embedded = {}
        for path in (args.title_prg, args.title_art_prg):
            address, body = load_prg(path)
            start = address - full_addr
            embedded[hexrange(address, len(body))] = full[start : start + len(body)] == body
        report.check(
            "static.title_module_embedded",
            load_prg(args.title_prg)[0] == TITLE_START and all(embedded.values()),
            embedded,
            f"title code at ${TITLE_START:04X} and its picture, both byte for byte",
        )

    if args.title_charset is not None:
        charset_addr, charset = load_prg(args.title_charset)
        charset_offset = charset_addr - full_addr
        resident = full[charset_offset : charset_offset + len(charset)]
        report.equal("static.title_charset_load_address", charset_addr, TITLE_CHARSET_ADDRESS)
        report.equal("static.title_charset_size", len(charset), 2048)
        report.check(
            "static.title_charset_embedded_at_$8800",
            charset_offset >= 0 and resident == charset,
            f"{args.title_charset.name} ${charset_addr:04X}-${charset_addr + len(charset) - 1:04X}",
            "the complete title charset embedded at $8800",
        )

    # The relocated sprite must be the original shapes with the added shapes
    # patched into spare slots, its load address moved into VIC bank 2, and
    # nothing else changed. Comparing against both the raw original and the
    # patched build proves exactly which 64-byte blocks the shapes occupy.
    if args.patched_sprite_prg is not None:
        patched_addr, patched = load_prg(args.patched_sprite_prg)
        report.equal(
            "static.patched_source_load_address",
            f"${patched_addr:04X}",
            f"${original_addr:04X}",
        )
        report.check(
            "static.sprite_payload_matches_patched_source",
            sprites == patched,
            f"{len(sprites)} bytes, "
            f"{sum(1 for a, b in zip(sprites, patched) if a != b)} differ from "
            f"{args.patched_sprite_prg.name}",
            f"rebased payload identical to {args.patched_sprite_prg.name}",
        )
    differ = [i for i, (a, b) in enumerate(zip(sprites, original)) if a != b]
    only_patched = bool(differ) and all(
        any(off <= i < off + 64 for off in slot_offsets.values()) for i in differ
    )
    report.check(
        "static.only_patched_slots_differ_from_original",
        only_patched and len(sprites) == len(original),
        f"{len(differ)} byte(s) differ, "
        f"{'all' if only_patched else 'some'} inside slots "
        + ", ".join(
            f"{slot} (offset {off}-{off + 63})" for slot, off in slot_offsets.items()
        ),
        "only the 64-byte blocks of slots "
        + ", ".join(str(slot) for slot in PATCHED_SLOTS)
        + f" differ from {args.original_sprite_prg.name}",
    )
    # A C64 sprite is 63 bytes; the 64th byte of each slot is unused padding, so
    # make-shapes.py treats a slot as spare when its first 63 bytes are empty.
    spare_before = {
        slot: sum(1 for b in original[off : off + 63] if b)
        for slot, off in slot_offsets.items()
    }
    shaped_after = {
        slot: sum(1 for b in sprites[off : off + 63] if b)
        for slot, off in slot_offsets.items()
    }
    report.check(
        "static.patched_slots_were_spare_now_hold_shapes",
        not any(spare_before.values()) and all(shaped_after.values()),
        {"original_nonzero": spare_before, "patched_nonzero": shaped_after},
        "shape bytes of slots "
        + ", ".join(str(slot) for slot in PATCHED_SLOTS)
        + " empty in the original, non-empty after patching",
    )
    fill_outside: dict[int, list[tuple[int, int]]] = {}
    for slot, attitude in LEM_FILL_ATTITUDES.items():
        fill_off = slot_offsets[slot]
        outline_off = attitude * 64 - original_addr
        outside: list[tuple[int, int]] = []
        for row in range(21):
            outline_x = [
                x
                for x in range(24)
                if original[outline_off + row * 3 + x // 8] & (0x80 >> (x % 8))
            ]
            for x in range(24):
                filled = sprites[fill_off + row * 3 + x // 8] & (0x80 >> (x % 8))
                if filled and (
                    len(outline_x) < 2
                    or x < min(outline_x)
                    or x > max(outline_x)
                ):
                    outside.append((x, row))
        if outside:
            fill_outside[slot] = outside
    report.check(
        "static.lem_fill_pixels_within_outline_envelopes",
        not fill_outside,
        fill_outside,
        "every black fill pixel lies between outline pixels on the matching "
        "lander attitude's scanline",
    )
    report.equal(
        "static.sprite_bank_offset_preserved",
        f"${sprite_addr - bank_base:04X}",
        f"${original_addr:04X}",
    )
    report.check(
        "static.flag_block_maps_to_bank2_address",
        flag_block_bank2 == 0xBCC0
        and sprite_addr <= flag_block_bank2
        and flag_block_bank2 + 63 <= sprite_end,
        f"slot {FLAG_SLOT} -> ${flag_block_bank2:04X}",
        f"$BCC0 inside {layout['relocated_sprites']}",
    )
    report.check(
        "static.sprites_clear_of_code",
        sprite_addr > code_end,
        f"code ends ${code_end:04X}, sprites start ${sprite_addr:04X}",
        "sprite start above code end",
    )
    report.check(
        "static.old_sprite_region_free_of_sprites",
        sprite_addr > original_addr + len(original) - 1,
        f"sprites now {hexrange(sprite_addr, len(sprites))}",
        f"nothing at {hexrange(original_addr, len(original))}",
    )
    report.check(
        "static.full_artifact_covers_relocated_sprites",
        full_addr <= sprite_addr and full_addr + len(full) - 1 >= sprite_end,
        layout["full_artifact"],
        f"covers {layout['relocated_sprites']}",
    )

    pointer_addresses = {
        pointer: bank_base + pointer * 64 for pointer in USED_POINTERS
    }
    lowest = min(pointer_addresses.values())
    highest = max(pointer_addresses.values()) + 63
    layout["used_pointer_span"] = f"${lowest:04X}-${highest:04X}"
    report.check(
        "static.used_pointer_blocks_inside_loaded_sprites",
        sprite_addr <= lowest and highest <= sprite_end,
        layout["used_pointer_span"],
        f"inside {layout['relocated_sprites']}",
    )
    report.check(
        "static.used_pointer_blocks_inside_vic_bank",
        highest <= bank_base + 0x3FFF,
        f"${highest:04X}",
        f"<= ${bank_base + 0x3FFF:04X}",
    )
    if args.rng_prg is not None:
        rng_addr, rng = load_prg(args.rng_prg)
        rng_end = rng_addr + len(rng) - 1
        layout["rng"] = hexrange(rng_addr, len(rng))
        report.equal(
            "static.rng_cpu_side_load_range",
            hexrange(rng_addr, len(rng)),
            f"${RNG_START:04X}-${RNG_TABLE + 0x3FF:04X}",
        )
        report.check(
            "static.rng_clear_of_code_and_sprites",
            rng_addr > code_end and rng_end < sprite_addr,
            f"code ends ${code_end:04X}, rng {hexrange(rng_addr, len(rng))}, "
            f"sprites start ${sprite_addr:04X}",
            "rng sits above code and below the relocated sprites",
        )
        report.check(
            "static.full_artifact_covers_rng",
            full_addr <= rng_addr and full_addr + len(full) - 1 >= rng_end,
            layout["full_artifact"],
            f"covers {layout['rng']}",
        )
    if args.song_prg is not None:
        song_addr, song = load_prg(args.song_prg)
        layout["song"] = hexrange(song_addr, len(song))
        offset = song_addr - full_addr
        report.check(
            "static.title_song_embedded",
            song_addr == SONG_START > CHARSET_END
            and song_addr + len(song) - 1 <= SONG_END
            and full[offset : offset + len(song)] == song,
            layout["song"],
            f"${SONG_START:04X}-${SONG_END:04X}, behind the character set",
        )

    if args.mission_prg is not None:
        mission_addr, missions = load_prg(args.mission_prg)
        layout["missions"] = hexrange(mission_addr, len(missions))
        offset = mission_addr - full_addr
        report.check(
            "static.missions_embedded",
            mission_addr == MISSION_START
            and mission_addr + len(missions) - 1 <= MISSION_END
            and full[offset : offset + len(missions)] == missions,
            layout["missions"],
            f"${MISSION_START:04X}-${MISSION_END:04X}, behind the song",
        )

    if args.music_prg is not None:
        eva_addr, eva = load_prg(args.eva_prg)
        layout["eva"] = hexrange(eva_addr, len(eva))
        boom_addr, boom = load_prg(args.boom_prg)
        layout["boom"] = hexrange(boom_addr, len(boom))
        dirge_addr, dirge = load_prg(args.dirge_prg)
        layout["dirge"] = hexrange(dirge_addr, len(dirge))
        dials_addr, dials = load_prg(args.dials_prg)
        layout["dials"] = hexrange(dials_addr, len(dials))
        music_addr, music = load_prg(args.music_prg)
        layout["music"] = hexrange(music_addr, len(music))
        terrain_addr, terrain = load_prg(args.terrain_prg)
        layout["terrain"] = hexrange(terrain_addr, len(terrain))
        sound_addr, sound = load_prg(args.sound_prg)
        layout["sound"] = hexrange(sound_addr, len(sound))
        layout["code_growth_ceiling"] = f"${eva_addr - 1:04X}"
        layout["code_headroom_bytes"] = eva_addr - 1 - code_end
        layout["headroom_under_old_sprite_layout_bytes"] = original_addr - 1 - code_end
        report.check(
            "static.growth_ceiling_above_old_sprite_start",
            eva_addr - 1 > original_addr,
            f"ceiling ${eva_addr - 1:04X} (eva start - 1), old sprite start "
            f"${original_addr:04X}, code ends ${code_end:04X}",
            "the reachable ceiling lies past the freed sprite region",
        )
        if args.rng_prg is not None:
            rng_addr, rng = load_prg(args.rng_prg)
            report.check(
                "static.assets_in_ascending_order",
                code_end < eva_addr == EVA_START
                and eva_addr + len(eva) - 1 < boom_addr == BOOM_START
                and boom_addr + len(boom) - 1 < dirge_addr == DIRGE_START
                and dirge_addr + len(dirge) - 1 < dials_addr == DIALS_START
                and dials_addr + len(dials) - 1 < music_addr == MUSIC_START
                and music_addr + len(music) - 1 < sound_addr == SOUND_START
                and sound_addr + len(sound) - 1 < terrain_addr == TERRAIN_START
                and terrain_addr + len(terrain) - 1 < rng_addr
                and rng_addr + len(rng) - 1 < sprite_addr,
                f"code end ${code_end:04X} < eva ${eva_addr:04X} < boom ${boom_addr:04X} < dirge ${dirge_addr:04X} < dials ${dials_addr:04X} < music ${music_addr:04X} < sound ${sound_addr:04X} < terrain ${terrain_addr:04X} < "
                f"rng ${rng_addr:04X} < sprites ${sprite_addr:04X}",
                "code, eva $5800, boom $5F00, dirge $6200, dials $6500, music $6900, sound $6D00, terrain $7100, rng $7800, sprites $AE7C in ascending order",
            )
        art_addr, art = load_prg(Path(f"{args.eva_prg}.art"))
        layout["eva_shapes"] = hexrange(art_addr, len(art))
        offset = art_addr - full_addr
        report.check(
            "static.landing_scene_shapes_embedded",
            art_addr == EVA_ART > SAVED_HIGH_SCORE + 2
            and art_addr + len(art) <= RNG_START
            and full[offset : offset + len(art)] == art,
            layout["eva_shapes"],
            "between the saved high score and the random numbers",
        )
        explosion_addr, explosion = load_prg(args.explosion_prg)
        layout["explosion"] = hexrange(explosion_addr, len(explosion))
        offset = explosion_addr - full_addr
        report.check(
            "static.explosion_shapes_embedded",
            explosion_addr == EXPLOSION_START
            and explosion_addr + len(explosion) <= sprite_addr
            and full[offset : offset + len(explosion)] == explosion,
            layout["explosion"],
            "the explosion loads at $A000, below the other sprites",
        )
        palettes = load_explosion_tool().PALETTES
        report.check(
            "static.explosion_palette_matches_its_drawing",
            len(palettes) == EXPLOSION_FRAMES
            and b"".join(bytes(shade) for shade in zip(*palettes)) in boom,
            f"{len(palettes)} frames",
            "src/boom.s colours every frame as tools/make-explosion.py drew it",
        )
    if args.filler is not None:
        start, end, value = args.filler
        offset = start - full_addr
        span = full[offset : end - full_addr + 1]
        layout["filler"] = {
            "range": f"${start:04X}-${end:04X}",
            "value": f"0x{value:02x}",
            "bytes": len(span),
        }
        report.check(
            "static.filler_present_in_artifact",
            len(span) == end - start + 1 and set(span) == {value},
            f"{len(span)} bytes, distinct values {sorted(set(span))[:4]}",
            f"{end - start + 1} bytes of 0x{value:02x}",
        )
        report.check(
            "static.filler_clear_of_sprites",
            end < sprite_addr,
            f"filler ends ${end:04X}, sprites start ${sprite_addr:04X}",
            "no overlap",
        )
    report.facts["layout"] = layout
    return layout


def source_lines(path: Path) -> dict[int, str]:
    lines: dict[int, str] = {}
    for raw in path.read_text().splitlines():
        match = re.match(r"\s*(\d+)\s(.*)$", raw)
        if match:
            lines[int(match.group(1))] = match.group(2).rstrip()
    return lines


def _normalize(text: str) -> str:
    return text.replace(" ", "")


def landing_logic(args: argparse.Namespace, report: Report) -> None:
    """Prove the generic pad-metadata landing verdict, scoring and refuel.

    The promoted bank-2 source replaces the bank-0 hard-coded landing windows
    with a loop over the RNG-generated pad arrays. This check pins that generic
    logic to the source: the verdict gate must use tilt, upright-shape and the
    float velocity threshold 5, the pad loop must test the px/pw x-window and the
    py altitude window, award pb() points, mark off-pad crashes, and refuel from
    the rf() metadata. Scoring lines that are physics-shared with the bank-0
    fallback source are held byte-identical against it.

    px() is the sprite-X of a pad's left edge, so the verdict has to compare the
    lander's centre rather than its left edge. Line 649 therefore carries the
    half-sprite offset; without it the generated windows sit 12 pixels right of
    the craft and the centre bonus at line 740 is unreachable.
    """
    variant = source_lines(args.bank2_source)

    calls_differ = [
        line
        for line, expected in MODULE_CALLS.items()
        if expected not in _normalize(variant.get(line, ""))
    ]
    stray_calls = sorted(
        {int(n) for text in variant.values() for n in re.findall(r"sys(\d+)", text)}
        - MODULE_ENTRIES
    )
    report.check(
        "static.basic_calls_match_module_addresses",
        not calls_differ and not stray_calls,
        {"differing_lines": calls_differ, "unknown_sys_targets": stray_calls},
        f"dials at ${DIALS_START:04X}, sound at ${SOUND_START:04X}, terrain at ${TERRAIN_START:04X}, music at ${MUSIC_START:04X}, rng at ${RNG_START:04X}, table at "
        f"${RNG_TABLE:04X}, and no SYS to any other address",
    )

    # (line, substring that must appear once whitespace is removed)
    required = {
        642: "ifp<>187goto1320",
        644: "ifint(m2)>5goto1320",
        649: f"pf=int(pp)+{SPRITE_CENTRE_OFFSET}:ife2thenpf=pf+256",
        650: "fori=1to5",
        660: "ifpf<px(i)orpf>=px(i)+pw(i)*8then690",
        670: "ifabs(po-py(i))>4then690",
        680: "lz=i:tp=tp+pb(i)",
        690: "next",
        700: "iflz=.thenxz=1:goto1320",
        705: "ifrf(lz)<>.andfe<=399+df*3thenfe=1000:e7=1",
        # Line 720 would switch the module and the flag off for a frame.
        706: f"gosub1700:gosub1210:pokev+21,{COAST_ENABLE}:goto725",
        1700: f"pokepn+6,{DUST_SLOT}",
    }
    missing = [line for line in required if line not in variant]
    differing = [
        line
        for line in required
        if line in variant
        and _normalize(required[line]) not in _normalize(variant[line])
    ]
    report.check(
        "landing.generic_pad_verdict_logic",
        not missing and not differing,
        {"missing": missing, "differing": differing},
        "verdict/threshold/pad-loop/refuel lines present with generic pad "
        "metadata (px/pw/py/pb/rf) and float velocity threshold 5",
    )

    difficulty_logic(variant, report)

    # A landing with a foot past the pad earns nothing. Work out from the lander's own
    # shape which positions those are, and compare them with the limit in line 702.
    sprite_addr, sprites = load_prg(args.sprite_prg)
    upright = args.vic_bank * 0x4000 + 187 * 64 - sprite_addr
    rows = [
        int.from_bytes(sprites[upright + row * 3 : upright + row * 3 + 3], "big")
        for row in range(21)
    ]
    feet = [column for column in range(24) if [r for r in rows if r][-1] >> 23 - column & 1]
    left_foot = [column for column in feet if column < 12]
    right_foot = [column for column in feet if column >= 12]
    limit = re.search(r"ifabs\(ht\)>([\d.]+)thensk=2\+\(ht>0\):goto706",
                      _normalize(variant.get(702, "")))
    wrong = []
    for centre in range(32):
        left = centre - SPRITE_CENTRE_OFFSET
        expected = (
            1 if left + min(right_foot) > 31 else 2 if left + max(left_foot) < 0 else 0
        )
        height = centre - 15.5
        got = (1 if height > 0 else 2) if limit and abs(height) > float(limit[1]) else 0
        if got != expected:
            wrong.append((centre, got, expected))
    report.check(
        "landing.one_leg_limit_matches_the_feet",
        limit is not None and "ht=pf-px(lz)-15.5" in _normalize(variant[702]) and not wrong,
        {"line_702": variant.get(702), "feet": feet, "wrong": wrong},
        "a foot that touches the pad counts; 1 the right foot missed, 2 the left",
    )
    stuck = {
        735: "ifskthen1800",
        1805: "sk=.:nm=nm-1:n2=n2-7:lz=.",
        1810: "gosub982:goto785",
    }
    stuck_diff = [
        line
        for line, expected in stuck.items()
        if _normalize(expected) not in _normalize(variant.get(line, ""))
    ]
    report.check(
        "landing.one_leg_earns_nothing",
        not stuck_diff,
        {"differing": stuck_diff},
        "lines 740-780 are skipped, a lander is lost and the level is flown again",
    )

    # Line 720 is held byte-identical to the bank-0 fallback, and it writes
    # $D010=fm, which clears the lander's X-MSB. A craft that touched down past
    # sprite X 255 (e2=1) would therefore jump 256 pixels left off its pad. The
    # bit is restored in the bank-2-only module routine that 720 gosubs.
    msb_restore = "ife2thenpokev+16,fh"
    report.check(
        "landing.lander_x_msb_restored_on_pad",
        1214 in variant and _normalize(msb_restore) in _normalize(variant[1214]),
        {"line_1214": variant.get(1214)},
        "the successful-landing path restores the lander's X-MSB so a craft that "
        "lands past sprite X 255 stays on its pad instead of snapping 256px left",
    )
    # The flag layover is two sprites deep, so its colours land in adjacent VIC
    # registers: $D02B (v+43) for the front sprite and $D02C (v+44) for the field
    # behind it. Sprite 5's power-on colour is already blue, so a field colour
    # POKEd one register too high still renders correctly by accident; only the
    # source text distinguishes the intended write from that coincidence.
    layover = {
        1210: "poke34812,243:pokev+8,fx:pokev+9,fy:pokev+43,"
        f"{FLAG_SPRITE_COLOR}",
        1211: f"poke34813,{FIELD_SLOT}:pokev+10,fx:pokev+11,fy:pokev+44,"
        f"{FIELD_SPRITE_COLOR}",
        1212: "pokev+21,peek(v+21)or162",
    }
    layover_diff = [
        line
        for line, expected in layover.items()
        if line not in variant or _normalize(expected) not in _normalize(variant[line])
    ]
    report.check(
        "flight.flag_layover_register_arithmetic",
        not layover_diff,
        {
            "differing": layover_diff,
            "lines": {line: variant.get(line) for line in layover},
        },
        f"flag colour to $D02B, field slot {FIELD_SLOT} and colour to $D02C at the "
        "flag's coordinates, and $D015 bits 1, 5 and 7 restored after line 720",
    )
    lem_fill = {
        130: "p=187:f=246",
        135: "pokev+40,0:pokev+45,8",
        185: "f=p+59:ifp>189thenf=p+56",
        187: "pokepn,p:pokepn+1,f:pokepn+6,p+8",
        220: "pokev+21,255",
        235: "pokev+21,191",
        430: "pokev,pp:pokev+1,po:pokev+2,pp:pokev+3,po",
        435: "ifqthenpokev+12,pp:pokev+13,po",
        1197: "fx=px(rz)-3:fm=.",
        1198: "fh=67+fm:fy=py(rz)-5:gosub1210",
        1212: "pokev+21,peek(v+21)or162",
    }
    lem_fill_diff = [
        line
        for line, expected in lem_fill.items()
        if line not in variant or _normalize(expected) not in _normalize(variant[line])
    ]
    report.check(
        "flight.lander_fill_register_arithmetic",
        not lem_fill_diff,
        {
            "differing": lem_fill_diff,
            "lines": {line: variant.get(line) for line in lem_fill},
        },
        "sprite 1 black fill tracks the attitude and position, sprite 6 carries "
        "the conditional exhaust, and enable/MSB masks include both",
    )
    report.check(
        "landing.generated_pads_are_four_glyphs_wide",
        1142 in variant and "pw(i)=4" in _normalize(variant[1142]),
        {"line_1142": variant.get(1142)},
        "every generated landing pad is exactly four character cells wide",
    )

    progression = {
        831: "df=df+6",
        832: "goto3200",
        3290: "lv=lv+1:gosub1100:pokev+16,fm:pokev+21,188",
        837: "pokev+1,28:pokev+3,28:pokev+13,28",
        970: "lv=1:om=.:sv=.:gosub986:gosub1100:goto840",
        1100: "a$=\"{lgrn}level\"+str$(lv):gosub987",
        1103: "poke28931,lv+(lv>255)*(lv-255)",
        1110: "pw(i)=.:rf(i)=.:ifhh=.then1160",
        1160: "next:poke679,45:sys30732:gosub986",
        1153: "pb(i)=pb(i)+50*lv-50",
        1923: "ifal=akorpw(al)=.orlv>5andrf(al)then",
    }
    progression_diff = [
        line
        for line, expected in progression.items()
        if _normalize(expected) not in _normalize(variant.get(line, ""))
    ]
    report.check(
        "progression.source_rules",
        not progression_diff,
        {"differing": progression_diff},
        "level step, level message shown while drawing, off-screen lander parking, "
        "restart at level 1, pad thinning, "
        "pad value step, and a demo that never targets a missing pad",
    )

    planned_miss = {
        1925: "tx=px(al)+4:af=(af+1)and3:ifaf=.thentx=px(al)-16",
        1926: "ap=.:wo=.:return",
    }
    planned_miss_diff = [
        line
        for line, expected in planned_miss.items()
        if line not in variant
        or _normalize(expected) not in _normalize(variant[line])
    ]
    report.check(
        "attract.every_fourth_approach_deliberately_misses",
        not planned_miss_diff,
        {
            "differing": planned_miss_diff,
            "lines": {line: variant.get(line) for line in planned_miss},
        },
        "the demo centres three approaches, then aims outside the pad on the fourth",
    )

    # The demo plays one game and hands the screen back to the title for a fresh
    # idle wait. Clearing nf first is load-bearing: the shared message routine
    # ends at 984, which sends a game-over message into the F7 wait at 960, so a
    # demo that kept nf set would stall there instead of restarting.
    attract_exit = "ifnfthenifamthennf=.:gosub982:goto20"
    report.check(
        "attract.game_over_returns_to_title",
        792 in variant and _normalize(attract_exit) in _normalize(variant[792]),
        {"line_792": variant.get(792)},
        "attract game over announces itself and restarts at line 20 rather than "
        "resetting lives and flying on indefinitely",
    )

    # Scoring arithmetic shared with the bank-0 fallback (velocity, tilt and fuel
    # penalties plus the running total) must remain byte-identical.
    canonical = source_lines(args.canonical_source) if args.canonical_source else {}
    shared_scoring = (752, 753, 754, 755, 760)
    scoring_diff = [
        line
        for line in shared_scoring
        if line not in variant
        or (line in canonical and canonical[line] != variant[line])
    ]
    report.check(
        "landing.shared_scoring_identical",
        not scoring_diff,
        {"differing": scoring_diff},
        "velocity/tilt/fuel penalty and running-total lines byte-identical",
    )
    report.facts["landing_source_lines"] = {
        line: variant.get(line) for line in sorted(set(required) | set(shared_scoring))
    }


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Session:
    def __init__(
        self,
        args: argparse.Namespace,
        prg: Path | None = None,
        screen_base: int | None = None,
        pointer_base: int | None = None,
        shot_prefix: str | None = None,
        control_port_io: bool = False,
        warp: bool = False,
    ):
        self.args = args
        self.prg = prg if prg is not None else args.prg
        self.screen_base = args.screen_base if screen_base is None else screen_base
        self.pointer_base = args.pointer_base if pointer_base is None else pointer_base
        self.shot_prefix = args.shot_prefix if shot_prefix is None else shot_prefix
        self.port = free_port()
        args.log.parent.mkdir(parents=True, exist_ok=True)
        args.shot_dir.mkdir(parents=True, exist_ok=True)
        self.exit_shot = args.shot_dir / f"{self.shot_prefix}-exit.png"
        self.exit_shot.unlink(missing_ok=True)
        command = [
            args.vice,
            "-default",
            "-seed",
            str(args.seed),
            "+autostart-delay-random",
            "-sounddev",
            "dummy",
            "-binarymonitor",
            "-binarymonitoraddress",
            f"ip4://127.0.0.1:{self.port}",
            "-exitscreenshot",
            str(self.exit_shot),
        ]
        if control_port_io:
            command.extend(("-controlport2device", "37"))
        if warp:
            command.append("-warp")
        command.extend(("-autostart", str(self.prg.resolve())))
        self.log = args.log.open("ab")
        self.vice = subprocess.Popen(
            command, stdout=self.log, stderr=subprocess.STDOUT
        )
        self.monitor: ViceMonitor | None = ViceMonitor(
            "127.0.0.1", self.port, timeout=15.0
        )
        self.ram = self.monitor.banks().get("ram", ViceMonitor.BANK_RAM)
        self.screenshots: list[str] = []

    def close(self) -> None:
        if self.monitor is not None:
            try:
                self.monitor.quit()
            except (ConnectionError, OSError, RuntimeError):
                pass
            self.monitor.close()
            self.monitor = None
        if self.vice.poll() is None:
            try:
                self.vice.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.vice.terminate()
                try:
                    self.vice.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.vice.kill()
                    self.vice.wait()
        self.log.close()

    def screen_codes(self) -> bytes:
        assert self.monitor is not None
        return self.monitor.memory_paused(self.screen_base, self.screen_base + 0x03E7)

    def screen(self) -> list[str]:
        return decode_screen(self.screen_codes())

    def wait_for_screen(self, needles: tuple[str, ...], timeout: float) -> list[str]:
        assert self.monitor is not None
        deadline = time.monotonic() + timeout
        last: list[str] = []
        while time.monotonic() < deadline:
            last = self.screen()
            self.monitor.resume()
            joined = "\n".join(last).lower()
            if all(needle in joined for needle in needles):
                return last
            time.sleep(0.01)
        raise TimeoutError(
            f"timed out waiting for {', '.join(needles)}; screen was:\n"
            + "\n".join(last)
        )

    def snapshot(self, name: str) -> Path:
        assert self.monitor is not None
        width, height, pixels, _ = self.monitor.display()
        palette = self.monitor.palette()
        path = self.args.shot_dir / f"{self.shot_prefix}-{name}.png"
        write_png(path, width, height, pixels, palette)
        self.screenshots.append(str(path))
        return path


def check_registers(
    session: Session,
    report: Report,
    phase: str,
    expected_d018: int | None = None,
) -> None:
    monitor = session.monitor
    assert monitor is not None
    cia2 = monitor.memory_paused(0xDD00, 0xDD00)[0]
    vic = monitor.memory_paused(0xD000, 0xD02F)
    hibase = monitor.memory_paused(0x0288, 0x0288)[0]
    d018 = vic[0x18]
    expected_d018 = (
        session.args.patch_d018
        if session.args.patch_d018 is not None
        else (expected_d018 if expected_d018 is not None else session.args.expect_d018)
    )
    report.equal(f"{phase}.cia2_dd00_bank_bits", cia2 & 0x03, 0x01)
    # $D018 bit 0 is unused and always reads back as 1. Compare defined bits.
    report.equal(f"{phase}.d018_defined_bits", d018 & 0xFE, expected_d018 & 0xFE)
    report.equal(f"{phase}.hibase", hibase, session.screen_base >> 8)
    addresses = vic_addresses(cia2, d018)
    report.equal(
        f"{phase}.vic_screen_matrix_address",
        addresses["screen_matrix"],
        session.screen_base,
    )
    report.equal(
        f"{phase}.vic_sprite_pointer_address",
        addresses["screen_matrix"] + 0x03F8,
        session.pointer_base,
    )
    report.facts.setdefault("registers", {})[phase] = {
        "cia2_dd00": f"${cia2:02X}",
        "vic_bank": f"${addresses['vic_bank']:04X}",
        "d018": f"${d018:02X}",
        "screen_matrix": f"${addresses['screen_matrix']:04X}",
        "char_base": f"${addresses['char_base']:04X}",
        "char_base_source": (
            "character ROM image" if addresses["char_rom_image"] else "RAM"
        ),
        "hibase": f"${hibase:02X}",
        "d011": f"${vic[0x11]:02X}",
        "d015": f"${vic[0x15]:02X}",
    }


def vic_addresses(cia2: int, d018: int) -> dict[str, Any]:
    """Resolve the VIC bank, screen matrix and character base the VIC sees."""
    vic_bank = (~cia2 & 0x03) * 0x4000
    char_base = vic_bank + ((d018 >> 1) & 0x07) * 0x0800
    return {
        "vic_bank": vic_bank,
        "screen_matrix": vic_bank + ((d018 >> 4) & 0x0F) * 0x0400,
        "char_base": char_base,
        # The character ROM appears to the VIC at $1000-$1FFF of banks 0 and 2.
        "char_rom_image": vic_bank in (0x0000, 0x8000)
        and 0x1000 <= char_base - vic_bank < 0x2000,
    }


def check_character_source(session: Session, report: Report) -> None:
    """A correct display needs glyph data at the selected character base."""
    monitor = session.monitor
    assert monitor is not None
    cia2 = monitor.memory_paused(0xDD00, 0xDD00)[0]
    d018 = monitor.memory_paused(0xD018, 0xD018)[0]
    addresses = vic_addresses(cia2, d018)
    char_base = addresses["char_base"]
    rom_image = addresses["char_rom_image"]
    glyphs = monitor.memory_paused(char_base, char_base + 0x07FF, session.ram)
    nonzero = sum(1 for byte in glyphs if byte)
    report.facts["character_data"] = {
        "char_base": f"${char_base:04X}",
        "is_rom_image": rom_image,
        "nonzero_bytes_in_2k": nonzero,
    }
    report.check(
        "display.character_data_present_at_char_base",
        rom_image or nonzero > 0,
        f"${char_base:04X} is {'the character ROM image' if rom_image else 'RAM'}; "
        f"the RAM there holds {nonzero} non-zero bytes of 2048",
        "character ROM image, or RAM holding a character set",
    )


def check_flag_layover_rendered(session: Session, report: Report) -> None:
    """Sample the pennant on screen and prove both layover colours are painted.

    Register reads alone cannot prove this: sprite 5's power-on colour is blue,
    so a field colour written to the wrong register still reads back as intended
    and renders in the intended hue by coincidence.

    The window is the sprite box grown by a margin rather than the exact box,
    because the offset between $D000 coordinates and VICE's reported display
    origin is not worth pinning here; only pixels of the two layover colours are
    counted, and neither appears elsewhere near the pad. The Earth decoration
    shares this palette but sits high in the sky, far outside the window.
    """
    monitor = session.monitor
    assert monitor is not None
    vic = monitor.memory_paused(0xD000, 0xD017)
    flag_x = vic[FLAG_POINTER_INDEX * 2] + (256 if vic[0x10] & 0x10 else 0)
    flag_y = vic[FLAG_POINTER_INDEX * 2 + 1]
    width, _, pixels, geometry = monitor.display()
    margin = 8
    left = max(geometry["x_offset"], geometry["x_offset"] + flag_x - 24 - margin)
    right = min(
        geometry["x_offset"] + geometry["width"],
        geometry["x_offset"] + flag_x - 24 + 24 + margin,
    )
    top = max(geometry["y_offset"], geometry["y_offset"] + flag_y - 50 - margin)
    bottom = min(
        geometry["y_offset"] + geometry["height"],
        geometry["y_offset"] + flag_y - 50 + PENNANT_ROWS + margin,
    )
    counts: dict[int, int] = {}
    longest_field_run = 0
    for row in range(top, bottom):
        base = row * width
        run = 0
        for col in range(left, right):
            value = pixels[base + col]
            counts[value] = counts.get(value, 0) + 1
            run = run + 1 if value == FIELD_SPRITE_COLOR else 0
            longest_field_run = max(longest_field_run, run)
    field = counts.get(FIELD_SPRITE_COLOR, 0)
    outline = counts.get(FLAG_SPRITE_COLOR, 0)
    report.facts["flag_layover_pixels"] = {
        "flag_x": flag_x,
        "flag_y": flag_y,
        "sampled": sum(counts.values()),
        "longest_field_run": longest_field_run,
        "colour_counts": {str(key): counts[key] for key in sorted(counts)},
    }
    # A solid field leaves runs the width of the pennant; a field that had been
    # drawn as an outline, or lost behind the front sprite, could not.
    report.check(
        "flight.flag_layover_rendered_in_two_colours",
        field >= 120 and outline >= 60 and longest_field_run >= 8,
        {
            "field_pixels": field,
            "outline_pixels": outline,
            "longest_field_run": longest_field_run,
        },
        f"at least 120 pixels of field colour {FIELD_SPRITE_COLOR} in runs of 8 or "
        f"more, and at least 60 pixels of front colour {FLAG_SPRITE_COLOR}",
    )


def check_rendered_pixels(session: Session, report: Report, phase: str) -> None:
    monitor = session.monitor
    assert monitor is not None
    width, _, pixels, geometry = monitor.display()
    # Sample only VICE's inner screen, inset from its edges, so border pixels
    # cannot mask an entirely unrendered character matrix.
    inset = 4
    left = geometry["x_offset"] + inset
    top = geometry["y_offset"] + inset
    span = geometry["width"] - 2 * inset
    inner = bytearray()
    for row in range(top, top + geometry["height"] - 2 * inset):
        base = row * width + left
        inner.extend(pixels[base : base + span])
    distinct = sorted(set(inner))
    report.facts.setdefault("rendered_pixels", {})[phase] = {
        "inner_screen": geometry,
        "distinct_inner_colors": distinct,
        "inner_pixels": len(inner),
    }
    report.check(
        f"{phase}.inner_screen_not_blank",
        len(distinct) > 1,
        f"{len(distinct)} distinct colour(s) {distinct} across "
        f"{len(inner)} pixels of the {geometry['width']}x{geometry['height']} "
        "inner screen",
        "more than one colour inside the 40x25 character area",
    )


def music_irq_installed(session: Session) -> tuple[bool, str]:
    assert session.monitor is not None
    raw = session.monitor.memory_paused(0x0314, 0x0315)
    vector = raw[0] | raw[1] << 8
    if TITLE_START <= vector < TITLE_START + 0x400:
        raw = session.monitor.memory_paused(TITLE_OLD_VECTOR, TITLE_OLD_VECTOR + 1)
        vector = raw[0] | raw[1] << 8
    return MUSIC_START <= vector < MUSIC_END, f"${vector:04X}"


def check_song_intact(session: Session, report: Report, name: str) -> None:
    """BASIC's strings share $9000-$9FFF with the song, so look for damage after play."""
    monitor = session.monitor
    assert monitor is not None
    if session.args.song_prg is None:
        return
    start, song = load_prg(session.args.song_prg)
    resident = monitor.memory_paused(start, start + len(song) - 1, session.ram)
    monitor.resume()
    report.check(
        name,
        resident == song,
        f"{sum(a != b for a, b in zip(resident, song))} of {len(song)} bytes differ",
        f"{hexrange(start, len(song))} as src/music.s was assembled",
    )


def pause_in_lines(session: Session, first: int, last: int) -> bytes:
    """Stop the machine while the beam is in these raster lines; return $D000-$D02E."""
    monitor = session.monitor
    assert monitor is not None
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        vic = monitor.memory_paused(0xD000, 0xD02E)
        if not vic[0x11] & 0x80 and first <= vic[0x12] <= last:
            return vic
        # VICE answers between frames, so step on by a few raster lines at a time.
        monitor.advance_instructions(150)
    raise TimeoutError(f"never stopped in raster lines {first}-{last}")


def check_title_picture(session: Session, report: Report) -> None:
    """The painted half of the title: registers, memory, sprites and the split."""
    monitor = session.monitor
    assert monitor is not None
    vic = pause_in_lines(session, 60, 190)
    bank = monitor.memory_paused(0xDD00, 0xDD00)[0] & 3
    pointers = list(monitor.memory_paused(TITLE_POINTERS, TITLE_POINTERS + 7, session.ram))
    report.equal(
        "title.picture_registers",
        {"bank": bank, "d011": vic[0x11], "d016": vic[0x16] & 0x1F, "d018": vic[0x18] & 0xFE},
        {"bank": 0, "d011": 0x3B, "d016": 0x18, "d018": 0xF8},
    )
    report.check(
        "title.picture_sprites",
        vic[0x15] in TITLE_ENABLE
        and pointers[:4] == list(range(TITLE_SHAPE, TITLE_SHAPE + 4))
        and TITLE_SHAPE + 4 <= pointers[4] <= TITLE_SHAPE + 6
        and TITLE_SHAPE + 7 <= pointers[5] <= TITLE_SHAPE + 8
        and pointers[6:] == [TITLE_SHAPE + 9, TITLE_SHAPE + 10],
        {"pointers": pointers, "enabled": f"${vic[0x15]:02X}"},
        "lander, flame, glint, window backing and command module shapes",
    )
    art_addr, art = load_prg(session.args.title_art_prg)
    _, code = load_prg(session.args.title_prg)
    offset = TITLE_STREAMS - TITLE_START
    stream = (code[offset] | code[offset + 1] << 8) - art_addr
    expected = load_title_tool().uncrunch(art[stream:])
    resident = monitor.memory_paused(
        TITLE_PICTURE, TITLE_PICTURE + len(expected) - 1, session.ram
    )
    monitor.resume()
    report.check(
        "title.picture_unpacked_intact",
        resident == expected,
        f"{sum(a != b for a, b in zip(resident, expected))} of {len(expected)} bytes differ",
        "bitmap and sprite shapes as tools/make-title-picture.py packed them",
    )
    # Character row 19 is black in both modes. Anything in it means the change from
    # picture to text showed.
    frames, torn = 120, 0
    for _ in range(frames):
        width, _, pixels, geometry = monitor.display()
        monitor.resume()
        top = (geometry["y_offset"] + 151) * width
        torn += len(set(pixels[top : top + 8 * width])) != 1
        time.sleep(0.01)
    report.check(
        "title.split_never_shows",
        torn == 0,
        f"{torn} of {frames} frames",
        "row 19 black in every sampled frame",
    )


def load_title_tool() -> Any:
    path = Path(__file__).with_name("make-title-picture.py")
    spec = importlib.util.spec_from_file_location("make_title_picture", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_explosion_tool() -> Any:
    path = Path(__file__).with_name("make-explosion.py")
    spec = importlib.util.spec_from_file_location("make_explosion", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_title(session: Session, report: Report) -> None:
    screen = session.wait_for_screen(TITLE_NEEDLES, session.args.startup_timeout)
    if session.args.patch_d018 is not None:
        # Diagnostic only: prove which behaviour depends on the character base
        # without modifying the tracked source.
        assert session.monitor is not None
        session.monitor.set_memory(0xD018, bytes([session.args.patch_d018]))
        session.monitor.resume()
        time.sleep(0.5)
        report.facts["patched_d018"] = f"${session.args.patch_d018:02X}"
        report.note(
            f"$D018 was patched to ${session.args.patch_d018:02X} at runtime; "
            "results below do not describe the unmodified artifact."
        )
    joined = "\n".join(screen).lower()
    for needle in TITLE_NEEDLES:
        report.check(
            f"title.'{needle}'_in_screen_at_${session.screen_base:04X}",
            needle in joined,
            [line for line in screen if line.strip()],
            needle,
        )
    installed, vector = music_irq_installed(session)
    report.check(
        "title.music_irq_installed",
        installed,
        {"irq_vector": vector},
        f"$0314, or the vector src/title.s passes on to, inside the music player "
        f"${MUSIC_START:04X}-${MUSIC_END - 1:04X}",
    )
    check_title_picture(session, report)
    # Stay stopped in the text panel, below the picture, for the next two checks.
    pause_in_lines(session, 212, 230)
    check_registers(session, report, "title", TITLE_D018)
    check_character_source(session, report)
    assert session.monitor is not None
    title_memsiz_raw = session.monitor.memory_paused(0x37, 0x38)
    title_memsiz = title_memsiz_raw[0] | title_memsiz_raw[1] << 8
    report.equal("title.memsiz_clear_of_sprite_pointers", title_memsiz, FLIGHT_MEMSIZ)
    check_rendered_pixels(session, report, "title")
    session.snapshot("title")
    report.facts["title_screen"] = [line for line in screen if line.strip()]


def trigger_attract(session: Session) -> list[str]:
    """Advance the live title jiffy beyond its idle deadline, one pass of the song."""
    monitor = session.monitor
    assert monitor is not None
    # The title text becomes visible just before line 1074 captures t0. Move
    # beyond that one-time assignment before changing the clock.
    monitor.advance_instructions(10000)
    raw = monitor.memory_paused(0x00A0, 0x00A2)
    current = raw[0] << 16 | raw[1] << 8 | raw[2]
    length = monitor.memory_paused(MUSIC_START + 6, MUSIC_START + 7)
    target = (current + (length[0] | length[1] << 8) + 1) % 5184000
    monitor.set_memory(
        0x00A0,
        bytes(((target >> 16) & 0xFF, (target >> 8) & 0xFF, target & 0xFF)),
    )
    monitor.resume()
    return session.wait_for_screen((*FLIGHT_NEEDLES, ATTRACT_NEEDLE), 30.0)


def sprites_enabled(session: Session) -> int:
    """Read $D015 two frames from now, then let the emulator run on.

    The title switches its sprites on in the first frame after its text appears.
    """
    monitor = session.monitor
    assert monitor is not None
    for _ in range(2):
        pause_in_lines(session, 60, 190)
        monitor.resume()
        pause_in_lines(session, 212, 230)
        monitor.resume()
    mask = monitor.memory_paused(0xD015, 0xD015)[0]
    monitor.resume()
    return mask


def status_values(screen: list[str]) -> tuple[int | None, int | None, int | None]:
    text = "\n".join(screen).lower()
    high = re.search(r"\bhi\s*(-?\d+)", text)
    score = re.search(r"\bscore\s*(-?\d+)", text)
    lems = re.search(r"(-?\d+)\s+lems\b", text)
    return (
        int(high.group(1)) if high else None,
        int(score.group(1)) if score else None,
        int(lems.group(1)) if lems else None,
    )


def expected_pads(level: int) -> int:
    """Pads offered at a level: src/terrain.s drops one at level 3 and one at 5."""
    return 5 - (level > 2) - (level > 4)


def ground_state(session: Session) -> dict[str, Any]:
    """Level shown in the status bar, plus the terrain and its pads."""
    codes = session.screen_codes()
    match = re.search(r"\blv\s*(\d+)", decode_screen(codes)[24])
    ground = codes[12 * 40 : 24 * 40]
    pads = len(re.findall(bytes((PAD_SURFACE_TILE,)) + b"+", ground))
    return {
        "level": int(match.group(1)) if match else None,
        "pads": pads,
        "ground": ground,
        "stress": session.monitor.memory_paused(STRESS, STRESS)[0],
    }


def check_progression(rounds: list[dict[str, Any]], report: Report) -> None:
    """A landing must bring the next level and new ground; a crash neither."""
    summary = [
        {key: entry.get(key) for key in ("level", "pads", "landed", "stress")}
        | {"new_ground": index > 0 and entry["ground"] != rounds[index - 1]["ground"]}
        for index, entry in enumerate(rounds)
    ]
    landed = [
        (before, after)
        for before, after in zip(rounds, rounds[1:])
        if after["landed"]
    ]
    crashed = [
        (before, after)
        for before, after in zip(rounds, rounds[1:])
        if not after["landed"]
    ]
    report.equal("progression.starts_at_level_one", rounds[0]["level"], 1)
    report.check(
        "progression.landing_brings_next_level_and_new_ground",
        bool(landed)
        and all(
            after["level"] == (before["level"] or 0) + 1
            and after["ground"] != before["ground"]
            for before, after in landed
        ),
        summary,
        "every landing raises the level by one and redraws the terrain",
    )
    report.check(
        "progression.crash_retries_the_same_ground",
        bool(crashed)
        and all(
            after["level"] == before["level"] and after["ground"] == before["ground"]
            for before, after in crashed
        ),
        summary,
        "a crash keeps both the level and the terrain",
    )
    report.check(
        "progression.pads_thin_out_with_level",
        all(entry["pads"] == expected_pads(entry["level"] or 0) for entry in rounds),
        summary,
        "5 pads at levels 1-2, 4 at levels 3-4, 3 from level 5",
    )
    wanted = [0]
    for entry in rounds[1:]:
        floor = 4 * (entry["level"] or 0) - 4
        wanted.append(wanted[-1] + 6 if entry["landed"] else max(floor, wanted[-1] - 3))
    report.equal(
        "progression.landing_hardens_and_crash_eases",
        [entry["stress"] for entry in rounds],
        wanted,
    )
    report.facts["progression"] = summary


def pull_up(track: list[tuple[int, int]]) -> int:
    """Pixels climbed after the bottom of a dive while travelling sideways."""
    if not track:
        return 0
    low_x, low_y = track[0]
    climb = 0
    for x, y in track:
        if y > low_y:
            low_x, low_y = x, y
        elif abs(x - low_x) >= 20:
            climb = max(climb, low_y - y)
    return climb


def check_attract(args: argparse.Namespace, report: Report) -> None:
    """Trigger demo mode deterministically and observe its real flight outcomes."""
    session = Session(
        args,
        shot_prefix=f"{args.shot_prefix}-attract",
        control_port_io=True,
        # Five approaches and their level changes take several emulated minutes.
        warp=True,
    )
    monitor = session.monitor
    assert monitor is not None
    starts: list[dict[str, int]] = []
    successes = 0
    explosions = 0
    bonus_seen = False
    highs: set[int] = set()
    title_sprites: dict[str, int] = {}
    title_memsizes: dict[str, int] = {}
    try:
        monitor.set_joyport(1, 0x1F)
        session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)

        keyboard_demo = trigger_attract(session)
        keyboard_text = "\n".join(keyboard_demo).lower()
        monitor.inject_paused(CURSOR_RIGHT)
        keyboard_exit = session.wait_for_screen(TITLE_NEEDLES, 20.0)
        raw = monitor.memory_paused(0x37, 0x38)
        title_memsizes["keyboard_exit"] = raw[0] | raw[1] << 8
        monitor.resume()
        title_sprites["keyboard_exit"] = sprites_enabled(session)

        joystick_demo = trigger_attract(session)
        joystick_text = "\n".join(joystick_demo).lower()
        monitor.set_joyport(1, 0x17)
        joystick_exit = session.wait_for_screen(TITLE_NEEDLES, 20.0)
        raw = monitor.memory_paused(0x37, 0x38)
        title_memsizes["joystick_exit"] = raw[0] | raw[1] << 8
        monitor.resume()
        title_sprites["joystick_exit"] = sprites_enabled(session)
        monitor.set_joyport(1, 0x1F)

        flight = trigger_attract(session)
        session.snapshot("flight")
        demo_music_installed, demo_vector = music_irq_installed(session)
        high, score, lems = status_values(flight)
        if high is not None:
            highs.add(high)
        previous_score = score if score is not None else 0
        vic = monitor.memory_paused(0xD000, 0xD02F)
        x = vic[0] + (256 if vic[0x10] & 1 else 0)
        starts.append({"x": x, "score": previous_score, "lems": lems or 0})
        rounds = [ground_state(session) | {"landed": None}]
        descended = False
        attempt_exploded = False
        track: list[tuple[int, int]] = []
        pull_ups: list[int] = []

        # The bank-2 screen matrix sits inside the string heap's descent path,
        # and BASIC's own collector cannot rescue it: STREND lies below the
        # music player, so the heap would cross the screen, the RNG buffer and
        # the player before an automatic collection ever triggered. Line 840
        # therefore forces one collection per round. Seed FRETOP next to the
        # screen and require the demo to haul it back.
        # The title song and the missions are at $9000-$9BFF, above the character page
        # flight draws from, so the seed sits just above them: any lower and the harness
        # itself would overwrite it.
        heap_seed = MISSION_END + 0x0101
        zp = monitor.memory_paused(0x33, 0x38)
        memsiz = zp[4] | zp[5] << 8
        monitor.set_memory(0x33, bytes((heap_seed & 0xFF, heap_seed >> 8)))
        monitor.resume()
        heap_low = heap_seed
        heap_high = heap_seed

        deadline = time.monotonic() + args.attract_timeout
        # Observe four complete approaches: the demo deliberately centres the
        # first three and aims outside the pad on the fourth. Reaching a fifth
        # spawn proves that fourth approach completed.
        while time.monotonic() < deadline and (successes < 2 or len(starts) < 5):
            screen = session.screen()
            vic = monitor.memory_paused(0xD000, 0xD02F)
            heap = monitor.memory_paused(0x33, 0x34)
            monitor.resume()
            fretop = heap[0] | heap[1] << 8
            heap_low = min(heap_low, fretop)
            heap_high = max(heap_high, fretop)
            high, score, lems = status_values(screen)
            if high is not None:
                highs.add(high)
            bonus_seen = bonus_seen or any("bonus" in line for line in screen)
            y = vic[1]
            player_pointer = monitor.memory_paused(
                session.pointer_base, session.pointer_base
            )[0]
            exploding = player_pointer in EXPLOSION_POINTERS
            if exploding and not attempt_exploded:
                attempt_exploded = True
                explosions += 1
            if (
                y <= 35
                # The lander is parked off-screen between rounds, so compare with
                # the whole descent rather than with the previous sample.
                and descended
                and vic[0x15] in (COAST_ENABLE, THRUST_ENABLE)
                and 187 <= player_pointer <= 194
                and ATTRACT_NEEDLE in "\n".join(screen)
            ):
                x = vic[0] + (256 if vic[0x10] & 1 else 0)
                if x == starts[-1]["x"]:
                    time.sleep(0.01)
                    continue
                current_score = score if score is not None else previous_score
                if not attempt_exploded and current_score > previous_score:
                    successes += 1
                on_one_leg = monitor.memory_paused(EVA_MODE, EVA_MODE)[0] != 0
                rounds.append(
                    ground_state(session)
                    | {"landed": not attempt_exploded and not on_one_leg}
                )
                monitor.resume()
                starts.append(
                    {"x": x, "score": current_score, "lems": lems or 0}
                )
                previous_score = current_score
                attempt_exploded = False
                descended = False
                pull_ups.append(pull_up(track))
                track = []
            elif (
                y > 40
                and not exploding
                and vic[0x15] in (COAST_ENABLE, THRUST_ENABLE)
            ):
                descended = True
                track.append((vic[0] + (256 if vic[0x10] & 1 else 0), y))
            # Under warp this samples about every 0.2 emulated seconds; a spawn
            # or an explosion stays in view for at least one.
            time.sleep(0.01)

        session.snapshot("outcome")
        monitor.inject_paused(CURSOR_RIGHT)
        # The key can arrive during a level change, which reads no input until
        # the new ground is drawn; allow for that on a busy host.
        final_title = session.wait_for_screen(TITLE_NEEDLES, 60.0)
        raw = monitor.memory_paused(0x37, 0x38)
        title_memsizes["final_exit"] = raw[0] | raw[1] << 8
        monitor.resume()
        title_sprites["final_exit"] = sprites_enabled(session)
        check_song_intact(session, report, "attract.title_song_intact_after_demo")
        monitor.inject_paused(F7)
        monitor.stop_on_store(0xD000)
        reentry_flight = session.wait_for_screen(FLIGHT_NEEDLES, 20.0)

        keyboard_exit_text = "\n".join(keyboard_exit).lower()
        joystick_exit_text = "\n".join(joystick_exit).lower()
        final_title_text = "\n".join(final_title).lower()
        report.check(
            "attract.jiffy_timeout_starts_demo",
            ATTRACT_NEEDLE in keyboard_text,
            [line for line in keyboard_demo if line.strip()],
            "flight HUD marked 'attract' after the clock moves on by one pass of the song",
        )
        report.check(
            "attract.keyboard_input_returns_to_title",
            all(needle in keyboard_exit_text for needle in TITLE_NEEDLES),
            [line for line in keyboard_exit if line.strip()],
            list(TITLE_NEEDLES),
        )
        report.check(
            "attract.joystick_input_returns_to_title",
            ATTRACT_NEEDLE in joystick_text
            and all(needle in joystick_exit_text for needle in TITLE_NEEDLES),
            [line for line in joystick_exit if line.strip()],
            list(TITLE_NEEDLES),
        )
        report.check(
            "attract.normal_spawn_sequence_across_attempts",
            len(starts) >= 3 and len({entry["x"] for entry in starts[:3]}) >= 3,
            starts,
            "at least three attempts entering from distinct normal player spawns",
        )
        report.check(
            "attract.repeatable_successful_landings",
            successes >= 2,
            {"successful_landings": successes, "explosions": explosions, "starts": starts},
            "at least two score-advancing flights without an explosion",
        )
        check_progression(rounds, report)
        report.check(
            "attract.fourth_approach_demonstrates_failure",
            len(starts) >= 5 and explosions >= 1,
            {"explosions": explosions, "starts": starts},
            "four completed approaches with at least one explosion from the "
            "deliberately off-pad fourth target",
        )
        report.check(
            "attract.lands_on_the_bonus_bullseye",
            bonus_seen,
            {"bonus_message_seen": bonus_seen, "starts": starts},
            "a centre-bonus message during the demo, proving the autopilot "
            "aims at the middle of the pad rather than its edge",
        )
        report.check(
            "attract.approaches_pull_up_in_a_j_hook",
            sum(climb >= 10 for climb in pull_ups) >= 2,
            {"pixels_climbed": pull_ups},
            "at least two approaches that dive, then climb 10 pixels or more "
            "while still travelling sideways",
        )
        report.check(
            "attract.music_irq_uninstalled",
            not demo_music_installed,
            {"irq_vector": demo_vector},
            "$0314 restored to the KERNAL handler once the demo flies",
        )
        report.equal("attract.demo_never_updates_high_score", sorted(highs), [0])
        report.check(
            "strings.heap_reclaimed_between_rounds",
            heap_high >= memsiz - 0x0100,
            f"FRETOP seeded ${heap_seed:04X}, recovered to ${heap_high:04X}, "
            f"MEMSIZ ${memsiz:04X}",
            "a round returns the string heap to within 256 bytes of MEMSIZ",
        )
        report.check(
            "strings.heap_clear_of_screen_matrix",
            heap_low > session.screen_base + 0x03FF,
            f"lowest FRETOP ${heap_low:04X}, screen matrix "
            f"${session.screen_base:04X}-${session.screen_base + 0x03FF:04X}",
            "string allocations never descend into the screen matrix",
        )
        report.check(
            "strings.heap_clear_of_character_page",
            heap_low > CHARSET_END,
            f"lowest FRETOP ${heap_low:04X}, character page "
            f"${TITLE_CHARSET_ADDRESS:04X}-${CHARSET_END:04X}",
            "string allocations never descend into the live flight glyphs",
        )
        report.check(
            "strings.heap_clear_of_title_song",
            heap_low > MISSION_END,
            f"lowest FRETOP ${heap_low:04X}, song and missions ${SONG_START:04X}-${MISSION_END:04X}",
            "string allocations never descend into the title song or the missions",
        )
        report.check(
            "attract.final_input_exit_returns_to_title",
            all(needle in final_title_text for needle in TITLE_NEEDLES),
            [line for line in final_title if line.strip()],
            list(TITLE_NEEDLES),
        )
        report.equal(
            "title.reentry_uses_normal_memsiz",
            title_memsizes,
            {name: FLIGHT_MEMSIZ for name in title_memsizes},
        )
        report.check(
            "title.reentry_f7_starts_flight",
            all(needle in "\n".join(reentry_flight).lower() for needle in FLIGHT_NEEDLES),
            [line for line in reentry_flight if line.strip()],
            "F7 from an attract-returned title reaches the flight HUD",
        )
        # The title uses its own sprites. A title re-entered from flight must
        # establish their mask, not inherit a frozen flight or explosion mask.
        report.check(
            "title.sprites_reestablished_after_flight",
            all(mask in TITLE_ENABLE for mask in title_sprites.values()),
            {name: f"${mask:02X}" for name, mask in title_sprites.items()},
            f"$D015={TITLE_ENABLE[0]} or {TITLE_ENABLE[1]} on every title re-entry",
        )
        report.facts["attract"] = {
            "starts": starts,
            "successful_landings": successes,
            "explosions": explosions,
            "centre_bonus_seen": bonus_seen,
            "high_scores_seen": sorted(highs),
            "title_sprite_masks": {
                name: f"${mask:02X}" for name, mask in title_sprites.items()
            },
            "title_reentry_memsizes": {
                name: f"${memsiz:04X}" for name, memsiz in title_memsizes.items()
            },
            "string_heap": {
                "seeded_fretop": f"${heap_seed:04X}",
                "lowest_fretop": f"${heap_low:04X}",
                "highest_fretop": f"${heap_high:04X}",
                "memsiz": f"${memsiz:04X}",
            },
        }
    finally:
        monitor.set_joyport(1, 0x1F)
        session.close()
    report.screenshots.extend(session.screenshots)


def check_flight(session: Session, report: Report) -> None:
    monitor = session.monitor
    assert monitor is not None
    monitor.inject_paused(F7)
    monitor.stop_on_store(0xD000)
    screen = session.wait_for_screen(FLIGHT_NEEDLES, 20.0)
    installed, vector = music_irq_installed(session)
    report.check(
        "flight.music_irq_uninstalled",
        not installed,
        {"irq_vector": vector},
        "$0314 outside the music player, so the title tune is silent",
    )
    report.check(
        "flight.sound_irq_installed",
        SOUND_START <= int(vector[1:], 16) < TERRAIN_START,
        {"irq_vector": vector},
        f"$0314 inside the sound module ${SOUND_START:04X}-${TERRAIN_START - 1:04X}",
    )
    vic = monitor.memory_paused(0xD000, 0xD02E)
    sprites = {"outline": vic[1], "fill": vic[3], "exhaust": vic[13]}
    report.check(
        "flight.no_lander_left_by_the_title",
        max(sprites.values()) < 50,
        sprites,
        "lander sprites above the screen until the first frame places them",
    )
    report.equal(
        "flight.title_registers_released",
        {
            "d011": vic[0x11] & 0x7F, "d016": vic[0x16] & 0x1F, "raster_irq": vic[0x1A] & 1,
            "multicolour": vic[0x1C], "expanded": vic[0x17] | vic[0x1D],
        },
        {"d011": 0x1B, "d016": 8, "raster_irq": 0, "multicolour": 0, "expanded": 0},
    )
    sid = monitor.memory_paused(0xD400, 0xD418)
    report.check(
        "flight.ambience_stays_at_its_lowest_level",
        sid[0x14] >> 4 == 1 and sid[0x0D] >> 4 == 0 and sid[0x18] & 0x10 == 0x10,
        {"voice3_sr": sid[0x14], "voice2_sr": sid[0x0D], "volume": sid[0x18]},
        "drone sustain 1 of 15, pings with no sustain, low-pass left on",
    )
    check_registers(session, report, "flight")
    pointers = list(monitor.memory_paused(session.pointer_base, session.pointer_base + 7))
    report.facts["flight_pointers"] = pointers
    lander_pointer = pointers[0]
    expected_fill = (
        lander_pointer + 59 if lander_pointer <= 189 else lander_pointer + 56
    )
    report.check(
        f"flight.player_pointers_at_${session.pointer_base:04X}",
        lander_pointer in range(187, 195)
        and pointers[LEM_FILL_POINTER_INDEX] == expected_fill
        and pointers[EXHAUST_POINTER_INDEX] == lander_pointer + 8,
        {
            "lander": lander_pointer,
            "fill": pointers[LEM_FILL_POINTER_INDEX],
            "exhaust": pointers[EXHAUST_POINTER_INDEX],
        },
        "187-194 lander shape, its attitude-matched fill and thrust companion",
    )
    for index, expected in FLIGHT_POINTERS.items():
        report.equal(
            f"flight.pointer[{index}]_at_${session.pointer_base + index:04X}",
            pointers[index],
            expected,
        )
    report.equal(
        f"flight.flag_pointer[{FLAG_POINTER_INDEX}]_at_"
        f"${session.pointer_base + FLAG_POINTER_INDEX:04X}",
        pointers[FLAG_POINTER_INDEX],
        FLAG_SLOT,
    )
    finish_position_update(monitor)
    vic = monitor.memory_paused(0xD000, 0xD02F)
    enable = vic[0x15]
    report.check(
        "flight.lander_fill_registered_behind_outline",
        bool(enable & (1 << LEM_FILL_POINTER_INDEX))
        and pointers[LEM_FILL_POINTER_INDEX] in LEM_FILL_SLOTS
        and vic[2] == vic[0]
        and vic[3] == vic[1]
        and vic[0x28] & 0x0F == LEM_FILL_SPRITE_COLOR,
        {
            "d015": enable,
            "pointer": pointers[LEM_FILL_POINTER_INDEX],
            "outline_xy": [vic[0], vic[1]],
            "fill_xy": [vic[2], vic[3]],
            "colour": vic[0x28] & 0x0F,
        },
        "black sprite 1 fill enabled at the lander outline's coordinates",
    )
    report.check(
        "flight.flag_sprite_enabled",
        bool(enable & 0x10) and enable in (COAST_ENABLE, THRUST_ENABLE),
        {"d015": enable, "flag_bit": bool(enable & 0x10)},
        f"$D015 bit 4 set (coast {COAST_ENABLE} or thrust {THRUST_ENABLE})",
    )
    report.equal("flight.flag_sprite_colour_$D02B", vic[0x2B] & 0x0F, FLAG_SPRITE_COLOR)
    report.check(
        "flight.flag_sprite_not_y_expanded",
        not vic[0x17] & 0x10,
        {"d017": vic[0x17]},
        "$D017 bit 4 clear (sprite 4 unexpanded)",
    )
    flag_x = vic[FLAG_POINTER_INDEX * 2] + (256 if vic[0x10] & 0x10 else 0)
    flag_y = vic[FLAG_POINTER_INDEX * 2 + 1]
    report.facts["flag_sprite"] = {
        "pointer": pointers[FLAG_POINTER_INDEX],
        "x": flag_x,
        "y": flag_y,
        "colour": vic[0x2B] & 0x0F,
        "d015": enable,
        "d017": vic[0x17],
    }

    # The pennant field only reads as a layover while it tracks the flag exactly:
    # same X including the $D010 bit, same Y, and enabled behind it.
    field_x = vic[FIELD_POINTER_INDEX * 2] + (256 if vic[0x10] & 0x20 else 0)
    field_y = vic[FIELD_POINTER_INDEX * 2 + 1]
    report.check(
        "flight.field_sprite_enabled",
        bool(enable & 0x20),
        {"d015": enable, "field_bit": bool(enable & 0x20)},
        f"$D015 bit 5 set (coast {COAST_ENABLE} or thrust {THRUST_ENABLE})",
    )
    report.equal("flight.field_sprite_colour_$D02C", vic[0x2C] & 0x0F, FIELD_SPRITE_COLOR)
    report.check(
        "flight.field_sprite_registered_with_flag",
        (field_x, field_y) == (flag_x, flag_y) and not vic[0x17] & 0x20,
        {"field": [field_x, field_y], "flag": [flag_x, flag_y], "d017": vic[0x17]},
        "field X/Y equal to the flag's and sprite 5 unexpanded",
    )
    report.facts["field_sprite"] = {
        "pointer": pointers[FIELD_POINTER_INDEX],
        "x": field_x,
        "y": field_y,
        "colour": vic[0x2C] & 0x0F,
    }

    report.equal(
        "flight.module_sprite_colour_$D02E",
        vic[0x2E] & 0x0F,
        MODULE_SPRITE_COLOR,
    )
    report.equal(
        "flight.module_sprite_y_$D00F",
        vic[MODULE_POINTER_INDEX * 2 + 1],
        MODULE_SPRITE_Y,
    )
    # The lander crossing x=255 rewrites the whole of $D010, so the module can
    # only hold station if its MSB bit is never set. Line 1198 keeps bit 7 out
    # of the right-half mask for exactly this reason.
    report.check(
        "flight.module_x_msb_clear",
        not vic[0x10] & 0x80,
        {"d010": vic[0x10], "module_x": vic[MODULE_POINTER_INDEX * 2]},
        "$D010 bit 7 clear, so sprite 7 keeps a sub-256 X",
    )
    report.facts["module_sprite"] = {
        "pointer": pointers[MODULE_POINTER_INDEX],
        "x": vic[MODULE_POINTER_INDEX * 2],
        "y": vic[MODULE_POINTER_INDEX * 2 + 1],
        "colour": vic[0x2E] & 0x0F,
    }

    colors = list(monitor.memory_paused(0xD800, 0xDBE7))
    # Terrain is drawn with custom glyphs, which decode to blanks, so
    # measure the raw screen codes instead of the decoded text.
    codes = session.screen_codes()
    terrain = [
        row
        for row in range(12, 24)
        if any(code not in (0, 32) for code in codes[row * 40 : row * 40 + 40])
    ]
    report.check(
        "flight.procedural_terrain_rows_present",
        len(terrain) >= 8,
        terrain,
        "at least 8 rows from row 12 down holding non-space screen codes",
    )

    # Every cell from a column's first rock or pad tile down to the status bar
    # must be a lunar glyph; a gap would be a hole in the collision surface.
    strays: list[list[int]] = []
    slopes = 0
    for col in range(40):
        column = [codes[row * 40 + col] for row in range(12, 24)]
        top = next((i for i, code in enumerate(column) if code != 32), None)
        if top is None:
            strays.append([12, col, 32])
            continue
        slopes += column[top] in range(222, 229)
        strays.extend(
            [12 + i, col, code]
            for i, code in enumerate(column)
            if i >= top and code not in TERRAIN_TILES and code != PAD_SURFACE_TILE
        )
    report.check(
        "flight.surface_is_unbroken_lunar_glyphs",
        not strays and slopes >= 4,
        {"stray_cells": strays[:6], "sloped_columns": slopes},
        "all 40 columns solid from crest to status bar, at least 4 sloped",
    )
    stars = [
        divmod(index, 40)
        for index, code in enumerate(codes[:1000])
        if code in STAR_TILES
    ]
    report.check(
        "flight.stars_clear_of_collision_rows_and_hud",
        len(stars) >= 10
        and all(r <= STAR_LAST_ROW and (r, c) not in DASHBOARD for r, c in stars),
        {
            "stars": len(stars),
            "lowest_row": max((r for r, _ in stars), default=None),
            "on_the_dashboard": [cell for cell in stars if cell in DASHBOARD],
        },
        f"at least 10 stars, none below row {STAR_LAST_ROW} or on the "
        "dashboard",
    )
    if session.args.title_charset is not None:
        charset_addr, charset = load_prg(session.args.title_charset)
        resident = monitor.memory_paused(
            charset_addr, charset_addr + len(charset) - 1, session.ram
        )
        report.check(
            "flight.glyph_page_intact",
            not glyph_page_changes(resident, charset),
            glyph_page_changes(resident, charset)[:8],
            f"${charset_addr:04X}-${charset_addr + len(charset) - 1:04X} identical "
            f"to {session.args.title_charset.name}, apart from the dial faces",
        )
        check_dials(session, report, charset_addr, charset)

    # The reference model rebuilds the ground from the same random bytes and level.
    if session.args.title_charset is not None:
        expected = terrain_model.generate(
            monitor.memory_paused(RNG_TABLE, RNG_TABLE + 0x3FF),
            ground_state(session)["level"] or 0,
            terrain_model.load_lookup(session.args.title_charset),
        )
        wrong = terrain_model.differences(expected, codes, bytes(colors))
        report.check(
            "flight.ground_matches_reference_model",
            not wrong,
            {"different_cells": len(wrong), "sample": wrong[:4]},
            "every rock, slope, crater, pad and star cell as tools/terrain_model.py "
            "draws it",
        )

    # Pads are the RNG-placed runs of the pad-surface tile (100). Their exact
    # columns vary per game, so group contiguous runs and prove each carries the
    # green body colour with grey edge cells.
    pads: list[dict[str, Any]] = []
    for row in range(12, 25):
        col = 0
        while col < 40:
            offset = row * 40 + col
            if codes[offset] == PAD_SURFACE_TILE:
                start = col
                while col < 40 and codes[row * 40 + col] == PAD_SURFACE_TILE:
                    col += 1
                cells = [colors[row * 40 + c] & 0x0F for c in range(start, col)]
                pads.append(
                    {
                        "row": row,
                        "cols": [start, col - 1],
                        "width": col - start,
                        "colours": cells,
                        "edges": [cells[0], cells[-1]],
                    }
                )
            else:
                col += 1
    report.facts["landing_pads"] = pads
    well_formed = [
        pad
        for pad in pads
        if PAD_BODY_COLOR in pad["colours"]
        and pad["edges"] == [PAD_EDGE_COLOR, PAD_EDGE_COLOR]
        and pad["width"] == 4
    ]
    report.check(
        "flight.landing_pads_rendered",
        3 <= len(pads) <= 5,
        {"pad_runs": len(pads), "rows": sorted({pad["row"] for pad in pads})},
        "3-5 pad-surface runs (screen code 100) across the terrain",
    )
    report.check(
        "flight.landing_pad_colour_pattern",
        len(well_formed) >= 3,
        {
            "well_formed": len(well_formed),
            "sample": well_formed[0] if well_formed else None,
        },
        "at least 3 four-cell pads with a green (5) body flanked by yellow (7) edges",
    )
    report.check(
        "flight.hud_row_present",
        any("lems" in line for line in screen),
        [line for line in screen if "lems" in line],
        "status row containing 'lems'",
    )
    check_flag_layover_rendered(session, report)
    check_rendered_pixels(session, report, "flight")
    session.snapshot("flight")
    report.facts["flight_screen"] = [line for line in screen if line.strip()]


def glyph_page_changes(resident: bytes, charset: bytes) -> list[int]:
    """Offsets that changed, leaving out the dial faces the needles are drawn in."""
    dials = range(DIAL_CODE * 8, DIAL_CODE * 8 + 3 * DIAL_BYTES)
    return [
        offset
        for offset, (seen, built) in enumerate(zip(resident, charset))
        if seen != built and offset not in dials
    ]


def dial_positions(vel: int, fuel: int, hor: int) -> dict[str, int]:
    """Needle position, 0-24 clockwise, that src/dials.s should show."""
    size = abs(hor) if abs(hor) < 5 else min(12, (abs(hor) + 8) // 3)
    return {
        "vel": 0 if vel < 0 else vel if vel < 7 else min(24, (vel + 6) // 2),
        "fuel": min(24, fuel // 40),
        "hor": 12 - size if hor < 0 else 12 + size,
    }


def check_dials(
    session: Session, report: Report, charset_addr: int, charset: bytes
) -> None:
    """Every needle must be one whole needle, at the number printed beneath it.

    A needle moves at most three positions per flight loop, so let twelve loops pass
    for the fuel needle to climb from its stop. Line 430 stores the lander's Y once a
    loop, between two updates of the dials.
    """
    monitor = session.monitor
    assert monitor is not None
    for _ in range(12):
        monitor.stop_on_store(0xD001)
    resident = monitor.memory_paused(
        charset_addr, charset_addr + len(charset) - 1, session.ram
    )
    screen = decode_screen(session.screen_codes())
    _, dials = load_prg(session.args.dials_prg)
    shapes = [
        dials[start : start + 12]
        for start in range(DIAL_SHAPES, DIAL_SHAPES + 13 * 12, 12)
    ]
    drawn = {}
    for dial, name in enumerate(READING_COLUMNS):
        base = DIAL_CODE * 8 + dial * DIAL_BYTES
        lit = {
            (offset // 24 * 8 + bit, offset % 24)
            for offset in range(DIAL_BYTES)
            for bit in range(8)
            if (resident[base + offset] ^ charset[base + offset]) >> (7 - bit) & 1
        }
        drawn[name] = next(
            (
                position
                for position in range(25)
                if lit
                == {
                    (
                        15 - (pixel >> 4) if position < 13 else 16 + (pixel >> 4),
                        (pixel & 15) + 5,
                    )
                    for pixel in shapes[min(position, 24 - position)]
                    if pixel != 0xFF
                }
            ),
            None,
        )
    readings = {
        name: screen[READING_ROW][left:right].strip()
        for name, (left, right) in READING_COLUMNS.items()
    }
    numbers = all(re.fullmatch(r"-?\d+", text) for text in readings.values())
    wanted = dial_positions(*map(int, readings.values())) if numbers else None
    report.check(
        "flight.dials_agree_with_their_numbers",
        numbers and drawn == wanted,
        {"needles": drawn, "numbers": readings},
        {"needles": wanted},
    )


def check_sprite_data(session: Session, report: Report) -> None:
    monitor = session.monitor
    assert monitor is not None
    sprite_addr, sprites = load_prg(session.args.sprite_prg)
    end = sprite_addr + len(sprites) - 1
    resident = bytearray()
    cursor = sprite_addr
    while cursor <= end:
        chunk_end = min(cursor + 0x0FFF, end)
        resident.extend(monitor.memory_paused(cursor, chunk_end, session.ram))
        cursor = chunk_end + 1
    mismatch = [
        f"${sprite_addr + index:04X}"
        for index, (seen, expected) in enumerate(zip(resident, sprites))
        if seen != expected
    ]
    report.check(
        f"runtime.sprite_data_resident_at_${sprite_addr:04X}",
        not mismatch and len(resident) == len(sprites),
        f"{len(resident)} bytes read, {len(mismatch)} mismatches {mismatch[:4]}",
        f"{len(sprites)} bytes identical to {session.args.sprite_prg.name}",
    )
    bank_base = session.args.vic_bank * 0x4000
    blocks = {}
    for pointer in (187, 194, FLAG_SLOT, FIELD_SLOT, 253, 254):
        address = bank_base + pointer * 64
        offset = address - sprite_addr
        blocks[pointer] = f"${address:04X}"
        report.check(
            f"runtime.pointer_{pointer}_block_matches_file",
            0 <= offset and resident[offset : offset + 64] == sprites[offset : offset + 64],
            f"${address:04X} (file offset {offset})",
            "VIC-visible block equals relocated file content",
        )
    # The flag block must actually carry the patched shape (non-empty) at $BCC0.
    flag_address = bank_base + FLAG_SLOT * 64
    flag_offset = flag_address - sprite_addr
    flag_resident = resident[flag_offset : flag_offset + 64]
    report.check(
        f"runtime.flag_shape_resident_at_${flag_address:04X}",
        flag_address == 0xBCC0 and any(flag_resident),
        f"${flag_address:04X}, {sum(1 for b in flag_resident if b)} non-zero bytes",
        "the refuel flag shape is resident at $BCC0",
    )
    report.facts["pointer_block_addresses"] = blocks


def check_filler(session: Session, report: Report) -> None:
    if session.args.filler is None:
        return
    monitor = session.monitor
    assert monitor is not None
    start, end, value = session.args.filler
    resident = bytearray()
    cursor = start
    while cursor <= end:
        chunk_end = min(cursor + 0x0FFF, end)
        resident.extend(monitor.memory_paused(cursor, chunk_end, session.ram))
        cursor = chunk_end + 1
    # The procedural layer's DIM arrays and scalars live just above the compiled
    # PRG end, so BASIC's live data (up to STREND) legitimately overwrites the low
    # part of the filler. Prove the region above STREND -- the true code+data
    # growth headroom up to the music player -- is untouched filler, and report
    # how much BASIC's runtime claimed below it.
    zp = monitor.memory_paused(0x2D, 0x32)
    vartab = zp[0] | zp[1] << 8
    strend = zp[4] | zp[5] << 8
    free_start = max(start, strend)
    bad = [
        f"${start + index:04X}"
        for index, byte in enumerate(resident)
        if start + index >= free_start and byte != value
    ]
    basic_claim = max(0, min(end + 1, strend) - start)
    report.facts["capacity_filler"] = {
        "filler_range": f"${start:04X}-${end:04X}",
        "basic_vartab": f"${vartab:04X}",
        "basic_strend": f"${strend:04X}",
        "basic_claimed_bytes_in_range": basic_claim,
        "free_filler_range": f"${free_start:04X}-${end:04X}",
        "free_filler_bytes": max(0, end - free_start + 1),
    }
    report.check(
        "capacity.free_filler_intact_above_basic_data",
        not bad and end >= free_start,
        f"{max(0, end - free_start + 1)} bytes above STREND ${strend:04X}, "
        f"{len(bad)} altered {bad[:4]}; BASIC claimed {basic_claim} bytes "
        f"(${start:04X}-${strend - 1:04X})",
        f"filler from ${free_start:04X}-${end:04X} still 0x{value:02x}",
    )


def check_memory_pointers(session: Session, report: Report) -> None:
    monitor = session.monitor
    assert monitor is not None
    zp = monitor.memory_paused(0x2B, 0x38)
    pointers = {
        "TXTTAB": zp[0] | zp[1] << 8,
        "VARTAB": zp[2] | zp[3] << 8,
        "ARYTAB": zp[4] | zp[5] << 8,
        "STREND": zp[6] | zp[7] << 8,
        "FRETOP": zp[8] | zp[9] << 8,
        "MEMSIZ": zp[12] | zp[13] << 8,
    }
    report.facts["basic_pointers"] = {
        name: f"${value:04X}" for name, value in pointers.items()
    }
    sprite_addr, sprites = load_prg(session.args.sprite_prg)
    report.check(
        "capacity.string_space_below_relocated_sprites",
        pointers["MEMSIZ"] <= sprite_addr,
        f"MEMSIZ ${pointers['MEMSIZ']:04X}, sprites ${sprite_addr:04X}",
        "BASIC never allocates into the relocated sprite region",
    )
    report.check(
        "capacity.array_space_above_code",
        pointers["STREND"] >= pointers["VARTAB"],
        f"VARTAB ${pointers['VARTAB']:04X}, STREND ${pointers['STREND']:04X}",
        "array/string end at or above the variable table",
    )


def check_pause(session: Session, report: Report) -> None:
    monitor = session.monitor
    assert monitor is not None
    monitor.inject_paused(F1)
    deadline = time.monotonic() + 15.0
    tile = color = None
    while time.monotonic() < deadline:
        tile = monitor.memory_paused(session.screen_base, session.screen_base)[0]
        color = monitor.memory_paused(0xD800, 0xD800)[0] & 0x0F
        monitor.resume()
        if tile == PAUSE_TILE and color == PAUSE_COLOR:
            break
        time.sleep(0.01)
    report.equal(f"pause.tile_at_${session.screen_base:04X}", tile, PAUSE_TILE)
    report.equal("pause.colour_at_$D800", color, PAUSE_COLOR)
    session.snapshot("pause")
    monitor.inject_paused(F1)
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        tile = monitor.memory_paused(session.screen_base, session.screen_base)[0]
        monitor.resume()
        if tile == UNPAUSED_TILE:
            break
        time.sleep(0.01)
    report.equal(f"pause.tile_restored_at_${session.screen_base:04X}", tile, UNPAUSED_TILE)


def player_stick(
    ahead: int, below: int, fall: float, drift: int, pointer: int, dropping: bool
) -> int:
    """Joystick bits that hold altitude over to the pad, then drop and brake late."""
    if not dropping:
        fall_limit = 4 if below > 110 else 0
    else:
        braking = (fall - 3) * (fall + 8) / 24 + 6
        fall_limit = 3 if below <= braking else 60
    wanted = 0 if abs(ahead) < 3 else min(8, int((8 * abs(ahead)) ** 0.5))
    if ahead < 0:
        wanted = -wanted
    coast = 0 if fall > fall_limit else 16
    if wanted > drift:
        return 15 + coast if pointer == 188 else 7 + coast
    if wanted < drift:
        return 15 + coast if pointer == 194 else 11 + coast
    if pointer in (188, 189):
        return 11 + coast
    return 15 + coast if pointer == 187 else 7 + coast


def check_game_over(args: argparse.Namespace, report: Report) -> None:
    """Lose every lander twice: once to hear the dirge out, once to cut it short."""
    session = Session(
        args, shot_prefix=f"{args.shot_prefix}-over", control_port_io=True, warp=True
    )
    monitor = session.monitor
    assert monitor is not None

    def jiffies() -> int:
        return int.from_bytes(monitor.memory_paused(0xA0, 0xA2), "big")

    def start_game() -> list[str]:
        monitor.inject_paused(F7)
        monitor.resume()
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            screen = session.screen()
            if all(needle in "\n".join(screen).lower() for needle in FLIGHT_NEEDLES):
                if status_values(screen)[0] is not None:
                    return screen
            monitor.resume()
            time.sleep(0.01)
        raise TimeoutError("no flight after F7")

    def lose() -> None:
        deadline = time.monotonic() + 100
        while not monitor.memory_paused(DIRGE_PLAYING, DIRGE_PLAYING)[0]:
            if time.monotonic() > deadline:
                raise TimeoutError("the dirge never started")
            monitor.resume()
            time.sleep(0.002)

    try:
        monitor.set_joyport(1, 0x1F)
        session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)
        # A player who only crashes scores nothing, so give them a record to keep.
        record = 74321
        monitor.set_memory(SAVED_HIGH_SCORE, record.to_bytes(3, "little"))
        # Line 50 reads it when the title hands over.
        first = status_values(start_game())[0]
        lose()
        began = jiffies()
        raw = monitor.memory_paused(0x0314, 0x0315)
        vector = raw[0] | raw[1] << 8
        over = session.screen()
        session.snapshot("dirge")
        while monitor.memory_paused(DIRGE_PLAYING, DIRGE_PLAYING)[0]:
            monitor.resume()
            time.sleep(0.002)
        lasted = (jiffies() - began) / 60
        report.check(
            "game_over.dirge_plays_for_15_to_20_seconds",
            15 <= lasted <= 20 and DIRGE_START <= vector < DIALS_START
            and "game over" in "\n".join(over).lower(),
            {"seconds": round(lasted, 1), "irq_vector": f"${vector:04X}"},
            "a player's game over hooks src/dirge.s for 15 to 20 seconds",
        )
        # No key has been pressed since the game began.
        title = session.wait_for_screen(TITLE_NEEDLES, 30.0)
        installed, chained = music_irq_installed(session)
        report.check(
            "game_over.returns_to_title_by_itself",
            installed,
            {"title": [line for line in title if line.strip()], "irq_vector": chained},
            "the title and its music, with no key pressed",
        )
        check_song_intact(session, report, "game_over.title_song_intact_after_game")
        monitor.resume()
        second = status_values(start_game())[0]
        report.equal("game_over.high_score_survives_the_title", [first, second], [record] * 2)
        lose()
        monitor.resume()
        time.sleep(0.02)
        again = start_game()
        raw = monitor.memory_paused(0x0314, 0x0315)
        vector = raw[0] | raw[1] << 8
        report.check(
            "game_over.f7_cuts_the_dirge_short",
            not monitor.memory_paused(DIRGE_PLAYING, DIRGE_PLAYING)[0]
            and SOUND_START <= vector < TERRAIN_START,
            {"irq_vector": f"${vector:04X}", "screen": [line for line in again if line.strip()]},
            "a new game with the flight sound hooked again",
        )
    finally:
        monitor.set_joyport(1, 0x1F)
        session.close()
    report.screenshots.extend(session.screenshots)


def check_player_landing(args: argparse.Namespace, report: Report) -> None:
    """Land through the joystick, as a player would, and inspect the next level.

    Attract mode prints a banner that a player's game does not, so only this path
    shows what a level change leaves behind for a player.
    """
    session = Session(
        args,
        shot_prefix=f"{args.shot_prefix}-player",
        control_port_io=True,
        warp=True,
    )
    monitor = session.monitor
    assert monitor is not None
    outcomes: list[str] = []
    screen: list[str] = []
    codes = b""
    try:
        session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)
        monitor.set_joyport(1, 0x1F)
        monitor.inject_paused(F7)
        monitor.stop_on_store(0xD000)
        session.wait_for_screen(FLIGHT_NEEDLES, 30.0)
        while len(outcomes) < 3 and "landed" not in outcomes:
            dropping = False
            flying = False
            # Every flight frame stores the lander's Y once, at line 430. The
            # readouts at that moment still belong to the previous frame.
            for _ in range(600):
                monitor.stop_on_store(0xD001)
                vic = monitor.memory_paused(0xD000, 0xD01F)
                y = vic[1]
                if flying and y in (12, 28):
                    outcomes.append("landed" if y == 28 else "crashed")
                    break
                codes = session.screen_codes()
                screen = decode_screen(codes)
                speeds = [
                    re.match(r"\s*(-?\d+)", screen[READING_ROW][left:right])
                    for left, right in (READING_COLUMNS["vel"], READING_COLUMNS["hor"])
                ]
                if y <= 28 or not all(speeds):
                    continue
                flying = True
                fall, drift = (int(match.group(1)) for match in speeds if match)
                pointer = monitor.memory_paused(
                    session.pointer_base, session.pointer_base
                )[0]
                thrusting = vic[0x15] == THRUST_ENABLE
                if thrusting:
                    drift += {188: 1, 189: 2, 194: -1, 193: -2}.get(pointer, 0)
                x = vic[0] + (256 if vic[0x10] & 1 else 0)
                pads = [
                    (24 + 8 * match.start() + 4, 50 + 8 * row - 14)
                    for row in range(12, 24)
                    for match in re.finditer(
                        bytes((PAD_SURFACE_TILE,)) * 4,
                        codes[row * 40 : row * 40 + 40],
                    )
                ]
                pad_x, pad_y = min(pads, key=lambda pad: abs(pad[0] - x))
                dropping = dropping or (abs(pad_x - x) < 3 and abs(drift) < 2)
                monitor.set_joyport(
                    1,
                    player_stick(
                        pad_x - x, pad_y - y, fall + 0.5, drift, pointer, dropping
                    ),
                )
            else:
                outcomes.append("timed out")
            monitor.set_joyport(1, 0x1F)
        codes = session.screen_codes()
        screen = decode_screen(codes)
        session.snapshot("level")
        report.check(
            "player.lands_with_the_joystick",
            "landed" in outcomes,
            {"outcomes": outcomes, "status": screen[24].strip()},
            "a landing within three attempts",
        )
        report.check(
            "player.landing_reaches_level_two",
            bool(re.search(r"\blv\s*2\b", screen[24])),
            screen[24].strip(),
            "lv 2 in the status bar",
        )
        leftovers = {
            row: codes[row * 40 : row * 40 + 40].hex()
            for row in range(8, 12)
            if codes[row * 40 : row * 40 + 40].strip(b"\x20")
        }
        report.check(
            "player.level_message_leaves_the_sky_empty",
            not leftovers,
            {"rows_not_blank": leftovers},
            "rows 8-11 blank once the level message is erased; anything left "
            "there would trigger the landing collision test in mid-air",
        )
        if "landed" in outcomes:
            # Line 837 has just parked the lander; the next Y is the first frame.
            monitor.stop_on_store(0xD001)
        report.equal(
            "player.level_up_jingle_over_before_flight",
            list(monitor.memory_paused(SOUND_PLAYING, SOUND_EVENT)),
            [0, LEVEL_UP_NOTES],
        )
    finally:
        session.close()


def find_pads(codes: bytes) -> list[tuple[int, int, bool, bool]]:
    """Left edge and landing Y of every pad, and whether the ground falls at each side."""
    pads = []
    for row in range(12, 24):
        line = codes[row * 40 : row * 40 + 40]
        for match in re.finditer(bytes((PAD_SURFACE_TILE,)) * 4, line):
            start, end = match.span()
            pads.append((
                24 + 8 * start,
                50 + 8 * row - 14,
                start > 0 and line[start - 1] == 0x20,
                end < 40 and line[end] == 0x20,
            ))
    return pads


def fly_to_touchdown(session: Session, one_leg: bool) -> bool:
    """Fly one lander down. True once the dust of a landing appears, False on a crash."""
    monitor = session.monitor
    assert monitor is not None
    dropping = flying = False
    try:
        for _ in range(3000):
            # Near the ground stop at the dust as well, which line 1700 puts on sprite 6.
            monitor.stop_on_store(0xD001, 0xD00D if dropping else None)
            vic = monitor.memory_paused(0xD000, 0xD01F)
            pointers = monitor.memory_paused(session.pointer_base, session.pointer_base + 7)
            y = vic[1]
            if dropping and pointers[6] == DUST_SLOT:
                return True
            if flying and y in (12, 28):
                return False
            codes = session.screen_codes()
            screen = decode_screen(codes)
            speeds = [
                re.match(r"\s*(-?\d+)", screen[READING_ROW][left:right])
                for left, right in (READING_COLUMNS["vel"], READING_COLUMNS["hor"])
            ]
            if y <= 28 or not all(speeds):
                continue
            flying = True
            fall, drift = (int(match.group(1)) for match in speeds if match)
            if vic[0x15] == THRUST_ENABLE:
                drift += {188: 1, 189: 2, 194: -1, 193: -2}.get(pointers[0], 0)
            x = vic[0] + (256 if vic[0x10] & 1 else 0)
            targets = [
                (left + shift, pad_y)
                for left, pad_y, falls_left, falls_right in find_pads(codes)
                for shift, usable in (
                    ((15, falls_right), (-7, falls_left)) if one_leg else ((4, True),)
                )
                if usable
            ]
            if not targets:
                return False
            goal_x, goal_y = min(targets, key=lambda target: abs(target[0] - x))
            dropping = dropping or (abs(goal_x - x) < 3 and abs(drift) < 2)
            monitor.set_joyport(
                1,
                player_stick(
                    goal_x - x, goal_y - y, fall + 0.5, drift, pointers[0], dropping
                ),
            )
        raise TimeoutError("the lander never came down")
    finally:
        monitor.set_joyport(1, 0x1F)


def watch_landing_scene(session: Session) -> dict[str, Any]:
    """Look at every frame from the dust until BASIC ends the scene."""
    monitor = session.monitor
    assert monitor is not None
    states: list[int] = []
    poses: set[int] = set()
    changed = {"earth": 0, "module": 0}
    first: dict[str, bytes] = {}
    last: tuple[bytes, bytes, bytes, int, dict[str, int]] | None = None
    screen: list[str] = []
    began = settled = clock = 0
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        width, _, pixels, inner = monitor.display()
        running = monitor.memory_paused(EVA_RUNNING, EVA_RUNNING)[0]
        clock = int.from_bytes(monitor.memory_paused(0xA0, 0xA2), "big")
        vic = monitor.memory_paused(0xD000, 0xD02E)
        if running:
            began = began or clock
            state = monitor.memory_paused(EVA_STATE, EVA_STATE)[0]
            if not states or states[-1] != state:
                states.append(state)
                settled = clock
            pointers = monitor.memory_paused(session.pointer_base, session.pointer_base + 7)
            poses.add(pointers[0])
            for name, x in (("earth", 60), ("module", vic[14])):
                left, top = inner["x_offset"] + x - 24, inner["y_offset"] + 5
                area = b"".join(
                    pixels[row * width + left : row * width + left + 24]
                    for row in range(top, top + 26)
                )
                changed[name] += first.setdefault(name, area) != area
            last = (vic, pointers, pixels, width, inner)
            if state in (7, 8) and clock - settled == 20:
                session.snapshot("scene")
            now = session.screen()
            if not screen or len(now[8].strip()) >= len(screen[8].strip()):
                screen = now
        elif began:
            break
    assert last is not None
    vic_after = monitor.memory_paused(0xD000, 0xD01F)
    vic, pointers, pixels, width, inner = last
    suit_x = vic[12] + (256 if vic[0x10] & 0x40 else 0)
    cloth = [
        pixels[row * width + column]
        for row in range(inner["y_offset"] + vic[13] - 49, inner["y_offset"] + vic[13] - 42)
        for column in range(
            inner["x_offset"] + suit_x - 24 - 24, inner["x_offset"] + suit_x - 24 + 48
        )
    ]
    return {
        "states": states,
        "lander": sorted(poses),
        "suit": pointers[6],
        "flag_pixels": {name: cloth.count(code) for name, code in (("green", 5), ("blue", 6))},
        "scenery_changes": changed,
        "settled_after": settled - began,
        "lasted": clock - began,
        "message": screen[8].strip().lower(),
        "after": vic_after,
    }


def check_landing_scene(args: argparse.Namespace, report: Report) -> None:
    """Land properly, then on one leg, as a player, and watch what happens after."""
    for one_leg in (False, True):
        name = "one_leg" if one_leg else "landing"
        session = Session(
            args, shot_prefix=f"{args.shot_prefix}-{name}", control_port_io=True, warp=True
        )
        monitor = session.monitor
        assert monitor is not None
        try:
            session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)
            monitor.set_joyport(1, 0x1F)
            monitor.inject_paused(F7)
            monitor.stop_on_store(0xD000)
            session.wait_for_screen(FLIGHT_NEEDLES, 30.0)
            tries = 0
            down = False
            while tries < 4 and not down:
                tries += 1
                down = fly_to_touchdown(session, one_leg)
            if not down:
                report.check(f"scene.{name}_reached", False, tries, "down within 4 tries")
                continue
            before = session.screen_codes()
            scores = status_values(decode_screen(before))
            seen = watch_landing_scene(session)
            after = seen.pop("after")
            report.check(
                f"scene.{name}_plays_to_its_end",
                seen["states"]
                in (
                    [[0, 1, 2] + [3, 4] * hops + [8] for hops in range(1, 6)]
                    if one_leg
                    else [[0, 2] + [3, 4] * hops + [5, 6, 7] for hops in range(1, 6)]
                )
                and seen["suit"] == EVA_SUIT
                and seen["settled_after"] + 30 < seen["lasted"],
                seen,
                "every stage in order, done half a second before BASIC moves on",
            )
            report.check(
                f"scene.{name}_leaves_the_sky_alone",
                not any(seen["scenery_changes"].values())
                and list(after[4:8]) == [60] * 4
                and after[0x1C] == 0
                and not after[0x15] & 0x40,
                {"changes": seen["scenery_changes"], "after": after.hex()},
                "the Earth and the command module look the same in every picture",
            )
            report.check(
                f"scene.{name}_has_the_right_ending",
                (
                    len(seen["lander"]) == 2
                    and bool({188, 194} & set(seen["lander"]))
                    and not any(seen["flag_pixels"].values())
                    and "one leg off" in seen["message"]
                )
                if one_leg
                else seen["lander"] == [187] and min(seen["flag_pixels"].values()) >= 8,
                seen,
                "a tipped lander and a message" if one_leg else "an upright lander and a flag",
            )
            if one_leg:
                monitor.stop_on_store(0xD010)
                deadline = time.monotonic() + 20
                codes = before
                while time.monotonic() < deadline:
                    monitor.stop_on_store(0xD001)
                    codes = session.screen_codes()
                    if monitor.memory_paused(0xD001, 0xD001)[0] not in (12, 28):
                        break
                now = status_values(decode_screen(codes))
                report.check(
                    "scene.one_leg_costs_a_lander_and_earns_nothing",
                    now == (scores[0], scores[1], (scores[2] or 0) - 1)
                    and ground_state(session)["level"] == 1
                    and codes[12 * 40 : 24 * 40] == before[12 * 40 : 24 * 40],
                    {"before": scores, "after": now},
                    "the same score, level and ground, and one lander fewer",
                )
        finally:
            session.close()


def least_fuel(stress: int) -> float:
    """Fuel that a perfect pilot needs from the top of the screen to the low pad."""
    fall = 37 + stress / 8  # the slowest entry after line 120 has wrapped the speed
    height, fuel, part = 186.0, 0.0, 0.0
    while height > 0:
        if fall > 5 and (fall * fall - 25) / 24 >= height:
            part += stress * (20 + int(fall)) / 1024
            fuel += 1
            fall -= 0.6
        else:
            fall += 0.6
        height -= 0.1 + fall / 20
    return fuel + part


def difficulty_logic(variant: dict[int, str], report: Report) -> None:
    """The ramp: nothing on level 1, always steeper, and never playable forever."""
    lines = {
        60: "df=.:",
        120: "ifn2>47+df/8thenn2=37+df/8",
        831: "df=df+6:ifdf>250thendf=250",
        833: "iflz=.thendf=df-3:ifdf<4*lv-4thendf=4*lv-4:ifdf>250thendf=250",
        970: "df=.:",
    }
    wrong = [
        line
        for line, text in lines.items()
        if _normalize(text) not in _normalize(variant.get(line, ""))
    ]
    stress = 0
    course = [0]
    for level in range(2, 61):  # the easiest game: every spare lander lost at once
        stress = min(250, stress + 6)
        if level <= 5:
            stress = max(4 * level - 4, stress - 3)
        course.append(stress)
    ends = next(
        (level for level, value in enumerate(course, 1) if least_fuel(value) > 1000), None
    )
    report.check(
        "difficulty.always_rises_and_always_ends",
        not wrong
        and all(later > earlier for earlier, later in zip(course[:40], course[1:41]))
        and ends is not None
        and ends <= 45,
        {"lines_changed": wrong, "level_30": course[29], "last_level_for_anyone": ends},
        "0 on level 1, higher on each level even with a crash on each of the first five, "
        "and past a full tank for a perfect pilot by level 45",
    )


CAVERN_LEVEL = 18
CAVERN_STRESS = 102


def fly_into_cavern(
    session: Session, ground: terrain_model.Terrain, seen: dict[str, Any]
) -> bool:
    """Come down beside the roof, slip in under it and land. False on a crash."""
    monitor = session.monitor
    assert monitor is not None
    # After a crash, wait for the next lander at the top of the screen.
    while seen["crashes"]:
        monitor.stop_on_store(DIALS_START + 8)
        if 28 < monitor.memory_paused(0xD001, 0xD001)[0] < 60:
            break
    height, first = next(pad for pad in ground.pads if 0 < pad[0] < 5)
    pad_x, pad_y = 24 + 8 * first, 242 - 8 * height
    room, side = ground.mouth
    cover = 3 if CAVERN_LEVEL >= 14 else 2
    if side > 0:
        opening = (pad_x + 8 * cover, pad_x + 32 + 8 * room)
    else:
        opening = (pad_x - 8 * room, pad_x + 32 - 8 * cover)
    beside = max(25, (opening[0] + opening[1] - 24) // 2)
    under = 50 + 8 * (ground.roof + 1)
    x = y = passes = 0
    before: tuple[int, int, int, int] | None = None
    try:
        for _ in range(3000):
            near = pad_y - y < 9 and passes > 30
            if near:
                monitor.stop_on_store(0xD001, 0xD00D)
            else:
                monitor.stop_on_store(DIALS_START + 8)
            vic = monitor.memory_paused(0xD000, 0xD015)
            pointers = monitor.memory_paused(session.pointer_base, session.pointer_base + 7)
            x, y = vic[0] + (256 if vic[0x10] & 1 else 0), vic[1]
            if pointers[6] == DUST_SLOT:
                return True
            if pointers[0] in EXPLOSION_POINTERS or (passes > 30 and y <= 28):
                seen["crashes"].append({"from": before, "x": x, "y": y, "pad": (pad_x, pad_y)})
                return False
            values = monitor.memory_paused(DIALS_START + 6, DIALS_START + 9)
            fall, drift = values[0] - 128, values[1] - 128
            fuel = values[2] + 256 * values[3]
            if not near:
                passes += 1
                if passes == 1:
                    monitor.set_memory(STRESS, bytes((CAVERN_STRESS,)))
                elif before is not None and passes > 3:
                    used = monitor.memory_paused(BURNED, BURNED)[0]
                    thrust, speed = before[0], abs(before[1])
                    seen["passes"] += 1
                    seen["used"] += used
                    if thrust:
                        seen["wanted"] += CAVERN_STRESS * (20 + speed) / 1024
                    elif used:
                        seen["used_coasting"] += used
                    if not 0 <= before[2] - fuel - used <= 3:
                        seen["tank_wrong"] += 1
                before = (vic[0x15] == THRUST_ENABLE, fall, fuel, y)
                if 12 <= passes < 40 and not seen["crashes"]:  # pretend that the tank is nearly dry
                    monitor.set_memory(DIALS_START + 8, bytes((200, 0)))
                    seen["alarm"] += monitor.memory_paused(ALARM_WATCH, ALARM_WATCH)[0] > 0
                    seen["tones"].add(monitor.memory_paused(ALARM_PITCH, ALARM_PITCH)[0])
                    # The dials are drawn after this stop, so they lag by one pass.
                    column = READING_COLUMNS["fuel"][0]
                    colours = monitor.memory_paused(
                        0xD800 + READING_ROW * 40 + column,
                        0xD800 + READING_ROW * 40 + column + 3,
                    )
                    if passes > 14:
                        seen["tints"] |= {value & 15 for value in colours}
                elif passes == 90 and not seen["crashes"]:
                    seen["alarm_after"] = monitor.memory_paused(ALARM_WATCH, ALARM_WATCH)[0]
            inside = y > under - 4
            ahead = (pad_x + 4 if inside else beside) - x
            limit, share = (3, 3) if inside or y > 110 else (12, 5)
            wanted = 0
            if abs(ahead) > (4 if pad_y - y < 16 else 1):
                wanted = max(-limit, min(limit, int(ahead / share) or (1 if ahead > 0 else -1)))
            change = wanted - drift
            if pad_y - y < 6 and abs(drift) < 2:
                change = 0  # stay upright for the touch
            attitude = 188 if change > 0 else 194 if change < 0 else 187
            pointer = pointers[0]
            turn = 0
            if pointer != attitude:
                right = (pointer, attitude) in ((187, 188), (194, 187), (194, 188), (193, 194))
                turn = 8 if right else 4
            if pad_y - y < 45:
                fall_limit = 4
            elif abs(ahead) > 3 and not inside and y >= 70:
                fall_limit = 3 if y < 95 else -3
            else:
                fall_limit = 14
            thrust = fall >= fall_limit or (change and pointer == attitude and fall > -3)
            monitor.set_joyport(1, 0x1F & ~turn & ~(16 if thrust else 0))
        raise TimeoutError("the lander never came down")
    finally:
        monitor.set_joyport(1, 0x1F)


def crash_with_engine_on(session: Session) -> dict[str, Any]:
    """Hit the ground with the engine running; return the tank before and after.

    Line 535 charges a pass for the one before it, so the pass that ends the flight is
    only paid for if line 1330 does it. The next round shows what was left.
    """
    monitor = session.monitor
    assert monitor is not None
    last = {"y": 0, "fuel": 0, "fall": 0, "thrust": False}
    try:
        for passes in range(1, 600):
            monitor.stop_on_store(DIALS_START + 8)
            vic = monitor.memory_paused(0xD000, 0xD015)
            values = monitor.memory_paused(DIALS_START + 6, DIALS_START + 9)
            fuel = values[2] + 256 * values[3]
            if last["thrust"] and vic[1] < last["y"] - 60:
                used = CAVERN_STRESS * (20 + abs(last["fall"])) / 1024
                # Fire is still held, so the new round's first pass has used 1 as well.
                fuel += vic[0x15] == THRUST_ENABLE
                return {**last, "fuel_next_round": fuel, "last_pass_burn": round(used, 1)}
            if passes == 1:
                monitor.set_memory(STRESS, bytes((CAVERN_STRESS,)))
            last = {
                "y": vic[1], "fuel": fuel, "fall": values[0] - 128,
                "thrust": vic[0x15] == THRUST_ENABLE,
            }
            monitor.set_joyport(1, 0x0F if 130 < vic[1] else 0x1F)
        raise TimeoutError("the lander never crashed")
    finally:
        monitor.set_joyport(1, 0x1F)


def check_difficulty(args: argparse.Namespace, report: Report) -> None:
    """Give a new game the ground and the fuel burn of a late level, and fly it."""
    session = Session(
        args, shot_prefix=f"{args.shot_prefix}-cavern", control_port_io=True, warp=True
    )
    monitor = session.monitor
    assert monitor is not None
    try:
        session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)
        monitor.set_joyport(1, 0x1F)
        monitor.inject_paused(F7)
        monitor.stop_on_store(TERRAIN_START + 3)  # line 1103 names the level; change it
        monitor.set_memory(TERRAIN_START + 3, bytes((CAVERN_LEVEL,)))
        monitor.stop_on_store(DIALS_START + 8)
        codes = session.screen_codes()
        ground = terrain_model.generate(
            monitor.memory_paused(RNG_TABLE, RNG_TABLE + 0x3FF),
            CAVERN_LEVEL,
            terrain_model.load_lookup(args.title_charset),
        )
        wrong = terrain_model.differences(ground, codes, monitor.memory_paused(0xD800, 0xDBE7))
        roof = monitor.memory_paused(CAVERN_ROOF, CAVERN_ROOF)[0]
        report.check(
            "difficulty.cavern_matches_reference_model",
            not wrong and roof == ground.roof > 0,
            {"different_cells": len(wrong), "sample": wrong[:4], "roof": roof},
            "a roof over the low pad, cell for cell as tools/terrain_model.py draws it",
        )
        seen: dict[str, Any] = {
            "passes": 0, "used": 0, "wanted": 0.0, "used_coasting": 0, "tank_wrong": 0,
            "crashes": [], "alarm": 0, "tones": set(), "tints": set(), "alarm_after": None,
        }
        down = False
        while not down and len(seen["crashes"]) < 3:  # a crash keeps the ground
            down = fly_into_cavern(session, ground, seen)
        session.snapshot("down")
        report.check(
            "difficulty.cavern_can_be_flown",
            down,
            {
                "landed": down,
                "passes": seen["passes"],
                "crashes": seen["crashes"],
                "roof": ground.roof,
                "mouth": ground.mouth,
                "pads": ground.pads,
            },
            "one of three landers comes down beside the roof, slips in under it and lands",
        )
        report.check(
            "difficulty.fuel_burn_follows_stress_and_speed",
            seen["used"] > 50
            and abs(seen["used"] - seen["wanted"]) <= 2
            and not seen["used_coasting"]
            and not seen["tank_wrong"],
            {key: seen[key] for key in ("passes", "used", "wanted", "used_coasting", "tank_wrong")},
            "stress * (20 + speed) / 1024 more on each pass with the engine on, and "
            "the tank falls by exactly that and the normal amount",
        )
        report.check(
            "difficulty.low_fuel_alarm",
            seen["alarm"] >= 26
            and len(seen["tones"]) == 2
            and len(seen["tints"]) == 2
            and seen["alarm_after"] == 0,
            {
                "alarm": seen["alarm"],
                "tones": sorted(seen["tones"]),
                "tints": sorted(seen["tints"]),
                "alarm_after": seen["alarm_after"],
            },
            "two tones and a flashing reading while the tank is low, then silence",
        )
        if down:
            scene = watch_landing_scene(session)
            report.check(
                "difficulty.scene_plays_in_the_cavern",
                scene["states"]
                in [[0, 2] + [3, 4] * hops + [5, 6, 7] for hops in range(1, 6)]
                and min(scene["flag_pixels"].values()) >= 8,
                {key: scene[key] for key in ("states", "flag_pixels", "lander")},
                "the astronaut climbs down and plants the flag outside the cavern",
            )
            tank = crash_with_engine_on(session)
            report.check(
                "difficulty.last_pass_is_charged",
                tank["last_pass_burn"] > 2
                and abs(tank["fuel"] - tank["fuel_next_round"] - tank["last_pass_burn"]) <= 1,
                tank,
                "the next round starts with the tank less what the last pass burned",
            )
    finally:
        session.close()


def check_controls(args: argparse.Namespace, report: Report) -> None:
    """Exercise joystick port 2 and both keyboard fallback paths."""
    session = Session(
        args,
        shot_prefix=f"{args.shot_prefix}-controls",
        control_port_io=True,
    )
    monitor = session.monitor
    assert monitor is not None

    def player_pointer() -> int:
        return monitor.memory_paused(session.pointer_base, session.pointer_base)[0]

    def next_player_pointer() -> int:
        monitor.stop_on_store(session.pointer_base)
        return player_pointer()

    try:
        session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)
        monitor.inject_paused(F7)
        monitor.stop_on_store(0xD000)
        session.wait_for_screen(FLIGHT_NEEDLES, 20.0)
        monitor.stop_on_store(session.pointer_base)
        monitor.set_joyport(1, 0x1F)
        initial = player_pointer()

        monitor.set_joyport(1, 0x17)
        joy_right = next_player_pointer()
        monitor.set_joyport(1, 0x1F)

        monitor.set_joyport(1, 0x1B)
        joy_left = next_player_pointer()
        monitor.set_joyport(1, 0x1F)

        monitor.set_joyport(1, 0x0F)
        # The left-direction checkpoint stopped at pointer 0. Resume through the
        # remaining change-only pointer writes and stop when fire updates $D015.
        monitor.stop_on_store(0xD015)
        joy_fire_pointers = list(
            monitor.memory_paused(
                session.pointer_base,
                session.pointer_base + EXHAUST_POINTER_INDEX,
            )
        )
        joy_fire_enabled = monitor.memory_paused(0xD015, 0xD015)[0]
        monitor.set_joyport(1, 0x1F)

        monitor.inject_paused(CURSOR_RIGHT)
        key_right = next_player_pointer()
        monitor.inject_paused(CURSOR_DOWN)
        key_down = next_player_pointer()

        key_fire_pointers = [0, 0]
        key_fire_enabled = 0
        for _ in range(4000):
            # PEEK(653) is the original modifier-key fallback. Reassert it
            # between bounded instruction runs so the KERNAL keyboard scan
            # cannot make this emulator-driven test timing-dependent.
            monitor.set_memory(653, b"\x01")
            monitor.advance_instructions(50)
            key_fire_pointers = list(
                monitor.memory_paused(
                    session.pointer_base,
                    session.pointer_base + EXHAUST_POINTER_INDEX,
                )
            )
            key_fire_enabled = monitor.memory_paused(0xD015, 0xD015)[0]
            if (
                key_fire_pointers[EXHAUST_POINTER_INDEX] - key_fire_pointers[0] == 8
                and key_fire_enabled == THRUST_ENABLE
            ):
                break
        monitor.set_memory(653, b"\0")

        monitor.inject_paused(F1)
        deadline = time.monotonic() + 15.0
        restart_pause_tile = None
        while time.monotonic() < deadline:
            restart_pause_tile = monitor.memory_paused(
                session.screen_base, session.screen_base
            )[0]
            monitor.resume()
            if restart_pause_tile == PAUSE_TILE:
                break
            time.sleep(0.01)
        monitor.inject_paused(F7)
        restarted = session.wait_for_screen(TITLE_NEEDLES, 20.0)
        restarted_text = "\n".join(restarted).lower()

        report.equal("controls.joystick2_right_rotates", joy_right, initial + 1)
        report.equal("controls.joystick2_left_rotates", joy_left, initial)
        report.check(
            "controls.joystick2_fire_thrusts",
            joy_fire_pointers[EXHAUST_POINTER_INDEX] - joy_fire_pointers[0] == 8
            and joy_fire_enabled == THRUST_ENABLE,
            {"pointers": joy_fire_pointers, "d015": joy_fire_enabled},
            f"sprite 6 exhaust pointer = player + 8 and $D015={THRUST_ENABLE}",
        )
        report.equal("controls.keyboard_right_fallback", key_right, initial + 1)
        report.equal("controls.keyboard_down_fallback", key_down, initial)
        report.check(
            "controls.keyboard_modifier_fallback_thrusts",
            key_fire_pointers[EXHAUST_POINTER_INDEX] - key_fire_pointers[0] == 8
            and key_fire_enabled == THRUST_ENABLE,
            {"pointers": key_fire_pointers, "d015": key_fire_enabled},
            f"PEEK(653) enables sprite 6 exhaust and $D015={THRUST_ENABLE}",
        )
        report.equal(
            f"controls.pause_tile_before_restart_at_${session.screen_base:04X}",
            restart_pause_tile,
            PAUSE_TILE,
        )
        report.check(
            "controls.f7_restart_returns_to_title",
            all(needle in restarted_text for needle in TITLE_NEEDLES),
            [line for line in restarted if line.strip()],
            list(TITLE_NEEDLES),
        )
        report.facts["controls"] = {
            "initial_pointer": initial,
            "joystick2_right_pointer": joy_right,
            "joystick2_left_pointer": joy_left,
            "joystick2_fire": {
                "pointers": joy_fire_pointers,
                "d015": joy_fire_enabled,
            },
            "keyboard_right_pointer": key_right,
            "keyboard_down_pointer": key_down,
            "keyboard_modifier_fire": {
                "pointers": key_fire_pointers,
                "d015": key_fire_enabled,
            },
            "restart_pause_tile": restart_pause_tile,
            "restart_title": [line for line in restarted if line.strip()],
        }
    finally:
        monitor.set_joyport(1, 0x1F)
        session.close()
    report.screenshots.extend(session.screenshots)


def descend_to_explosion(session: Session, timeout: float) -> dict[str, Any]:
    """Free-fall until the explosion starts, sampling collision and sprite state.

    The program clears $D01F by reading it once per input pass, so the latch is
    polled without side effects between those reads rather than reconstructed
    afterwards.
    """
    monitor = session.monitor
    assert monitor is not None
    deadline = time.monotonic() + timeout
    frames: list[list[int]] = []
    enabled_seen: set[int] = set()
    multicolor_seen: set[int] = set()
    latch_union = 0
    first_collision: dict[str, int] | None = None
    max_y = 0
    explosion_y: int | None = None
    while time.monotonic() < deadline:
        vic = monitor.memory_paused(0xD000, 0xD01F)
        pointers = list(
            monitor.memory_paused(session.pointer_base + 4, session.pointer_base + 7)
        )
        monitor.resume()
        latch = vic[0x1F]
        sprite_y = vic[0x01]
        latch_union |= latch
        max_y = max(max_y, sprite_y)
        if latch & 0x01 and first_collision is None:
            first_collision = {"latch": latch, "sprite_y": sprite_y}
        enabled_seen.add(vic[0x15])
        multicolor_seen.add(vic[0x1C])
        low, high = REFERENCE_EXPLOSION_POINTERS
        if vic[0x15] == 252 and all(low <= pointer <= high for pointer in pointers):
            if explosion_y is None:
                explosion_y = sprite_y
            if not frames or frames[-1] != pointers:
                frames.append(pointers)
        if len({frame[0] for frame in frames}) >= 6:
            break
        time.sleep(0.005)
    return {
        "collision_latch_union": latch_union,
        "first_collision": first_collision,
        "max_sprite_y": max_y,
        "explosion_sprite_y": explosion_y,
        "explosion_pointer_frames": frames,
        "sprite_enable_values": sorted(enabled_seen),
        "sprite_multicolour_values": sorted(multicolor_seen),
    }


def watch_explosion(session: Session, timeout: float) -> dict[str, Any]:
    """Fall until the lander blows up, then look at every frame until it is over.

    The emulator stops at the end of a frame, when src/boom.s has just set up the next
    one and sprites 2, 3 and 7 are the Earth and the command module again.
    """
    monitor = session.monitor
    assert monitor is not None
    deadline = time.monotonic() + timeout
    latch_union = 0
    first_collision: dict[str, int] | None = None
    max_y = 0
    seen: list[dict[str, Any]] = []
    pictures: list[bytes] = []
    geometry: tuple[int, dict[str, int]] | None = None
    started = ended = 0
    parked: dict[str, int] = {}
    while time.monotonic() < deadline:
        vic = monitor.memory_paused(0xD000, 0xD02E)
        pointers = monitor.memory_paused(session.pointer_base, session.pointer_base + 7)
        clock = int.from_bytes(monitor.memory_paused(0xA0, 0xA2), "big")
        exploding = vic[0x15] == THRUST_ENABLE and pointers[0] in EXPLOSION_POINTERS
        if exploding:
            if not seen:
                started = clock
                session.snapshot("explosion")
            seen.append(
                {
                    "frame": pointers[0] - EXPLOSION_POINTERS[0],
                    "quarters": [pointers[0], pointers[1], pointers[6]],
                    "multicolour": vic[0x1C],
                    "sky": [pointers[i] for i in (2, 3, 7)]
                    + [vic[2 * i + 1] for i in (2, 3, 7)],
                }
            )
        elif seen and not ended:
            ended = clock
            parked = {"outline_y": vic[1], "fill_y": vic[3], "enabled": vic[0x15]}
        if seen:
            width, _, pixels, inner = monitor.display()
            geometry = (width, inner)
            pictures.append(pixels)
            if ended and clock - ended > 12:
                break
        else:
            latch = vic[0x1F]
            latch_union |= latch
            max_y = max(max_y, vic[1])
            if latch & 0x01 and first_collision is None:
                first_collision = {"latch": latch, "sprite_y": vic[1]}
            monitor.resume()
            time.sleep(0.005)
    # Count the pictures in which a piece of scenery looks different from the first.
    changed = {}
    if geometry is not None:
        width, inner = geometry
        flag_x = vic[8] + (256 if vic[0x10] & 0x10 else 0)
        for name, x, y in (
            ("earth", 60, 60), ("module", vic[14], 55), ("flag", flag_x, vic[9]),
        ):
            left = inner["x_offset"] + x - 24
            top = inner["y_offset"] + y - 50
            areas = [
                b"".join(
                    picture[row * width + left : row * width + left + 24]
                    for row in range(top, top + 21)
                )
                for picture in pictures
            ]
            changed[name] = sum(area != areas[0] for area in areas)
    return {
        "collision_latch_union": latch_union,
        "first_collision": first_collision,
        "max_sprite_y": max_y,
        "seen": seen,
        "jiffies": ended - started,
        "parked": parked,
        "scenery_changes": changed,
    }


def check_collision_and_explosion(session: Session, report: Report) -> None:
    monitor = session.monitor
    assert monitor is not None
    observed = watch_explosion(session, session.args.explosion_timeout)
    seen = observed["seen"]
    report.facts["descent"] = {
        "collision_latch_union": f"${observed['collision_latch_union']:02X}",
        "first_collision": observed["first_collision"],
        "max_sprite_y": observed["max_sprite_y"],
        "explosion_jiffies": observed["jiffies"],
        # Line 480 ends flight on altitude alone; line 630 gates the landing
        # evaluation (and therefore the survivable outcome) on $D01F bit 0.
        "crash_path": (
            "collision-gated evaluation (line 630)"
            if observed["first_collision"]
            else "altitude limit (line 480, po>230)"
        ),
    }
    report.check(
        "crash.sprite_background_collision_latched",
        bool(observed["collision_latch_union"] & 0x01),
        f"$D01F union ${observed['collision_latch_union']:02X}, "
        f"max sprite y {observed['max_sprite_y']}",
        "bit 0 set while the lander overlaps terrain, as line 630 requires",
    )
    order = [entry["frame"] for entry in seen]
    report.check(
        "crash.explosion_frames_in_order",
        sorted(set(order)) == list(range(EXPLOSION_FRAMES)) and order == sorted(order),
        order,
        "every frame once, never going back: a late fireball would be a flash",
    )
    torn = [
        entry["quarters"]
        for entry in seen
        if [pointer - entry["quarters"][0] for pointer in entry["quarters"]]
        != [0, EXPLOSION_FRAMES, 2 * EXPLOSION_FRAMES]
        or entry["multicolour"] != 0x43
    ]
    report.check(
        "crash.explosion_quarters_change_together",
        bool(seen) and not torn,
        {"frames": len(seen), "torn": torn},
        "the quarters always show the same frame, in multicolour",
    )
    report.check(
        "crash.explosion_lasts_about_a_second",
        55 <= observed["jiffies"] <= 75,
        observed["jiffies"],
        "55 to 75 jiffies",
    )
    report.equal(
        "crash.lander_parked_after_explosion",
        observed["parked"],
        {"outline_y": 12, "fill_y": 12, "enabled": THRUST_ENABLE & ~0x43},
    )
    sky = [entry["sky"] for entry in seen]
    report.check(
        "crash.scenery_stays_on_screen",
        bool(seen)
        and all(entry == [253, 254, MODULE_SLOT, 60, 60, 55] for entry in sky)
        and len(observed["scenery_changes"]) == 3
        and not any(observed["scenery_changes"].values()),
        observed["scenery_changes"],
        "the Earth, the command module and the flag look the same in every picture",
    )

    deadline = time.monotonic() + session.args.explosion_timeout
    message_rows: list[str] = []
    cause_rows: list[str] = []
    consequence_rows: list[str] = []
    lems = None
    while time.monotonic() < deadline:
        screen = session.screen()
        monitor.resume()
        for line in screen:
            if "points" in line and line not in message_rows:
                message_rows.append(line)
            text = line.strip()
            if not text:
                continue
            if any(phrase in text for phrase in CRASH_CAUSES):
                if text not in cause_rows:
                    cause_rows.append(text)
            if any(phrase in text for phrase in CRASH_CONSEQUENCES):
                if text not in consequence_rows:
                    consequence_rows.append(text)
        for line in screen:
            match = re.search(r"(-?\d+)\s+lems", line)
            if match:
                lems = int(match.group(1))
        if message_rows and lems is not None and lems < 4:
            break
        time.sleep(0.01)
    report.facts["post_crash_message_rows"] = message_rows
    report.facts["crash_cause_rows"] = cause_rows
    report.facts["crash_consequence_rows"] = consequence_rows
    report.check(
        "crash.score_message_after_explosion",
        bool(message_rows),
        message_rows,
        "a 'points' message row",
    )
    report.check(
        "crash.post_mortem_single_message",
        bool(cause_rows) != bool(consequence_rows),
        {"cause": cause_rows, "consequence": consequence_rows},
        "exactly one post-mortem tier before the score message: either a cause "
        f"line from {CRASH_CAUSES} or one of the 13 DATA consequence lines, "
        "never both",
    )
    report.equal("crash.lems_decremented", lems, 3)
    report.equal(
        "crash.jingle_played_and_finished",
        list(monitor.memory_paused(SOUND_PLAYING, SOUND_EVENT)),
        [0, CRASH_NOTES],
    )


def collision_reference(args: argparse.Namespace, report: Report) -> None:
    """Fly the bank-0 fallback artifact so the latch check has a control run."""
    if args.reference_prg is None:
        return
    session = Session(
        args,
        prg=args.reference_prg,
        screen_base=args.reference_screen_base,
        pointer_base=args.reference_pointer_base,
        shot_prefix=f"{args.shot_prefix}-reference",
    )
    try:
        session.wait_for_screen(TITLE_NEEDLES, args.startup_timeout)
        assert session.monitor is not None
        session.monitor.inject_paused(F7)
        session.monitor.stop_on_store(0xD000)
        session.wait_for_screen(FLIGHT_NEEDLES, 20.0)
        observed = descend_to_explosion(session, args.explosion_timeout)
        session.snapshot("descent")
    finally:
        session.close()
    report.facts["collision_reference"] = {
        "artifact": str(args.reference_prg),
        "collision_latch_union": f"${observed['collision_latch_union']:02X}",
        "first_collision": observed["first_collision"],
        "max_sprite_y": observed["max_sprite_y"],
    }
    report.check(
        "reference.sprite_background_collision_latched",
        bool(observed["collision_latch_union"] & 0x01),
        f"$D01F union ${observed['collision_latch_union']:02X} on "
        f"{args.reference_prg.name}, first collision {observed['first_collision']}",
        "the same polling observes the latch on the bank-0 fallback artifact",
    )
    report.screenshots.extend(session.screenshots)


def address(value: str) -> int:
    parsed = int(value, 0)
    if not 0 <= parsed <= 0xFFFF:
        raise argparse.ArgumentTypeError("address must be between 0 and 0xffff")
    return parsed


def filler_spec(value: str) -> tuple[int, int, int]:
    parts = value.split(":")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("filler must be START:END:VALUE")
    start, end, byte = (int(part, 0) for part in parts)
    if not 0 <= start <= end <= 0xFFFF or not 0 <= byte <= 0xFF:
        raise argparse.ArgumentTypeError("filler range or value out of bounds")
    return start, end, byte


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prg", type=Path, required=True)
    parser.add_argument("--code-prg", type=Path, required=True)
    parser.add_argument("--sprite-prg", type=Path, required=True)
    parser.add_argument("--original-sprite-prg", type=Path, required=True)
    parser.add_argument(
        "--patched-sprite-prg",
        type=Path,
        help="shape-patched sprite PRG (pre-rebase) proving the relocated payload "
        "carries the refuel flag in slot 243, the command module in slot 244 and "
        "the flag's pennant field in slot 245",
    )
    parser.add_argument(
        "--rng-prg",
        type=Path,
        help="CPU-side RNG PRG expected at $7800-$7FFF",
    )
    parser.add_argument("--dials-prg", type=Path)
    parser.add_argument("--dirge-prg", type=Path)
    parser.add_argument("--eva-prg", type=Path)
    parser.add_argument("--boom-prg", type=Path)
    parser.add_argument("--explosion-prg", type=Path)
    parser.add_argument("--title-prg", type=Path)
    parser.add_argument("--title-art-prg", type=Path)
    parser.add_argument("--music-prg", type=Path)
    parser.add_argument("--song-prg", type=Path)
    parser.add_argument("--mission-prg", type=Path)
    parser.add_argument(
        "--sound-prg",
        type=Path,
        required=True,
        help="in-flight sound module PRG expected at $6D00, the code growth ceiling",
    )
    parser.add_argument(
        "--terrain-prg",
        type=Path,
        required=True,
        help="terrain module PRG expected at $7100",
    )
    parser.add_argument(
        "--title-charset",
        type=Path,
        help="optional title-only RAM character set embedded at $8800",
    )
    parser.add_argument(
        "--canonical-source",
        type=Path,
        help="bank-0 fallback source used as the byte-identity control for the "
        "shared scoring lines",
    )
    parser.add_argument(
        "--bank2-source",
        type=Path,
        required=True,
        help="promoted canonical bank-2 source under verification",
    )
    parser.add_argument("--screen-base", type=address, default=0x8400)
    parser.add_argument("--pointer-base", type=address, default=0x87F8)
    parser.add_argument("--vic-bank", type=int, choices=(0, 1, 2, 3), default=2)
    parser.add_argument("--expect-d018", type=address, default=FLIGHT_D018)
    parser.add_argument(
        "--patch-d018",
        type=address,
        help="write $D018 once at the title screen to isolate character-base "
        "dependent behaviour; the source is not modified",
    )
    parser.add_argument("--filler", type=filler_spec)
    parser.add_argument(
        "--filler-report",
        type=Path,
        help="bank2-capacity.py report describing the filler range to verify",
    )
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--shot-dir", type=Path, default=Path("build"))
    parser.add_argument("--shot-prefix", default="bank2")
    parser.add_argument("--log", type=Path, default=Path("build/bank2-verify.log"))
    parser.add_argument("--vice", default="x64sc")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--startup-timeout", type=float, default=60.0)
    parser.add_argument("--explosion-timeout", type=float, default=90.0)
    parser.add_argument("--attract-timeout", type=float, default=300.0)
    parser.add_argument(
        "--reference-prg",
        type=Path,
        help="bank-0 fallback artifact flown as a control for the collision latch",
    )
    parser.add_argument("--reference-screen-base", type=address, default=0x0400)
    parser.add_argument("--reference-pointer-base", type=address, default=0x07F8)
    args = parser.parse_args()
    if args.filler_report is not None:
        filler = json.loads(args.filler_report.read_text())["filler"]
        args.filler = (filler["start"], filler["end"], filler["value"])
    return args


def run(args: argparse.Namespace) -> int:
    report = Report()
    static_layout(args, report)
    landing_logic(args, report)

    phases = (
        ("title", check_title),
        ("flight", check_flight),
        ("sprite_data", check_sprite_data),
        ("memory_pointers", check_memory_pointers),
        ("filler", check_filler),
        ("pause", check_pause),
        ("collision_explosion", check_collision_and_explosion),
    )
    session = Session(args)
    try:
        for name, phase in phases:
            print(f"phase: {name}", file=sys.stderr, flush=True)
            try:
                phase(session, report)
            except (ConnectionError, OSError, RuntimeError, TimeoutError) as error:
                report.check(
                    f"{name}.phase_completed",
                    False,
                    f"{type(error).__name__}: {error}",
                    "phase runs to completion",
                )
                traceback.print_exc()
                break
    finally:
        session.close()
    report.screenshots.extend(session.screenshots)
    if session.exit_shot.is_file():
        report.screenshots.append(str(session.exit_shot))

    print("phase: player", file=sys.stderr, flush=True)
    try:
        check_player_landing(args, report)
        check_landing_scene(args, report)
        check_difficulty(args, report)
        check_game_over(args, report)
    except (ConnectionError, OSError, RuntimeError, TimeoutError) as error:
        report.check(
            "player.phase_completed",
            False,
            f"{type(error).__name__}: {error}",
            "phase runs to completion",
        )
        traceback.print_exc()

    print("phase: controls", file=sys.stderr, flush=True)
    try:
        check_controls(args, report)
    except (ConnectionError, OSError, RuntimeError, TimeoutError) as error:
        report.check(
            "controls.phase_completed",
            False,
            f"{type(error).__name__}: {error}",
            "phase runs to completion",
        )
        traceback.print_exc()

    print("phase: attract", file=sys.stderr, flush=True)
    try:
        check_attract(args, report)
    except (ConnectionError, OSError, RuntimeError, TimeoutError) as error:
        report.check(
            "attract.phase_completed",
            False,
            f"{type(error).__name__}: {error}",
            "phase runs to completion",
        )
        traceback.print_exc()

    print("phase: collision_reference", file=sys.stderr, flush=True)
    try:
        collision_reference(args, report)
    except (ConnectionError, OSError, RuntimeError, TimeoutError) as error:
        report.check(
            "collision_reference.phase_completed",
            False,
            f"{type(error).__name__}: {error}",
            "phase runs to completion",
        )
        traceback.print_exc()

    report.facts["screenshots"] = report.screenshots
    report.note(
        "Attract mode is entered by advancing the live title jiffy by one pass of the song, "
        "not by waiting 20 wall-clock seconds. Its verification uses normal player "
        "spawn positions and score changes across complete attempts; no physics "
        "state, collision latch, landing verdict, oracle tolerance, or fixture is "
        "patched by the harness."
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(
            {
                "artifact": str(args.prg),
                "screen_base": f"0x{args.screen_base:04x}",
                "pointer_base": f"0x{args.pointer_base:04x}",
                "facts": report.facts,
                "checks": report.checks,
                "notes": report.notes,
            },
            indent=2,
        )
        + "\n"
    )

    width = max(len(entry["check"]) for entry in report.checks)
    for entry in report.checks:
        status = "pass" if entry["passed"] else "FAIL"
        print(f"{status} {entry['check']:<{width}}  observed: {entry['observed']}")
        if not entry["passed"]:
            print(f"{'':4} {'':<{width}}  expected: {entry['expected']}")
    print(f"\nreport: {args.report}")
    for shot in report.facts["screenshots"]:
        print(f"screenshot: {shot}")
    for note in report.notes:
        print(f"\nnote: {note}")
    failures = report.failures
    if failures:
        print(
            f"\nverify-bank2: {len(failures)} of {len(report.checks)} checks failed",
            file=sys.stderr,
        )
        return 1
    print(f"\nverify-bank2: {len(report.checks)} checks passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(run(parse_args()))
    except (ConnectionError, OSError, RuntimeError, TimeoutError) as error:
        print(f"verify-bank2: {error}", file=sys.stderr)
        raise SystemExit(1)
