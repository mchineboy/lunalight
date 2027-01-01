#!/usr/bin/env python3
"""Fly the missions in VICE: land, lift off, dock, fail, and reach the ending.

The game is compiled once more with one change: a player's game begins at the level in
$7713, so that the later missions can be reached quickly. Everything else is the real
program and the real modules. A small autopilot works the joystick.
"""

from __future__ import annotations

import argparse
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from vice_monitor import ViceMonitor

TOOLS = Path(__file__).resolve().parent
START_LEVEL = 0x7713
SCREEN, COLOURS, POINTERS = 0x8400, 0xD800, 0x87F8
JIFFY = 0xA2
DIALS = 0x6506
LEVEL, PAD_HEIGHTS, PAD_COLUMNS = 0x7103, 0x7106, 0x710B
ROOF = 0x7582
TARGET = 0x940D
BURNED = 0x6871  # extra fuel, which BASIC takes off in every pass
DUST = 251
TRUSS = (229, 230, 231)
UPRIGHT, RIGHT, LEFT = 187, 188, 194
LAMPS = [0xD800 + 14 * 40 + column for column in (3, 10, 16, 22, 31, 36)]
HOOK = "mx=160:lv=1:"


def build(args: argparse.Namespace) -> Path:
    """Compile the game with the start-level hook and embed the current modules."""
    folder = args.build / "missions"
    folder.mkdir(parents=True, exist_ok=True)
    source = args.source.read_text()
    if source.count(HOOK) != 1:
        raise SystemExit(f"fly-missions: {HOOK!r} must occur once in {args.source}")
    hooked = f"{HOOK}ifam=.thenlv=peek({START_LEVEL}):df=6*lv-6\n   61 "
    (folder / "missions.bas").write_text(source.replace(HOOK, hooked))
    run = lambda *command: subprocess.run(
        [str(part) for part in command], check=True, stdout=subprocess.DEVNULL
    )
    run("petcat", "-w2", "-o", folder / "missions.prg", "--", folder / "missions.bas")
    run(
        sys.executable, TOOLS / "blitz-compile.py", "--compiler-disk", args.compiler_disk,
        "--source", folder / "missions.prg", "--build", folder,
        "--output", folder / "missions-blitz.prg", "--vice", args.vice, "--c1541", args.c1541,
    )
    full = folder / "missions-full.prg"
    run(sys.executable, TOOLS / "embed-sprites.py", folder / "missions-blitz.prg", *args.modules, full)
    return full


