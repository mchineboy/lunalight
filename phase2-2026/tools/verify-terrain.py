#!/usr/bin/env python3
"""Run the terrain module on random grounds and compare with the reference model.

The module runs in a small 6502 interpreter that knows only the instructions it
uses, so thousands of grounds take seconds and need no emulator. The interpreter
also refuses writes outside the module's own data, the display and its two
zero-page pointers.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

import terrain_model

SCREEN, COLOURS, RANDOM, LOOKUP = 0x8400, 0xD800, 0x7C00, 0x8F40
LEVEL, USED, PAD_HEIGHTS, PAD_COLUMNS, HEIGHTS = 3, 4, 6, 11, 16
CAVERN, ROOF, SCRATCH = 0x7A20, 0x7582, 0x7600

# opcode: (operation, addressing mode, cycles without page-crossing penalties)
OPCODES = {
    0xA9: ("lda", "imm", 2), 0xAD: ("lda", "abs", 4), 0xBD: ("lda", "abx", 4),
    0xB9: ("lda", "aby", 4), 0xA5: ("lda", "zp", 3), 0xB1: ("lda", "iny", 5),
    0xA2: ("ldx", "imm", 2), 0xAE: ("ldx", "abs", 4), 0xBE: ("ldx", "aby", 4),
    0xA0: ("ldy", "imm", 2), 0xAC: ("ldy", "abs", 4), 0xBC: ("ldy", "abx", 4),
    0x8D: ("sta", "abs", 4), 0x9D: ("sta", "abx", 5), 0x85: ("sta", "zp", 3),
    0x91: ("sta", "iny", 6), 0x8E: ("stx", "abs", 4), 0x8C: ("sty", "abs", 4),
    0x69: ("adc", "imm", 2), 0x6D: ("adc", "abs", 4), 0xE9: ("sbc", "imm", 2),
    0xED: ("sbc", "abs", 4), 0xFD: ("sbc", "abx", 4), 0xF9: ("sbc", "aby", 4), 0xC9: ("cmp", "imm", 2),
    0xCD: ("cmp", "abs", 4), 0xDD: ("cmp", "abx", 4), 0xE0: ("cpx", "imm", 2),
    0xC0: ("cpy", "imm", 2), 0x29: ("and", "imm", 2), 0x0D: ("ora", "abs", 4),
    0x0A: ("asl", "acc", 2), 0x4A: ("lsr", "acc", 2), 0x4E: ("lsr", "abs", 6),
    0x6A: ("ror", "acc", 2), 0xEE: ("inc", "abs", 6), 0xFE: ("inc", "abx", 7),
    0xE6: ("inc", "zp", 5), 0xCE: ("dec", "abs", 6), 0xDE: ("dec", "abx", 7),
    0xAA: ("tax", "", 2), 0xA8: ("tay", "", 2), 0x8A: ("txa", "", 2),
    0x98: ("tya", "", 2), 0xE8: ("inx", "", 2), 0xC8: ("iny", "", 2),
    0xCA: ("dex", "", 2), 0x88: ("dey", "", 2), 0x18: ("clc", "", 2),
    0x38: ("sec", "", 2), 0xD0: ("bne", "rel", 2), 0xF0: ("beq", "rel", 2),
    0x90: ("bcc", "rel", 2), 0xB0: ("bcs", "rel", 2), 0x10: ("bpl", "rel", 2),
    0x30: ("bmi", "rel", 2), 0x4C: ("jmp", "abs", 3), 0x20: ("jsr", "abs", 6),
    0x60: ("rts", "", 6), 0x49: ("eor", "imm", 2), 0x4D: ("eor", "abs", 4),
}


class Machine:
    def __init__(self, program: bytes, base: int) -> None:
        self.memory = bytearray(0x10000)
        self.memory[base : base + len(program)] = program
        self.module = range(base, base + len(program))
        self.cycles = 0

    def store(self, address: int, value: int) -> None:
        if not (
            address in self.module
            or 0xFB <= address <= 0xFE
            or SCREEN <= address < SCREEN + 1000
            or COLOURS <= address < COLOURS + 1000
            or SCRATCH <= address < SCRATCH + 10
        ):
            raise RuntimeError(f"stray write to ${address:04X}")
        self.memory[address] = value

    def call(self, address: int, limit: int = 2_000_000) -> None:
        memory = self.memory
        a = x = y = 0
        carry = zero = negative = 0
        stack: list[int] = []
        pc = address
        self.cycles = 0
        while self.cycles < limit:
            if memory[pc] not in OPCODES:
                raise RuntimeError(f"unexpected opcode ${memory[pc]:02X} at ${pc:04X}")
            name, mode, cycles = OPCODES[memory[pc]]
            self.cycles += cycles
            word = memory[pc + 1] | memory[(pc + 2) & 0xFFFF] << 8
            target = 0
            if mode in ("imm", "zp", "rel", "iny"):
                target = pc + 1 if mode in ("imm", "rel") else memory[pc + 1]
                if mode == "iny":
                    target = (memory[target] | memory[target + 1] << 8) + y
                pc += 2
            elif mode in ("abs", "abx", "aby"):
                target = word + {"abs": 0, "abx": x, "aby": y}[mode]
                pc += 3
            else:
                pc += 1
            result = None
            if name == "lda":
                a = result = memory[target]
            elif name == "ldx":
                x = result = memory[target]
            elif name == "ldy":
                y = result = memory[target]
            elif name in ("sta", "stx", "sty"):
                self.store(target, {"sta": a, "stx": x, "sty": y}[name])
            elif name in ("adc", "sbc"):
                operand = memory[target] ^ (0xFF if name == "sbc" else 0)
                total = a + operand + carry
                carry = total >> 8
                a = result = total & 0xFF
            elif name in ("cmp", "cpx", "cpy"):
                left = {"cmp": a, "cpx": x, "cpy": y}[name]
                carry = int(left >= memory[target])
                result = (left - memory[target]) & 0xFF
            elif name == "and":
                a = result = a & memory[target]
            elif name == "eor":
                a = result = a ^ memory[target]
            elif name == "ora":
                a = result = a | memory[target]
            elif name in ("asl", "lsr", "ror"):
                old = a if mode == "acc" else memory[target]
                if name == "asl":
                    carry, result = old >> 7, old << 1 & 0xFF
                elif name == "lsr":
                    carry, result = old & 1, old >> 1
                else:
                    carry, result = old & 1, old >> 1 | carry << 7
                if mode == "acc":
                    a = result
                else:
                    self.store(target, result)
            elif name in ("inc", "dec"):
                result = memory[target] + (1 if name == "inc" else -1) & 0xFF
                self.store(target, result)
            elif name in ("tax", "tay", "txa", "tya", "inx", "iny", "dex", "dey"):
                if name in ("tax", "inx", "dex"):
                    x = result = {"tax": a, "inx": x + 1, "dex": x - 1}[name] & 0xFF
                elif name in ("tay", "iny", "dey"):
                    y = result = {"tay": a, "iny": y + 1, "dey": y - 1}[name] & 0xFF
                else:
                    a = result = x if name == "txa" else y
            elif name in ("clc", "sec"):
                carry = int(name == "sec")
            elif mode == "rel":
                taken = {
                    "bne": not zero, "beq": zero, "bcc": not carry,
                    "bcs": carry, "bpl": not negative, "bmi": negative,
                }[name]
                if taken:
                    offset = memory[target]
                    pc += offset - 256 if offset > 127 else offset
                    self.cycles += 1
            elif name == "jmp":
                pc = target
            elif name == "jsr":
                stack.append(pc)
                pc = target
            elif name == "rts":
                if not stack:
                    return
                pc = stack.pop()
            if result is not None:
                zero, negative = int(result == 0), result >> 7
        raise RuntimeError("the module did not return")


def compare(machine: Machine, base: int, expected: terrain_model.Terrain) -> list[str]:
    """Describe every way one generated level departs from the model."""
    memory = machine.memory
    wrong = []
    cells = {**expected.stars, **expected.cells}
    for cell in range(1000):
        seen = (memory[SCREEN + cell], memory[COLOURS + cell])
        wanted = cells.get(cell, (32, 14))
        if seen != wanted:
            wrong.append(f"row {cell // 40} column {cell % 40}: {seen}, wanted {wanted}")
    for name, offset, wanted in (
        ("heights", HEIGHTS, expected.heights),
        ("pad heights", PAD_HEIGHTS, [height for height, _ in expected.pads]),
        ("pad columns", PAD_COLUMNS, [column for _, column in expected.pads]),
        ("bytes used", USED, list(expected.used.to_bytes(2, "little"))),
        ("roof", ROOF - base, [expected.roof]),
    ):
        seen = list(memory[base + offset : base + offset + len(wanted)])
        if seen != list(wanted):
            wrong.append(f"{name}: {seen}, wanted {list(wanted)}")
    return wrong


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terrain-prg", type=Path, required=True)
    parser.add_argument("--cavern-prg", type=Path, required=True)
    parser.add_argument("--title-charset", type=Path, required=True)
    parser.add_argument("--cases", type=int, default=600)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    data = args.terrain_prg.read_bytes()
    base = int.from_bytes(data[:2], "little")
    lookup = terrain_model.load_lookup(args.title_charset)
    machine = Machine(data[2:], base)
    caverns = args.cavern_prg.read_bytes()  # the random numbers, with the cavern behind
    start = int.from_bytes(caverns[:2], "little")
    machine.memory[start : start + len(caverns) - 2] = caverns[2:]
    machine.memory[LOOKUP : LOOKUP + 64] = lookup
    source = random.Random(args.seed)
    slowest = most_used = roofed = 0
    # All-equal tables reach extremes that random bytes almost never do.
    flat = [(bytes([value]) * 1024, lv) for value in range(256) for lv in (1, 5, 20)]
    count = 0
    for number in range(len(flat) + args.cases):
        if number < len(flat):
            table, level = flat[number]
        else:
            table, level = source.randbytes(1024), 1 + number % 24
        machine.memory[RANDOM : RANDOM + 1024] = table
        machine.memory[SCREEN : SCREEN + 1000] = b"\x20" * 1000
        machine.memory[COLOURS : COLOURS + 1000] = b"\x0e" * 1000
        machine.memory[base + LEVEL] = level
        machine.call(base)
        cycles = machine.cycles
        machine.call(CAVERN)
        expected = terrain_model.generate(table, level, lookup)
        wrong = compare(machine, base, expected)
        if wrong:
            print(f"verify-terrain: case {number}, level {level}: {len(wrong)} differences")
            print("\n".join(f"  {line}" for line in wrong[:12]))
            return 1
        slowest = max(slowest, cycles + machine.cycles)
        most_used = max(most_used, expected.used)
        count += 1
        roofed += expected.roof > 0
    print(
        f"verify-terrain: {count} levels, {roofed} with a cavern, identical to the model; slowest "
        f"{slowest} cycles, at most {most_used} random bytes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
