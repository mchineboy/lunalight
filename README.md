# lunalight

Commodore 64 lunar lander by Steven Hardison and Tyler Hardison
([MIT License](LICENSE)).

**[Download the latest release](https://github.com/mchineboy/lunalight/releases/latest)** · No build required

- **VICE:** [Download the ready-to-play PRG](https://github.com/mchineboy/lunalight/releases/latest/download/lunalight-blitz-full.prg), autostart it in VICE and press **F7** to begin.
- **Disk image:** [Download the D64](https://github.com/mchineboy/lunalight/releases/latest/download/lunalight-blitz.d64), mount it as drive 8, type `LOAD"*",8,1`, then `RUN`. Press **F7** at the title screen.

**Watch on YouTube**

- [How Lunalight evolved from 1985 to 2026](https://youtu.be/fSv5jpQ2jqM) (2:14) compares the original game with the updated version and shows all three landing outcomes.
- [Lunalight Flight School](https://youtu.be/MYLfIdBQM_I) (2:21) shows how to make a steady descent, brake late to save fuel, and cross a ridge to reach another pad.

![Lunalight title screen and attract-mode landing](docs/lunalight-gameplay.gif)

Canonical playable path: **`src/lunalight.bas`** compiled with the original
**Blitz!** disk [`tools/BLITZ.d64`](tools/BLITZ.d64), producing
[`build/lunalight-blitz-full.prg`](build/lunalight-blitz-full.prg). Physics remain
the original float equations from [`current/luna081426`](current/luna081426)
(`luna2`): unchanged gravity, thrust, drift and landing thresholds.

The canonical package is the **VIC-bank-2 build**. Relocating the screen, sprite
pointers and sprite shapes out of VIC bank 0 freed the `$2E7C` sprite region for
code, which is what made the previously omitted feature layers fit. It carries a
three-voice title soundtrack, the TOD-entropy RNG, procedural terrain with
generated landing pads, the refuel-pad flag sprite, joystick port 2 with keyboard
fallback, the crash post-mortem text, and attract mode.

A runnable fallback remains: **`archived/lunalight-bank0.bas`** is the exact
pre-promotion bank-0 source, built by `make blitz-bank0`. It is outside `src/`
so that directory contains only the current canonical source and its active
assembly helpers.

Layer evidence and measured results:
[`docs/feature-layering.md`](docs/feature-layering.md).
Section map of the canonical BASIC source:
[`docs/lunalight-bas.md`](docs/lunalight-bas.md).

## Lineage

| File | Role |
| ---- | ---- |
| [`src/lunalight.bas`](src/lunalight.bas) | **Canonical** promoted bank-2 feature build (formerly `src/lunalight-bank2.bas`, now folded in so only one canonical source exists) |
| [`src/sound.s`](src/sound.s) | Level-up and crash jingles, the explosion and the quiet flight ambience, at `$6D00-$70FB`; canonical package only |
| [`src/terrain.s`](src/terrain.s) | Terrain generator and painter at `$7100-$7577`: draws a level in about 0.07 seconds; canonical package only |
| [`src/cavern.s`](src/cavern.s) | Cavern over the refuelling pad from level 6, at `$7A20-$7BE3`, and the low-fuel alarm, at `$7580-$75E7`; canonical package only |
| [`src/dials.s`](src/dials.s) | Dashboard: fall-speed, fuel and drift dials with their numbers, at `$6500-$686E`; canonical package only |
| [`src/fuel.s`](src/fuel.s) | Extra fuel burn of the later levels, at `$6870-$68F7`; canonical package only |
| [`src/music.s`](src/music.s) | Three-voice IRQ title theme: player at `$6900-$6C3C`, song at `$9000-$9354`; canonical package only |
| [`src/title.s`](src/title.s) | Title screen: unpacker, fade, split screen and animation at `$8000-$83FF`, picture data at `$C080-$CFDA`; canonical package only |
| [`src/dirge.s`](src/dirge.s) | Game-over funeral march at `$6200-$64D0`; canonical package only |
| [`src/boom.s`](src/boom.s) | Crash explosion: picture and flying pieces, at `$5F00-$61BA`; canonical package only |
| [`src/eva.s`](src/eva.s) | Scene after a landing: astronaut, flag and stuck lander, at `$5800-$5EF3` and `$7718-$77FF`; canonical package only |
| [`archived/music-bank0.s`](archived/music-bank0.s) | The earlier title tune, linked at `$4200` for the bank-0 fallback, whose BASIC is frozen |
| [`src/rng.s`](src/rng.s) | TOD-entropy collector and PRNG table at `$7800-$7FFF`; **used** by the canonical package for terrain generation |
| [`archived/luna081426.bas`](archived/luna081426.bas) | Exact detokenized `luna2` baseline; `make verify-baseline` retokenizes to byte-identical [`current/luna081426`](current/luna081426) |
| [`archived/lunalight-bank0.bas`](archived/lunalight-bank0.bas) | **Archived fallback/control**: exact pre-promotion bank-0 source (baseline plus correctness fixes and IRQ music) |
| [`tools/BLITZ.d64`](tools/BLITZ.d64) | **Required tracked input**: original C64 Blitz! compiler disk (`blitz compiler`). Do not modify |
| [`current/luna081426`](current/luna081426) | Baseline tokenized PRG — source-of-truth for the baseline round-trip |
| [`current/luna081426-old`](current/luna081426-old) | Earlier `LUNAON4A` tokenized PRG (historical) |
| [`sprites/lsprite.prg`](sprites/lsprite.prg) / [`current/lsprite`](current/lsprite) | Original sprite shapes at `$2E7C`; unmodified |
| [`historical/lunalight-optimized.bas`](historical/lunalight-optimized.bas) | Prior evolved source (fixed-point physics, Mars, etc.) — reference only |
| [`historical/lunalight-m3x1.bas`](historical/lunalight-m3x1.bas) | Reference: 2024 M3X1 rewrite |
| [`historical/lunalight-experimental.bas`](historical/lunalight-experimental.bas) | Reference: 2024 LUNAON1 fork |
| [`historical/lunalight-1985.bas`](historical/lunalight-1985.bas) | Reference: 1985 LIST decompilation |
| [`historical/lunalight-1985.sid`](historical/lunalight-1985.sid) | The original music of the 1985 version, extracted as a SID file; the title theme is arranged from it |
| [`historical/LUNALIGH.D64`](historical/LUNALIGH.D64) | Historical 1985 disk image |

Source text is lowercase: `petcat` maps lowercase ASCII to PETSCII uppercase.

## What the canonical build contains

Retained from the baseline and required by the motion oracle: float gravity and
thrust (`m2±.6`, `po` via `.1+m2/20`, `hm/4` drift), soft-landing thresholds
`|hm|≤2` and `int(m2)≤5`, the ±90° rotation limiter, and the five-pad scoring
shape. No physics constant or formula was altered by the promotion.

Retained correctness fixes from the bank-0 lineage: 40-column message-row erasure
(`bl$`), and 9-bit pad X so pads right of x=255
register.

Added by the promotion (all verified, see below):

| Feature | Implementation |
| ------- | -------------- |
| VIC bank 2 | `$DD00` low bits `01`, `poke648,132`; screen `$8400`, pointers `$87F8`, sprites rebased to `$AE7C`. Title and flight both select the RAM character set at `$8800` with `$D018=$12` |
| Flight sound | Five-note jingles for a new level and for a crash, and a space ambience held about 19 dB below the engine |
| Title soundtrack | The original 1985 music ([`historical/lunalight-1985.sid`](historical/lunalight-1985.sid)), its melody and second melody kept note for note, in a fuller arrangement: 20 patterns, 53 seconds. Voice 1 adds a bass line with kick, snare and hi-hat; voice 2 plays the melody, with a soft echo in its rests; voice 3 plays the second melody, with soft chord tones in its rests. It starts nearly bare, builds, drops back for the return of the opening, and builds again. `SYS 26880` installs the player; `SYS 26883` restores the KERNAL IRQ and silences the SID, so flight and attract run without it. The player publishes its loop length in jiffies as a `.word` at `$6906/$6907`, read as `PEEK(26886)+PEEK(26887)*256`, so the title's attract timeout equals one song pass and tracks any tempo or length change |
| Game over | An 18.5-second funeral march in C minor, then the title returns by itself. `F7` starts a new game at once. The high score survives the trip |
| Explosion | 12 drawn frames from white flash to smoke at the original 48x42 size, while a landing leg and a chunk of cabin tumble away. The Earth, flag and command module stay on screen. Two voices play it: a crack, a short gap, then a deep boom |
| Landing scene | While the score counts up, an astronaut climbs down, hops to a level spot, plants a world flag and salutes |
| One-leg landing | If a foot misses the pad entirely, the lander tips over the edge and the astronaut waves for help. It scores nothing, gives no fuel, costs a LEM and repeats the level |
| Title screen | A painted multicolour picture (chrome logo, Earth over a cratered horizon) above a text panel, made by [`src/title.s`](src/title.s). It fades in; the large lander flies down past the logo and hovers, light sweeps across the letters, stars twinkle, the command module crosses, and a scroller runs along the bottom. The picture sits in VIC bank 3 under the KERNAL ROM and the panel in the normal text screen; a raster interrupt changes over in row 19, which is black in both. `MEMSIZ` stays at `$A000` throughout — lowering it to protect the character page would put the top of the string heap on the sprite pointers at `$87F8-$87FF` |
| RNG | `SYS 30720` collects TOD-phase entropy (~3.2 s before the title), `SYS 30723` refills the 1024-byte table at `$7C00`; BASIC reads it with `PEEK(31744+ri)`. Line 30 must call it **before** `SYS 26880`: the collector commandeers SID voice 3 for oscillator noise, and the music player writes `$D412` too |
| Procedural terrain | A random-walk height map across all 40 columns, redrawn after every landing, with slope smoothing around each pad and one pass that trims single-column spires |
| Level progression | Each successful landing raises the level (`lv`, shown in the status bar) and draws new ground; a crash retries the same ground. One pad disappears at level 3 and another at level 5, leaving 3. The surface gets rougher with each level, and every pad is worth 50 more points per level. F7 after game over restarts at level 1 |
| Difficulty | Each landing raises the difficulty. The engine burns more fuel the higher the difficulty and the faster the LEM moves, and the LEM enters faster. A crash takes back half of one landing, but never below a floor that rises with the level. By about level 30 a careful descent to the refuel pad needs more than a full tank. Level 1 plays as it always did |
| Caverns | At levels 6 and 8, and on every level from 10, a rock roof covers half of the refuel pad: come down beside it and slip in sideways. From level 14 it covers three quarters, and from level 18 it hangs lower |
| Low-fuel alarm | Below 256 units two tones alternate, faster as the tank empties, and the fuel reading flashes |
| Lunar surface and sky | Custom rock glyphs from [`tools/make-title-charset.py`](tools/make-title-charset.py): 45-degree and steep slopes, craters, pad trusses, and dithered rock that darkens with depth. Light comes from the upper left, where the Earth hangs, so slopes rising to the right are white-edged and slopes falling to the right are shaded. 26 random stars fill rows 0-7, the only rows where a character cannot trigger the landing collision test |
| Landing pads | Five generated pads (fewer from level 3), always four glyphs (32 pixels) wide, with `px`/`pw`/`py` geometry, `pb()` point values (500/600/800 by altitude band, plus 50 per level), and centre-hit bonus `pb*2/3`. The fixed width gives the 24-pixel LEM four pixels of visual clearance on each side, including inset pads. The verdict compares the lander's centre, `INT(pp)+12`, because `px()` is the sprite-X of the pad's *left* edge |
| Refuel pad | One low pad per level carries `rf()`; landing there with a low tank refills fuel to 1000 and prints “fuel tanks full” |
| Refuel flag sprite | The flag shape is patched into the original payload’s spare slot 243 by [`tools/make-shapes.py`](tools/make-shapes.py), then the whole payload is rebased so slot 243 resolves to `$BCC0`. Drawn on sprite 4, white, unexpanded. The pennant carries an Earth wire-globe emblem, and a solid pennant field from spare slot 245 (`$BD40`) sits on sprite 5 at the same coordinates in blue, one priority step behind, so the emblem and mast read as white on blue. This is the Earth decoration’s two-sprite layover: a single sprite could only draw the outline, which read as an empty wire frame, and colours 11 and 12 are unavailable because the terrain is painted in those greys |
| Opaque LEM interior and landing dust | Five black cabin masks in spare slots 246-250 match the reachable attitudes 187, 188, 189, 193 and 194. Sprite 1 draws the selected mask behind the sprite-0 wireframe but ahead of the scenery sprites, preventing the flag or terrain from showing through while leaving the antenna and landing legs open. Spare slot 251 supplies the one-frame landing dust puff on sprite 6; sprite 6 otherwise carries exhaust |
| Command module | A cosmetic spacecraft holding station in the sky, patched into spare slot 244 (`$BD00`) and drawn on sprite 7, light grey, at Y 55. Sprite 7 is also a quarter of the explosion, so line 1212 re-establishes its pointer, colour, position and enable bit after every round. It steps 8 pixels right per round and wraps at X 240, which reads as orbital motion without costing anything in the flight loop |
| Joystick | Port 2 (`PEEK(56320)`) for rotate and thrust, with the original keyboard controls kept as a fallback |
| Crash post-mortem | Exactly one line per crash. An RNG-table coin flip picks either a cause line derived from the crash state (tilt, sideways, velocity, off-pad) or one of 13 `DATA` consequence lines, rotated by `PEEK(162)` |
| Dashboard | Three dials at the top right show fall speed, fuel and drift, each with its number underneath. Needles move by themselves as pixels in the character set, so the dashboard uses no sprites. The green band on the `VEL` dial is a speed a landing survives; `HOR` reads zero at the top. Stars run across the whole sky behind it |
| Attract mode | One title-song loop of idle (53 s, read from the player's published loop length) starts a float autopilot demo; any key or joystick input defers it. The demo never writes the high score. Each flight uses the normal `ep`/`hp` spawn and momentum sequence and selects a random pad without immediately repeating one. It dives toward a point 80 pixels beside the pad, pulls up across to it in a J-hook, falls, and finishes with one continuous late burn. The first three approaches aim at the centre for the bonus; every fourth deliberately aims just outside the left edge and crashes, demonstrating failure at an exact 25% cadence. It diverts to the refuel pad below 600 fuel |

The original sprite payload, the physics constants, the oracle tolerances and the
motion fixture are unchanged by the promotion. Only the sprite payload’s **load
address** is rebased; its bytes are untouched apart from the flag, command module,
pennant field and LEM fills written into the previously empty slots 243-250.

## Controls

| Input | Action |
| ----- | ------ |
| Joystick 2 left / right | Rotate lander (±90° from upright) |
| Joystick 2 fire | Thrust |
| `{rght}` / `{down}` | Rotate lander (keyboard fallback) |
| Shift / Ctrl / C= (`PEEK(653)`) | Thrust (keyboard fallback) |
| `F1` | Pause / resume |
| `F7` | Start, and restart after game over without waiting for the music to end |
| `{home}` while paused | Stop to BASIC (`luna2`) |
| Any input during attract | Return to the title screen |

## Build / run

Requires `petcat`, `x64sc`, `c1541` (VICE), and `ca65`/`ld65` (cc65). The
original Blitz compile also needs the tracked disk
[`tools/BLITZ.d64`](tools/BLITZ.d64).

Windows setup, including WSL2, VICE, and Cursor: [docs/windows-setup.md](docs/windows-setup.md).

### Canonical (promoted bank-2, original Blitz!)

```bash
make                 # build/lunalight-blitz-full.prg
make blitz           # same
make blitz-bank2     # alias of the above; the canonical package *is* bank 2
make run             # x64sc autostart of the canonical full PRG
make run-bank2       # alias of make run
make d64             # build/lunalight.d64 — self-contained canonical full PRG as LUNALIGHT
make d64-boot        # directory listing + headless boot screenshot of that disk
make smoke           # warp headless title screenshot of the canonical artifact
make bench           # normal-speed run of the canonical artifact
make gif             # regenerate docs/lunalight-gameplay.gif (title + attract)
make clean
```

`LOAD"*",8,1` then `RUN` on the D64 (or autostart the full PRG). Sprites, music,
the RNG and the title character set are already embedded; do not use the bare
`lunalight-blitz.prg` for play.

The canonical load image spans `$0801-$CFDA`, so a single `,8,1` load moves about
51 KB over the serial bus — roughly three times the bank-0 fallback. Measured with
`-warp`: still loading at 120,000,000 cycles, title screen up at 135,000,000.
`SMOKE_CYCLES` is therefore 145,000,000, which lands inside the title's
53-second song-loop window before attract mode starts, and `BENCH_CYCLES` is 220,000,000 so
the unwarped run covers the load, the title and normal-speed attract flight (about
100 s of wall clock, since the SID dump device does not throttle to 100%). Decode
any screenshot with
`python3 tools/readscreen.py build/lunalight-blitz-full-smoke.png`.

### Bank-0 fallback

```bash
make blitz-bank0     # build/lunalight-bank0-blitz-full.prg from archived/lunalight-bank0.bas
make run-bank0       # x64sc autostart of the fallback
```

The fallback uses the original sprites at `$2E7C` and music at `$4200`; it has no
RNG, procedural terrain, flag, joystick, crash text or attract mode. It is also
the artifact the verifier flies as the bank-0 collision-latch control, and its
source is the byte-identity control for the shared scoring lines. It predates the
title-only soundtrack, so it never calls the stop entry (base+3) and its music plays through
flight; the player restores its own envelopes on each note step, so the in-game
SID clear at line 990 costs it one step of tone rather than silencing it.

### Verification

```bash
make verify-baseline        # archived/luna081426.bas ↔ current/luna081426
make verify-blitz-motion    # canonical bank-2 motion oracle vs the original fixture
make verify-bank2-motion    # same target under its bank-2 name
make verify-blitz-gameplay  # canonical aggregate: motion oracle + full runtime suite
make verify-bank2           # the runtime suite alone
make verify-terrain         # terrain module against its reference model; no emulator
make verify-bank2-capacity  # capacity artifact: motion oracle + suite + filler integrity
make verify-bank0-motion    # motion oracle against the bank-0 fallback
make record-blitz-baseline  # explicit fixture mutation only — do not run casually
```

`verify-blitz-motion` reads the relocated screen (`$8400`) and pointer table
(`$87F8`) and compares the promoted artifact against the **unchanged** bank-0
motion fixture within its recorded tolerances.
`record-blitz-baseline` is bound to the bank-0 fallback at bank-0 addresses,
because the fixture describes that lineage.

The verifier’s `--mode strict` additionally requires the whole decoded screen to
match the fixture. That only ever described the bank-0 static-terrain screen, so
it is not a canonical gate: the promoted build draws procedural terrain that
differs every game by design. The canonical aggregate replaces it.

VICE-driven targets own the emulator and its monitor port, so the Makefile
declares `.NOTPARALLEL`; do not run them with `make -j`.

### Alternate toolchains

MOSpeed compiles the canonical source with the same music, RNG and rebased
bank-2 sprite assets as the original-Blitz package. Its program ends at
`$505B`, below the landing scene, so packaging appends the assets in ascending order
just as the canonical build does. MOSpeed remains an alternate compiler and does not replace the
original-Blitz shipping artifact.

Every in-game pause (landing, between rounds, score display and
sound envelope) is a fixed jiffy-clock delay via the `wait` entry in
[`src/rng.s`](src/rng.s) (`POKE 679,n:SYS 30732`), not an empty `FOR` loop. Empty
loops measure CPU work, so Blitz and MOSpeed would time them differently and
MOSpeed's optimizer would delete them entirely; reading the KERNAL jiffy clock
makes the pauses identical under both compilers.

Interpreted BASIC and Reblitz remain archived bank-0 lineage paths.

| Target | Output | Notes |
| ------ | ------ | ----- |
| `make prg` | `build/lunalight.prg`, `build/lunalight-bank0.prg` | `lunalight.prg` is the readable tokenized source, not a standalone game: its music, RNG, and rebased sprites live at separate fixed addresses. Combining those bank-2 assets into one BASIC PRG makes BASIC V2 treat the final asset byte as program memory and fail with `OUT OF MEMORY`. |
| `make full` | `build/lunalight-bank0-full.prg` | Interpreted BASIC + flag sprites + music + RNG embed, bank-0 layout |
| `make run-basic` | — | Autostart the interpreted bank-0 full PRG |
| `make mospeed` | `build/lunalight-mospeed-full.prg` | MOSpeed cross-compile of canonical `src/lunalight.bas` + bank-2 assets |
| `make run-mospeed` | — | Autostart the MOSpeed bank-2 full PRG |
| `make d64-mospeed` | `build/lunalight-mospeed.d64` | MOSpeed PRG + canonical `.bas` + the music, song, sound, dials, terrain and random-number modules |
| `make reblitz` | `build/lunalight-bank0-reblitz.prg` | **Experimental** JS Reblitz64 port of the bank-0 source; overruns sprites; not packaged |

MOSpeed needs Java and downloads `tools/mospeed/basicv2.jar` on first use.
Reblitz needs a local `tools/reblitz64` checkout (gitignored).

### Compiler distinctions

| Compiler | What it is | Role here |
| -------- | ---------- | --------- |
| **Original Blitz!** (`tools/BLITZ.d64`) | C64 Blitz!/Austro-Speed run under VICE via [`tools/blitz-compile.py`](tools/blitz-compile.py) | **Canonical** playable binary |
| **Reblitz64** | Host-side JS reimplementation | Experimental only; not the original Blitz! compiler |
| **MOSpeed** | Java 6502 BASIC V2 cross-compiler | Alternate; different codegen and packaging |
| **Interpreted BASIC V2** | `petcat` tokenize + embed | Slow; useful for source debugging |

## Memory map (canonical bank-2 package)

CPU-side load image, single `,8,1` load:

| Range | Contents |
| --- | --- |
| `$0801`–`$3336` | Blitz machine code (11,064-byte PRG; 11,062 loaded code bytes) |
| `$3337`–`$57FF` | Free: BASIC/Blitz variables and arrays grow up from here; 9,417 bytes of headroom to the landing scene. The capacity proof reserves 1,536 of these bytes at runtime and verifies the remaining 7,881-byte filler |
| `$5800`–`$5EF3` | Landing scene; its shapes are at `$7718`–`$77FF` |
| `$5F00`–`$61BA` | Crash explosion player |
| `$6200`–`$64D0` | Game-over music |
| `$6500`–`$68F7` | Dashboard dials, then the fuel burn of the later levels from `$6870` |
| `$6900`–`$6C3C` | Title music player (loop length published at `$6906/$6907`); 195 bytes free before the sound module |
| `$6D00`–`$70FB` | In-flight jingles, explosion sound and ambience |
| `$7100`–`$75E7` | Terrain generator and painter, then the low-fuel alarm from `$7580` |
| `$7600`–`$770F` | Scratch for the title screen: the logo's plain colours and the fade tables |
| `$7710`–`$7712` | High score, kept here because returning to the title runs `CLR` |
| `$7800`–`$7BFF` | RNG entry points (`collect`, `refill`, `stir`, `wait`), then the cavern builder from `$7A20`; see [`docs/lunalight-bas.md`](docs/lunalight-bas.md#embedded-machine-code-modules) |
| `$7C00`–`$7FFF` | 1024-byte PRNG table BASIC PEEKs |
| `$8000`–`$83FD` | Title screen code |
| `$8400`–`$87FF` | Screen matrix and sprite pointers, also seen by the VIC below |
| `$8800`–`$8FFF` | RAM character set for title and flight: ROM-copy base plus star, lunar and dial glyphs, with the terrain lookup table at `$8F40`–`$8F7F` |
| `$9000`–`$9354` | The title song: notes, beats, chords and frequencies for the player at `$6900`. `$9355`–`$93FF` is free for it to grow |
| `$9FFF` downward | The BASIC string heap (`MEMSIZ $A000`), on the title as well as in flight. The title song, the character page and the screen matrix all lie in its descent path and `STREND` is too low for BASIC to collect on its own, so line 840 forces one collection per round with `gc=fre(.)`. `MEMSIZ` is never lowered to `$8800`: that puts the heap's top byte at `$87FF`, on top of the sprite pointers |
| `$A000`–`$ADFF` | Explosion shapes (pointers 128-183), in RAM under the BASIC ROM: the VIC sees the RAM, BASIC the ROM |
| `$AE7C`–`$C073` | Sprite shapes, rebased from `$2E7C`; flag in slot 243, command module in slot 244, flag pennant field in slot 245, LEM fills in 246-250 and landing dust in 251 |
| `$C080`–`$CFDA` | Title screen: packed picture, lander shapes, scroll text and the rest of its code |
| `$E000`–`$FFFF` | RAM under the KERNAL: the unpacked title picture, its sprite shapes at `$F900`, colours at `$FC00` and sprite pointers at `$FFF8` |

What the VIC sees in bank 2 (`$8000-$BFFF`):

| Range | Contents |
| --- | --- |
| `$8400`–`$87E7` | Screen matrix (`poke648,132`, `$D018=$12`) |
| `$87F8`–`$87FF` | Sprite pointers |
| `$8800`–`$8FFF` | RAM character set: copied ROM glyphs plus the star, lunar and dial characters, selected by `$D018=$12` |
| `$9000`–`$97FF` | Character ROM image, selected by `$D018=$14`; used only during boot, before the title. `$18` selects blank RAM at `$A000`, which makes the display invisible and prevents the sprite/background collision latch that gates landing |
| `$AEC0`–`$B0BF` | Lander shapes, pointers 187-194 |
| `$A000`–`$ADFF` | Explosion shapes, pointers 128-175, and flying lander pieces, 176-183 |
| `$B2C0`–`$BCBF` | Original explosion shapes, pointers 203-242; only the bank-0 fallback shows them now |
| `$BCC0`–`$BCFF` | Refuel flag, pointer slot 243 |
| `$BD00`–`$BD3F` | Command module, pointer slot 244 |
| `$BD40`–`$BD7F` | Refuel flag pennant field, pointer slot 245 |
| `$BF40`–`$BFBF` | Decoration shapes, pointers 253 and 254 |

`$D018=$12` reads back as `$13` because bit 0 is unused. Title and flight share the
RAM character set it selects at `$8800`, so the glyphs must stay intact for the
collision latch to see the ground. The sprite
payload’s tail runs past `$C000`, outside the bank; every pointer the game actually
uses (128-183, 187-194, 243-251, 253, 254) resolves below `$BFFF`, which the
verifier checks. `tools/embed-sprites.py` fails the build if segments would overlap.

The bank-0 fallback keeps the original layout: code `$0801-$2DC4`, sprites
`$2E7C-$4073`, music `$4200-$43F0`, screen `$0400`, pointers `$07F8`.

## Verification workflow

1. `make verify-baseline` — exact tokenized match for the frozen `luna081426` text.
2. `make` / `make blitz` — original compiler disk → `lunalight-blitz.prg` → embed music, RNG, the title RAM character set and rebased sprites → `lunalight-blitz-full.prg`.
3. `make verify-blitz-gameplay` — the canonical aggregate: the six-sample motion oracle at bank-2 addresses plus the runtime suite (the title picture against its source, its split and sprites, `$A000` heap ceiling on every title entry, attract return and F7 re-entry, HUD, procedural terrain rows, generated pads and their colour pattern, refuel flag sprite, sprite residency, BASIC memory pointers, pause tile, joystick and keyboard controls, collision latch, explosion progression, the single-line crash post-mortem, attract mode with repeatable autopilot landings, string-heap reclamation between rounds, and a bank-0 control descent).
4. `make verify-bank2-capacity` — proves the freed region is genuinely usable: the padded artifact still passes the motion oracle and the suite, and the filler above BASIC’s live data is byte-intact.
5. `make smoke` / `make bench` — title screenshots of the canonical artifact.
6. `make d64` / `make d64-boot` — package `build/lunalight.d64` (one 202-block `lunalight` PRG, 462 blocks free) and boot it headless; the exit screenshot decodes to the title screen.

Measured results for each layer are in
[`docs/feature-layering.md`](docs/feature-layering.md).

Subjective handling still needs manual confirmation; the oracle catches timing and
position drift, not feel.

## Tools

| Tool | Use |
| ---- | --- |
| [`tools/blitz-compile.py`](tools/blitz-compile.py) | Drive original Blitz! under VICE binary monitor |
| [`tools/verify-blitz-gameplay.py`](tools/verify-blitz-gameplay.py) | Record/compare Blitz gameplay traces (motion and strict modes) |
| [`tools/verify-terrain.py`](tools/verify-terrain.py), [`tools/terrain_model.py`](tools/terrain_model.py) | Terrain module check and the reference model it is held to |
| [`tools/verify-bank2.py`](tools/verify-bank2.py) | Canonical layout and runtime suite |
| [`tools/bank2-capacity.py`](tools/bank2-capacity.py) | Measure bank-2 headroom and emit the padded capacity artifact |
| [`tools/rebase-prg-load.py`](tools/rebase-prg-load.py) | Change a PRG load address without touching its payload |
| [`tools/make-shapes.py`](tools/make-shapes.py) | Write the refuel flag, command module, flag pennant field, LEM fills and landing dust into spare sprite slots 243-251 |
| [`tools/make-title-charset.py`](tools/make-title-charset.py) | Build the `$8800` RAM character set: C64 character ROM plus star, lunar-surface and dial glyphs and the terrain lookup table |
| [`tools/make-explosion.py`](tools/make-explosion.py) | Draw the crash explosion and the flying pieces of the lander; also writes `build/explosion.png` |
| [`tools/make-title-picture.py`](tools/make-title-picture.py) | Paint the title picture and lander, and pack them for `src/title.s`; also writes `build/title-picture.png` |
| [`tools/vice_monitor.py`](tools/vice_monitor.py) | Shared VICE monitor helpers |
| [`tools/embed-sprites.py`](tools/embed-sprites.py) | Merge PRG + address-sorted asset PRGs |
| [`tools/attract-sim.py`](tools/attract-sim.py) | Python sim of the attract/terrain path |
| [`tools/make-gameplay-gif.py`](tools/make-gameplay-gif.py) | Capture the README title+attract GIF via VICE’s binary monitor |
| [`tools/readscreen.py`](tools/readscreen.py) | Decode VICE screenshots via character ROM |

Note: the lander collides with any character on screen; debug text below row 7
causes false crashes.

## License

Released under the [MIT License](LICENSE). Copyright (c) 1985 Steven Hardison;
copyright (c) 2026 Steven Hardison.