class Flight:
    def __init__(self, args: argparse.Namespace, prg: Path, level: int, seed: int) -> None:
        image = bytearray(prg.read_bytes())
        image[2 + START_LEVEL - 0x0801] = level
        self.prg = prg.with_name(f"missions-{level}.prg")
        self.prg.write_bytes(image)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.process = subprocess.Popen(
            [args.vice, "-default", "-warp", "-seed", str(seed), "-sounddev", "dummy",
             "-autostartprgmode", "1", "-binarymonitor", "-binarymonitoraddress",
             f"ip4://127.0.0.1:{port}", "-controlport2device", "37", "-autostart", str(self.prg)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.end = time.monotonic() + args.timeout
        try:
            self.monitor = ViceMonitor("127.0.0.1", port, 30)
            while "to start" not in "".join(self.rows()):
                self.frames(5)
            self.stick()
            self.monitor.inject_paused(b"\x88")  # F7
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self.process.terminate()
        self.process.wait()

    def read(self, first: int, last: int | None = None) -> bytes:
        return self.monitor.memory_paused(first, last or first)

    def frames(self, count: int = 1) -> None:
        for _ in range(count):
            if time.monotonic() > self.end:
                raise TimeoutError("the flight took too long")
            self.monitor.stop_on_store(JIFFY)

    def rows(self) -> list[str]:
        codes = self.read(SCREEN, SCREEN + 999)
        text = "".join(
            chr((code & 127) + 96) if 0 < (code & 127) < 27
            else chr(code & 127) if 32 <= (code & 127) < 64 else "."
            for code in codes
        )
        return [text[row : row + 40] for row in range(0, 1000, 40)]

    def stick(self, turn: int = 0, fire: bool = False) -> None:
        self.monitor.set_joyport(1, 0x1F & ~turn & ~(16 if fire else 0))

    def control_key(self, held: bool) -> None:
        """Hold the Control key, which burns the engine: pull its line of the keyboard low."""
        self.frames()
        self.monitor.set_memory(0xDC01, b"\0")
        self.monitor.set_memory(0xDC03, b"\x04" if held else b"\0")
        if not held:
            self.frames(3)
            self.monitor.set_memory(0xC6, b"\0")  # forget the other keys on that line

    def status(self) -> dict[str, int]:
        dials, vic = self.read(DIALS, DIALS + 3), self.read(0xD000, 0xD015)
        pointers = self.read(POINTERS, POINTERS + 6)
        return {
            "fall": dials[0] - 128, "drift": dials[1] - 128, "fuel": dials[2] + 256 * dials[3],
            "x": vic[0] + 256 * (vic[16] & 1), "y": vic[1], "module": vic[14],
            "sprites": vic[21], "shape": pointers[0], "dust": pointers[6] == DUST,
        }

    def bar(self) -> dict[str, int]:
        match = re.search(r"lv\s*(\d+)\s*score\s*(\d+)\s*(\d+)\s*lems", self.rows()[24])
        return dict(zip(("level", "score", "landers"), map(int, match.groups()))) if match else {}

    def until_flight(self) -> dict[str, Any]:
        """Wait for the next lander to fall. Collect what the game says on the way."""
        seen: dict[str, Any] = {"said": [], "card": None}
        while True:
            self.frames()
            rows, now = self.rows(), self.status()
            message = rows[8].strip()
            if re.search(r"mission [1-6] of 6", rows[6]):
                if rows[18].strip() or "three times" in rows[16]:
                    seen["card"] = [row.strip() for row in rows if row.strip()]
                    self.stick(fire=True)
                continue
            if seen["card"]:
                self.stick()
            if message:
                if seen["said"] and message.startswith(seen["said"][-1]):
                    seen["said"].pop()
                seen["said"].append(message)
            if "fire to lift off" in message or "the moon is lit" in rows[20]:
                return seen
            if (
                not message and now["sprites"] in (191, 255) and 28 < now["y"] < 60
                and "vel" in "".join(rows[:8]) and self.bar()
            ):
                self.monitor.stop_on_store(DIALS + 2)  # the reading of the last round stays till now
                return seen | self.bar() | {"fuel": self.status()["fuel"]}

    def steer(
        self, now: dict[str, int], x: int, limit: int, share: float, near: int = 1
    ) -> tuple[int, int, int]:
        ahead = x - now["x"]
        wanted = 0
        if abs(ahead) > near:
            wanted = max(-limit, min(limit, int(ahead / share) or (1 if ahead > 0 else -1)))
        change = wanted - now["drift"] if limit else 0
        shape = RIGHT if change > 0 else LEFT if change < 0 else UPRIGHT
        turn = 0
        if now["shape"] != shape:
            right = (now["shape"], shape) in ((187, 188), (194, 187), (194, 188), (193, 194))
            turn = 8 if right else 4
        return turn, change, shape

    def drain(self, keep: int) -> None:
        """Burn fuel until only this much is left, by way of the later levels' extra use."""
        self.monitor.set_memory(BURNED, bytes((max(0, min(255, self.status()["fuel"] - keep)),)))

    def land(self, wrong_pad: bool = False, dry: bool = False) -> dict[str, Any]:
        """Come down on the marked pad, or on any easy one; or on an unmarked one.

        With `dry`, the last fuel goes in the moment of the landing.
        """
        heights = self.read(PAD_HEIGHTS, PAD_HEIGHTS + 4)
        columns = self.read(PAD_COLUMNS, PAD_COLUMNS + 4)
        target, roof = self.read(TARGET)[0], self.read(ROOF)[0]
        codes = self.read(SCREEN, SCREEN + 999)
        start_x = self.status()["x"]
        open_pads = [
            pad for pad, height in enumerate(heights)
            if height and not (roof and height < 5) and not (wrong_pad and pad == target - 1)
        ]
        pad = min(open_pads, key=lambda pad: abs(24 + 8 * columns[pad] - start_x))
        if target and not wrong_pad:
            pad = target - 1
        x, y = 24 + 8 * columns[pad], 242 - 8 * heights[pad]
        cave = bool(roof and heights[pad] < 5)
        beside, under = x + 4, 0
        if cave:
            edge = codes[roof * 40 : roof * 40 + 40]
            tip = next(column for column in range(40) if edge[column] in (253, 254))
            side = 1 if edge[tip] == 254 else -1
            floor = codes[(roof + 2) * 40 : (roof + 2) * 40 + 40]
            far = columns[pad] + 4 if side > 0 else columns[pad] - 1
            while 0 <= far < 40 and floor[far] == 32:
                far += side
            low, high = (tip + 1, far) if side > 0 else (far + 1, tip)
            beside = max(25, 24 + (8 * (low + high) - 24) // 2)
            under = 50 + 8 * (roof + 1)
        place = {"pad": pad + 1, "target": target, "x": x, "y": y, "cave": cave,
                 "beside": beside, "under": under, "level": self.read(LEVEL)[0]}
        passes = now_y = 0
        while True:
            if y - now_y < 9 and passes > 30:
                self.monitor.stop_on_store(0xD001, 0xD00D)
            else:
                self.monitor.stop_on_store(DIALS + 2)
                passes += 1
            if time.monotonic() > self.end:
                raise TimeoutError("the lander never came down")
            now = self.status()
            now_y = now["y"]
            if dry and not now["dust"] and y - now_y < 30:
                self.drain(120)
                if now_y >= y:  # the feet are a pixel above the pad
                    self.monitor.set_memory(BURNED, b"\xff")
            if now["dust"]:
                self.stick()
                return place | {"landed": True, "fuel": now["fuel"]}
            if 128 <= now["shape"] < 140 or (passes > 30 and now_y <= 28):
                self.stick()
                return place | {"landed": False}
            inside = cave and now_y > under - 4
            goal = x + 4 if inside else beside
            limit, share = (3, 3) if inside or now_y > 110 else (12, 5)
            if y - now_y < 6 and abs(now["drift"]) < 2:
                goal, limit = now["x"], 0  # stay upright for the touch
            turn, change, shape = self.steer(now, goal, limit, share, 4 if y - now_y < 16 else 1)
            fall = 4 - dry if y - now_y < 45 else 14
            if abs(goal - now["x"]) > 3 and not inside and now_y >= 70:
                fall = 3 if now_y < 95 else -3
            thrust = now["fall"] >= fall or (change and now["shape"] == shape and now["fall"] > -3)
            self.stick(turn, bool(thrust))

    def until_landed(
        self, wrong_pad: bool = False, lift_off: bool = False
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Land, with up to three landers. Return how each of their flights began, and the place."""
        begun = []
        for _ in range(3):  # the autopilot may lose a lander
            begun.append(self.until_flight())
            place = self.land(wrong_pad)
            if place["landed"]:
                while lift_off and "fire to lift off" not in self.rows()[8]:
                    self.frames()
                return begun, place
        raise RuntimeError(f"the autopilot lost three landers: {place}")

    def climb(self, place: dict[str, Any], drop: bool = False) -> bool:
        """Lift off and dock. With `drop`, cut the engine and lose the fuel, to crash."""
        self.stick(fire=True)
        for count in range(6000):
            self.frames()
            now = self.status()
            if 128 <= now["shape"] < 140:
                self.stick()
                return False
            if count > 60 and now["y"] == 69 and now["x"] == now["module"]:
                self.stick()
                return True
            if drop and now["y"] < place["y"] - 30:
                drop = False
                self.stick()
                while not 128 <= self.status()["shape"] < 140:
                    self.monitor.set_memory(BURNED, b"\xff")  # and out of fuel as well
                    self.frames()
                return False
            inside = place["cave"] and now["y"] > place["under"] - 26 and abs(now["x"] - place["beside"]) > 6
            if inside or now["y"] > (125 if place["cave"] else place["y"] - 20):
                goal, limit, share = place["beside"], 2 + inside, 4
            else:
                goal = now["module"]
                limit, share = (8, 6) if now["y"] > 95 else (2, 4)
            turn, change, shape = self.steer(now, goal, limit, share)
            away = abs(now["x"] - now["module"])
            if inside:
                fall = 0 if now["y"] <= place["y"] - 6 else -3
            elif now["y"] > 86:
                fall = -int(max(3, min(22, (12 * (now["y"] - 80)) ** 0.5 * 0.8)))
                if away >= 60 and now["y"] <= 110:
                    fall = 0
            elif away > 5 or abs(now["drift"]) > 1:
                fall = 0 if now["y"] < 82 else 1
            else:
                fall = -3
            self.stick(turn, now["fall"] > fall or bool(
                change and now["shape"] == shape and now["fall"] > fall - 3
            ))
        raise TimeoutError(f"the lander never docked: {place} {now}")


    def hop(self, place: dict[str, Any]) -> bool:
        """Leave the pad by a pixel or two and come down again. True if the game allows it."""
        before = self.status()["x"]
        self.stick(fire=True)
        while "fire to lift off" in self.rows()[8]:
            self.frames()
        self.frames(20)
        self.stick()
        for _ in range(600):
            self.frames()
            if 128 <= self.status()["shape"] < 140:
                return False
            if "fire to lift off" in self.rows()[8]:
                return self.status()["x"] == before
        return False


Checks = list[tuple[str, bool, Any]]


def supply_run(flight: Flight) -> Checks:
    """Level 3 into mission 2: a new card, then the wrong pad, then the right one."""
    flight.until_landed()
    (begun, *_), wrong = flight.until_landed(wrong_pad=True)
    (again, *_), right = flight.until_landed()
    done = flight.until_flight()
    return [
        ("card_when_a_mission_begins", "supply run" in (begun["card"] or [])
         and begun.get("level") == 4, begun),
        ("mission_fills_the_tank", begun["fuel"] >= 995, begun["fuel"]),
        ("wrong_pad_repeats_the_level", again.get("level") == 4 and again["card"] is None
         and any("not the right pad" in text for text in again["said"]),
         {"flight": wrong, "then": again}),
        ("right_pad_moves_on", right["pad"] == right["target"] and done.get("level") == 5,
         {"flight": right, "then": done}),
    ]


def supply_mission(flight: Flight) -> Checks:
    """Levels 4-6 on one tank. Landing in the centre of a pad must pay in fuel."""
    start, tanks, paid = flight.until_flight(), [], []
    for level in (4, 5, 6):
        place = flight.land()
        after = flight.until_flight()
        tanks.append((place.get("fuel"), after["fuel"]))
        if level < 6 and any("fuel bonus" in text for text in after["said"]):
            paid.append(after["fuel"] - place["fuel"])
    return [
        ("centre_landing_pays_in_fuel", bool(paid) and all(146 <= extra <= 150 for extra in paid),
         {"tanks": tanks, "paid": paid}),
        ("supply_run_fits_one_tank", after.get("level") == 7 and after["landers"] == start["landers"],
         {"start": start, "tanks": tanks, "then": after}),
    ]


def night(flight: Flight) -> Checks:
    """Level 9 by night: the ground is dark until the beacon is lit."""
    flight.until_flight()
    shades = lambda: {
        colour & 15
        for code, colour in zip(flight.read(SCREEN + 360, SCREEN + 959), flight.read(COLOURS + 360, COLOURS + 959))
        if code >= 192 and code not in TRUSS  # the pads stay lit
    }
    dark = shades()
    landed = flight.land()["landed"] or bool(flight.until_landed())
    light: set[int] = set()
    while not any("beacon lit" in row for row in flight.rows()):
        flight.frames()
    light = shades()
    after = flight.until_flight()
    return [
        ("night_shows_only_an_outline", dark == {0, 11}, sorted(dark)),
        ("beacon_brings_daylight", landed and 0 not in light and {1, 12, 15} <= light, sorted(light)),
        ("rescue_follows_the_night", after.get("level") == 10 and "stranded" in (after["card"] or []), after),
    ]


def rescue(flight: Flight) -> Checks:
    """Level 12: crash once on the way up, then dock."""
    (*_, first), place = flight.until_landed(lift_off=True)
    hopped = flight.hop(place)
    fell = not flight.climb(place, drop=True)
    (again, *_), place = flight.until_landed(lift_off=True)
    docked = flight.climb(place)
    after = flight.until_flight()
    return [
        ("soft_fall_back_onto_the_pad", hopped, place),
        ("crash_on_the_way_up_costs_a_lander", fell and again.get("level") == 12
         and again["landers"] == first["landers"] - 1 and again["fuel"] >= 995, {"first": first, "again": again}),
        ("docking_rescues_the_crew", docked and after.get("level") == 13
         and "deep rescue" in (after["card"] or []) and after["fuel"] >= 995
         and any("docked" in text for text in after["said"]), after),
    ]


def last_drop(flight: Flight) -> Checks:
    """Level 16: landing with an empty tank must not end the game, because the tank is filled."""
    flight.until_flight()
    place = flight.land(dry=True)
    after = flight.until_flight()
    return [("empty_landing_is_refuelled", place["landed"] and after.get("level") == 17
             and after["fuel"] >= 995, {"flight": place, "then": after})]


def empty_rescue(flight: Flight) -> Checks:
    """Level 10: land on the last drop. The crew's spare fuel must still allow the lift-off.

    Control, held from the landing on, must not start it.
    """
    flight.until_flight()
    place = flight.land(dry=True)
    flight.control_key(True)
    while "spare fuel" not in flight.rows()[8]:
        flight.frames()
    while flight.rows()[8].strip():
        flight.frames()
    waits, seen = True, 0
    for _ in range(120):
        flight.frames()
        waits &= not flight.rows()[8].strip()
        seen += flight.read(653)[0] == 4  # 0 for a moment in each scan of the keyboard
    flight.control_key(False)
    ready = flight.until_flight()
    flight.stick(fire=True)
    while "fire to lift off" in flight.rows()[8]:
        flight.frames()
    flight.frames(20)
    fuel = flight.status()["fuel"]
    return [("crew_bring_spare_fuel", place["landed"] and 480 <= fuel <= 500,
             {"flight": place, "then": ready, "fuel": fuel}),
            ("lift_off_waits_for_the_keyboard_too", waits and seen > 60
             and "fire to lift off" in ready["said"][-1],
             {"waits": waits, "frames_with_the_key": seen, "then": ready})]


def held_fire(flight: Flight) -> Checks:
    """Level 1: fire held from before the card must not close it."""
    flight.stick(fire=True)
    while "three times" not in flight.rows()[16]:
        flight.frames()
    flight.frames(120)
    held = "three times" in flight.rows()[16]
    flight.stick()
    flight.frames(20)
    flight.stick(fire=True)
    flight.frames(40)
    flight.stick()
    return [("card_waits_for_fire_to_be_let_go", held and "three times" not in flight.rows()[16],
             {"held": held, "rows": flight.rows()[14:18]})]


def last_mission(flight: Flight) -> Checks:
    """Level 15 out of a cavern, or level 18 to the ending."""
    docked = False
    for _ in range(3):
        _, place = flight.until_landed(lift_off=True)
        docked = flight.climb(place)
        if docked:
            break
    ending = flight.until_flight()
    rows = flight.rows()
    while "fly on" not in rows[22]:
        flight.frames()
        rows = flight.rows()
    flight.frames(600)
    lit = [flight.read(address)[0] & 15 for address in LAMPS]
    flight.stick(fire=True)
    flight.frames(30)
    flight.stick()
    after = flight.until_flight()
    return [
        ("cavern_rescue_can_be_flown", docked and place["cave"], place),
        ("the_ending_plays", "come home" in rows[20] and "crew safe 6" in rows[21],
         {"rows": rows[20:23], "said": ending["said"][-1:]}),
        ("six_beacons_are_lit", lit == [7] * 6, lit),
        ("the_game_flies_on", after.get("level") == 19 and after["card"] is None
         and flight.read(TARGET)[0] == 0, after),
    ]


FLIGHTS = ((3, 4, supply_run), (9, 2, night), (12, 1, rescue), (18, 3, last_mission),
           (4, 2, supply_mission), (16, 1, last_drop), (10, 1, empty_rescue), (1, 1, held_fire))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", type=Path, nargs="+", help="module PRGs in embed order")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--compiler-disk", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--vice", default="x64sc")
    parser.add_argument("--c1541", default="c1541")
    parser.add_argument("--timeout", type=float, default=180.0, help="seconds for each flight")
    args = parser.parse_args()
    prg = build(args)

    def fly(plan: tuple[int, int, Any]) -> Checks:
        level, seed, script = plan
        flight = Flight(args, prg, level, seed)
        try:
            return script(flight)
        except (AssertionError, ConnectionError, KeyError, OSError, RuntimeError, StopIteration,
                TimeoutError) as error:
            return [(script.__name__, False, f"{type(error).__name__}: {error}")]
        finally:
            flight.close()

    failed = total = 0
    with ThreadPoolExecutor(2) as pool:
        for checks in pool.map(fly, FLIGHTS):
            for name, passed, observed in checks:
                total += 1
                failed += not passed
                print(f"{'ok  ' if passed else 'FAIL'} missions.{name}" + ("" if passed else f" {observed}"))
    print(f"fly-missions: {total} checks, {failed} failed")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
