# `src/lunalight.bas` section map

This is a guided map of the canonical game source,
[`src/lunalight.bas`](../src/lunalight.bas). It explains the code in source-line
order and assumes the reader is new to Commodore 64 BASIC. For the memory map,
build commands, and project history, use [the README](../README.md) and
[feature layering](feature-layering.md).

The physics equations and landing limits are deliberately frozen. This guide
explains them; it is not permission to retune them.

## A quick BASIC/C64 reading primer

The source is compact because it is compiled with the original Blitz! compiler.
Several conventions make it easier to read:

- A colon (`:`) separates statements on one numbered BASIC line. Execution
  continues left-to-right.
- A period (`.`) is BASIC's shortest spelling of numeric zero. For example,
  `e2=.` clears a flag.
- `PEEK(address)` reads one byte of C64 memory; `POKE address,value` writes one.
  The program uses them to control VIC-II graphics, SID sound, and the keyboard.
- `GOSUB line` calls a numbered helper and `RETURN` comes back to the statement
  after the call. `GOTO line` transfers without returning.
- Sprite pointer values are not memory addresses. In VIC bank 2, a pointer such
  as `187` means the shape at bank base `$8000 + 187 * 64`.

The game uses VIC bank 2: screen matrix `$8400`, sprite-pointer table `$87F8`,
shared RAM character set `$8800`, character ROM `$9000`, and sprite payload starting
at `$AE7C`.

## Program flow

```text
20   cold-start display and variable clear
30   collect entropy → start title music → title → stop music
40   restore flight display/memory → create terrain and first round
90   spawn a round
160  one flight frame
 ├─ 630  collision / landing decision
 │   ├─ 706  successful landing dust → scoring
 │   └─ 1320 crash explosion → scoring
 └─ 840  prepare next round

1020 title screen and idle timer
1100 procedural terrain and pads
1920 attract target selection; 1950 attract autopilot
```

Attract mode (`am=1`) uses the normal flight, collision, scoring, and game-over
code. It differs only in how it supplies controls and in never writing the high
score. Any key or joystick input during the demo returns to the cold-start title.

## Boot, memory, and VIC setup (10–30)

| Lines | What happens | Why it matters |
| --- | --- | --- |
| 10 | A historical `REM SAVE` command. | It is a comment; `REM` consumes the rest of the line. |
| 20 | Stop the in-flight sound (`SYS 27907`) so the title music can take the interrupt. `CLR` clears variables; the screen goes black, because the collector in line 30 needs about 4 seconds; bank 2, screen `$8400`, and `$D018=$14` are selected. `rv$` and `bl$` are created. | This is also the re-entry point for `GOTO 20` from attract mode, game over and the `F7` pause exit, so everything the title needs must be (re)established here. `MEMSIZ` is deliberately **not** touched: see line 40 and the `$8800` note in the title section. `rv$` is a debug label; `bl$` is 40 spaces for erasing a message row. |
| 25 | Dimension the six pad arrays and the 40-cell terrain-height array. | `DIM` reserves indexed storage before play begins. |
| 30 | Call RNG `collect`, unpack the title picture (`SYS 32768`), install title music, call the title routine, then shut down the title (`SYS 32774`), stop the music, clear the SID and start the in-flight sound (`SYS 27904`). | The order is load-bearing: the entropy collector uses SID voice 3, which the music IRQ would otherwise overwrite. The title hooks the interrupt after the music and must let go of it first. |

`$D018=$14` selects screen `$8400` and the character ROM image at `$9000`. It is
only a boot value: the title and flight both switch to the RAM set with `$12`.
Writing `$18` instead would point the VIC at blank RAM at `$A000`; the display
would disappear and the sprite/background collision latch used for landing would
not work.

## Flight setup and first terrain (40–135)

| Lines | What happens |
| --- | --- |
| 40 | Assert `MEMSIZ=$A000`, disable title sprites, assert `$D018=$12`, clear the screen, and cache VIC (`v`), SID (`s`), and RNG-table (`rb`) addresses. |
| 50 | Set the initial spawn position/momentum (`ep`/`hp`) and read the stored high score. |
| 60 | Set sprite-pointer base `pn=$87F8`, fuel, lives, next spawn speed, and command-module X; build terrain with `GOSUB 1100`. Attract mode also picks its first target. |
| 70–80 | Give sprites 2 and 3 the Earth shapes (253 and 254), colours, and shared position `(60,60)`. Sprite 3 is the blue disc; sprite 2 supplies white detail. |
| 90 | Start a round: `po` is lander Y, `pp` is lander X, and `hm` is horizontal momentum. |
| 91–100 | Move the cosmetic command module 8 pixels per round and advance the next ordinary spawn seed. |
| 110–112 | Clear the lander high-X flag and select the correct `$D010` mask. An attract spawn can begin beyond X=255. |
| 120–135 | Clamp the next vertical spawn speed; the limit rises with the difficulty, `47+df/8`. Give the difficulty to the fuel module (`POKE 26736,df`); select upright LEM shape 187 and its black fill 246; set outline, fill, and exhaust pointers; set sprite colours; draw the score bar. |

The LEM uses three co-registered sprites in flight: outline 0, black interior
fill 1, and exhaust 6. Co-registering means all three receive the same X/Y
coordinates; the exhaust artwork itself provides the visible offset below the
engine.

## Flight input (160–200)

This is the top of the per-frame loop. It is reached again from line 635 after a
frame that has not landed or crashed.

| Lines | What happens |
| --- | --- |
| 160 | Read one keyboard character with `GET z$`, read joystick port 2 into `jv`, then branch to the attract autopilot if `am` is set. The `GET` and the joystick read must stay **unconditional**: the autopilot's own exit test in line 1952 reads that fresh `z$`/`jv`, and guarding them behind `IF am=.` would swallow the branch to 1950 as well, since everything after `THEN` is conditional. |
| 165 | Translate cursor-key fallback input through helper 1980. |
| 168–187 | Rotate the lander. Joystick right increments `p`; left decrements it. The small branches prevent rotation beyond the five supported attitudes. Lines 185–187 choose the matching fill and exhaust pointers. |
| 190 | `F1` writes a pause marker into the top-left screen cell and enters the pause loop. |
| 200 | With no fuel, skip directly to coast. |

`p` is both a visual pointer and an attitude state. The later `ON p-186 GOTO`
uses it to choose the matching thrust equation.

## Thrust, gravity, and fuel (220–290)

| Lines | What happens |
| --- | --- |
| 220 | Fire button or Shift: enable all eight sprites (`$D015=255`), remember that thrust is active in `q`, and configure the engine. |
| 230–235 | Coast: add gravity (`m2=m2+.6`), silence the engine voice, and disable only sprite 6 exhaust (`$D015=191`). |
| 240 | Program SID voice 1 as the engine sound. Volume is written as 31, not 15: bit 4 keeps the low-pass filter on for the ambience. |
| 245–290 | Dispatch on attitude. Upright thrust subtracts `.6` from vertical momentum and costs one fuel; angled attitudes also alter `hm` and cost two or three fuel. |

These float equations are the original landing feel. Do not change the `.6`,
`.2`, position integration, or fuel figures without explicitly retuning the
motion oracle.

## Motion, wrapping, and sprite placement (330–480)

| Lines | What happens |
| --- | --- |
| 330–340 | Integrate vertical motion. Descending uses `po=po+(.1+m2/20)`; ascending is the symmetrical negative case. |
| 350–420 | Integrate horizontal motion by `hm/4`. Crossing a screen half adjusts `pp`, toggles `e2`, and writes the matching `$D010` high-X mask. |
| 430–435 | Put outline and fill at `pp,po` every frame. When `q` says thrust is active, put the exhaust at the same coordinate too. |
| 460 | Prevent ascent above Y=25. |
| 480 | A fall below Y=230 is an immediate hard crash. |

`$D010` holds one X high bit per sprite. `fm=48` supplies the high bits for the
two flag sprites. `fh=67+fm` additionally enables the high bit for outline,
fill, and exhaust, while intentionally leaving sprite 7's bit clear: the module
must remain below X=256.

## Dashboard update (500–600)

The readings are drawn by `src/dials.s` in rows 1-5, columns 28-39. Anything on
screen is a solid collision target for the LEM, so the dashboard stays in the upper rows.

| Lines | What happens |
| --- | --- |
| 500 | Take the whole part of the fall speed. The dashboard shows no less than -99. |
| 535 | Take off the extra fuel that the last pass used (`PEEK(26737)`, from `src/fuel.s`) and clamp fuel at zero. |
| 580–590 | Clamp horizontal speed to displayable values. |
| 600 | Poke the three readings and call the update. It chooses the colours, prints the numbers and moves the needles. |

The update always takes the same time, which was chosen to match the printing it
replaced. That time is part of the flight loop's pace, and so of the physics.

## Collision, landing, and refuelling (630–706)

| Lines | What happens |
| --- | --- |
| 630–635 | Read `$D01F`, the sprite/background collision latch. Only collisions below Y=120 count as terrain contact; otherwise continue flying. |
| 640–644 | Enforce the soft-landing gates: `ABS(hm)<=2`, upright pointer 187, and `INT(m2)<=5`. Failure jumps to the crash routine. |
| 649 | Calculate verdict centre `pf=INT(pp)+12`; add 256 when `e2` says the lander is in the high-X half. |
| 650–690 | Search all five pads. A match needs centre X inside its width and lander Y within four pixels of its stored pad height. |
| 700 | No matching pad means an off-pad crash; set `xz` so the post-mortem can describe it. |
| 705–706 | On the refuel pad, fuel at or below `399+df*3` becomes 1000; then show the landing dust and continue to scoring. |

`px(i)` is a pad's left edge, not its centre. The `+12` in line 649 converts the
24-pixel lander sprite coordinate into its centre before comparison.

## Resolution, scoring, and the next round (710–840)

| Lines | What happens |
| --- | --- |
| 701–706 | One-leg test: `sk` is 1 or 2 if a whole foot missed the pad. Then the dust, and on to line 725 past line 720, which would blink the module and the flag. |
| 710–715 | Crash path: lose a LEM, make the next spawn gentler, clear the landing index, and skip line 720, because `src/boom.s` has already put the sprites back. |
| 725–735 | Start the landing scene; a one-leg landing skips the scoring and goes to 1800. |
| 720 | Hide lander/exhaust, restore flag high-X bits, and call 1210 to re-arm the fill, flag field, and command module. |
| 730 | Silence the engine and wait 26 jiffies before calculating results. |
| 740 | A landing within three pixels of the pad centre earns 150 units of fuel (`fb`). Line 775 adds them, up to a full tank. It replaces the points bonus of Phases 1 and 2. |
| 752–760 | Apply vertical-speed, horizontal-speed, and fuel penalties; add the points bonus, which is always 0 now; add the turn total to session score. These lines are byte-identical to the bank-0 control source. |
| 770–780 | Start the crash jingle after a crash (`SYS 27913`). Show exactly one crash post-mortem when needed, then fuel bonus, points, and refuel messages. |
| 785–795 | Handle game over. Normal play may update `hs`; attract mode cannot. Line 791 stores the high score at `$7710-$7712`, out of reach of `CLR`. An attract game-over goes back to line 20. |
| 829–833 | After a landing (`lz` set), raise the difficulty and let line 3200 decide what comes next. A crash skips this, eases the difficulty and retries the same ground. |
| 835 | In attract mode, choose the next demo target. |
| 836–837 | Park the lander, fill and exhaust at Y 28. Line 235 enables them before line 430 has moved them to the new spawn, so a stale position would flash on the terrain. |
| 839–840 | Clear round bookkeeping, force a string collection with `gc=FRE(.)`, wait 10 jiffies, re-enter the flag placement at 1197 (which also rewrites the sprite pointers via 1210), drop the lander/fill/exhaust enable bits, and spawn the next round. |

The forced `FRE(.)` is essential. `MEMSIZ` is `$A000` throughout; without a
collection, BASIC's descending string heap eventually reaches the title song at
`$9000-$9354`, then the character page at `$8800-$8FFF`, and then the screen matrix
and sprite pointers at `$8400-$87FF`. Re-running 1197 immediately after the collection restores the
eight sprite pointers, so a collection that ever did reach them cannot leave the
next round with garbage shapes.

## Random, messages, and SID helpers (900–1010)

| Lines | What happens |
| --- | --- |
| 900 | Read the next byte from the RNG table at `$7C00` and increment `ri`. |
| 960–967 | After a player's game over, swap the flight sound for the funeral march (`SYS 25088`) and wait until it ends or `F7` is pressed. If it ends, go back to line 20 and the title. |
| 970 | `F7`: restart the flight sound, reset game counters (and the mission, `om`, and the crew, `sv`), clear the old message, return to level 1 and difficulty 0, rebuild terrain, and continue. |
| 982–986 | Centre a message on row 8, type one character at a time with SID clicks (silently while a jingle plays: `ck`), wait 153 jiffies, then erase its full 40-column row. The game-over message skips the wait and goes to line 960. |
| 987 | Show a centred message on row 8 at once, without typing or waiting. The level message uses it, so the text stays up while the ground is drawn; line 1160 erases it. |
| 990–1010 | Make the short click on voice 1 only, then wait, 4 jiffies in all. When `ck` is set, just wait. |

All waits use the RNG module's `wait` entry: `POKE 679,n:SYS 30732`. This waits
for KERNAL jiffies rather than burning CPU cycles in an empty `FOR` loop.

## Title screen and attract idle (1020–1090)

[`src/title.s`](../src/title.s) draws and animates the title; BASIC prints two lines of text and watches for input. Line 30 has already unpacked the picture with `SYS 32768`, before the music starts, because unpacking holds interrupts off.

| Lines | What happens |
| --- | --- |
| 1020 | Clear the text screen and black out the background, then fade the picture in with `SYS 32771`. |
| 1030–1040 | Print the `F7` prompt on row 20 and the credit on row 22. Rows 0–18 are the picture, row 19 must stay empty for the split, and the module writes the scroller on row 24. |
| 1072–1090 | Read music-loop length from `$6906/$6907`; start attract mode after one whole song without input. Any other key or joystick movement resets the timer. |

[`tools/make-title-charset.py`](../tools/make-title-charset.py) copies the normal
character ROM into `$8800-$8FFF` and replaces the star and lunar-surface
codes.
That page lies in the string heap's descent path, but **do not** lower `MEMSIZ`
to `$8800` to protect it: `MEMSIZ` is the top of string space, so the heap's
first byte would be `$87FF` and the collection forced by line 840 would rewrite
the sprite pointers at `$87F8-$87FF`. `MEMSIZ` stays at `$A000` and that same
per-round collection is what keeps the heap clear of the title song, which starts at `$9000`. Line 40 asserts
`MEMSIZ=$A000` and `$D018=$12`; flight draws the ground from the same page, so
damage there would also damage the collision surface.

## Procedural terrain and pads (1100–1200)

| Lines | What happens |
| --- | --- |
| 1100 | Clear the display, hide title sprites, show the level message and, above level 1, start the level-up jingle (`SYS 27910`). |
| 1103 | Refill the RNG table. Give the level to the terrain module (capped at 255), draw the ground with `SYS 28928`, add a cavern if the level has one (`SYS 31264`), and move `ri` past the random bytes it used. |
| 1110 | Read each pad's height and leftmost column back from the module. Height 0 means this level drops the pad: `pw(i)` stays 0, and every pad loop skips it. |
| 1142–1153 | Set each pad's width, points and sprite-space position. The first low pad becomes the refuel pad. |
| 1160 | Hold the level message for 45 jiffies, then erase it. |
| 1197–1200 | Compute the flag position and high-X masks, install the flag/module sprites, and restore the normal cursor tile. Line 1197 computes `fx`/`fm` and line 1198 computes `fh`/`fy` before `GOSUB 1210`; both tails must stay **unconditional**. Folding them into the `IF fx>255` clause makes 1197 fall through into 1198's `GOSUB 1197` and recurse without bound, which presents as a hang plus spreading RAM corruption right after the terrain is drawn. Line 840 re-enters here at 1197. |

The pad width is always four glyphs, or 32 pixels. Because the LEM is 24 pixels
wide, that leaves four pixels of visible clearance on each side.

## Flight sprites: flag, fill, and module (1210–1215)

| Lines | What happens |
| --- | --- |
| 1210 | Sprite 4: white flag outline/mast, pointer 243, at `fx,fy`. |
| 1211 | Sprite 5: blue solid pennant field, pointer 245, at the same coordinate and behind sprite 4. |
| 1212 | Sprite 7: light-grey command module, pointer 244 at Y=55; re-enable fill, field, and module bits after line 720. |
| 1213–1215 | Document the mask repair; keep the lander high-X bit set if required; return. |

The two-sprite flag is intentional: a single high-resolution sprite cannot
contain both white outline/emblem and blue field. Colours 11 and 12 are avoided
because they are terrain greys.

## Pause, explosion, and status (1270–1520)

| Lines | What happens |
| --- | --- |
| 1270–1310 | Pause loop. `F1` resumes; `F7` cold-restarts at line 20; `HOME` prints `rv$` and stops for debugging. |
| 1320 | Crash presentation. `SYS 27918` starts the sound and `SYS 24320` plays the picture, which returns about a second later with the lander parked and every other sprite as it was. |
| 1330-1331 | Charge the extra fuel of the last pass, which line 535 would only have taken on the next one. Called once when a flight ends: by 645 for a touchdown, before the refuel test and the score, and by 1320 for a crash. |
| 1500–1520 | Draw the bottom status line: high score, level, score, and LEM count. Attract mode adds `ATTRACT` at home. |

## Landing dust (1700–1705)

After a successful landing, sprite 6 temporarily changes from exhaust pointer
`p+8` to dust pointer 251. It is placed at the LEM's same `pp,po` coordinate,
coloured light grey, enabled for ten jiffies, then normal resolution continues.
The dust shape itself supplies its ground-level offset.

## Crash post-mortem (1900–1918)

The game deliberately prints one sentence per crash, never a stack of messages.

| Lines | What happens |
| --- | --- |
| 1902 | Take one RNG byte and choose the cause branch or consequence branch. |
| 1903–1913 | Build a cause message: off-pad boulder, excessive horizontal speed, sideways landing, or vertical-speed crater. Clear `xz` before returning. |
| 1914–1918 | Choose one of 13 consequence `DATA` strings using a rotating, jiffy-salted index; clear `xz`; print it. |

## Attract target selection and autopilot (1920–1984)

The demo flies in four stages, held in `ap`: 0 dive, 1 pull-up, 2 fall, 3 late burn.

| Lines | What happens |
| --- | --- |
| 1920–1926 | Pick a pad different from the previous one. Skip pads that do not exist at this level (`pw=0`). Below 600 fuel, prefer the refuel pad. Normally aim `tx=px(al)+4`, which puts the LEM centre over the pad centre; every fourth target deliberately aims 16 pixels left of the pad. |
| 1930–1940 | Dive (`ap=0`). Aim at a point `wo` = 80 pixels beside the pad, at a horizontal speed timed to reach it as the fall reaches Y 98. |
| 1950–1951 | Any real key, stick movement, or Shift restarts at line 20. Do not add a `PEEK(197)` guard around a `GET` here: `PEEK(197)` reads 64 when no key is down, so the test is always true and the extra `GET` would clear the `z$` line 160 just read. |
| 1952–1960 | Measure the error, pick the side to approach from, and advance `ap`: at Y 98 start the pull-up, over the pad start the fall, at braking distance start the burn. |
| 1961–1964 | Vertical and horizontal targets for the last three stages. The pull-up climbs at speed 9 while drifting across at 6 or less, which draws the J. |
| 1966–1976 | Turn the desired correction into the same synthetic joystick bits (`jv`) used by human input, then fall through to normal rotation/thrust handling at line 170. |
| 1980–1984 | Keyboard fallback: cursor right/down set the same rotate bits while preserving the stick's fire bit. |

The autopilot does not have a special physics path. It simply manufactures the
same controls a player would provide, so its demo remains a valid demonstration
of the real game.

## `DATA` consequence lines (2100–2130)

Thirteen yellow post-mortem sentences. Line 1916 uses `RESTORE` then repeated
`READ` operations to select one. If lines are added or removed, the wrap in line
1914 (`cn>12`) must change too.

## Missions and the ending (2999–3622)

The rules are in [`missions.md`](missions.md). None of this runs in the demo, where `mi` stays 0.

| Lines | What happens |
| --- | --- |
| 3000–3006 | The lander touched something while lifting off (`up`, from line 639). Climbing within 6 pixels of the pad it is ignored, a soft fall back onto the pad starts the lift-off again, and anything else is a crash. |
| 3100–3110 | Line 460 comes here near the top, above `ct`: 25 normally, 76 during a lift-off. Clamp `po`, then test for docking against the module's X, `mx`. |
| 3120–3130 | Docked: snap under the module, play the jingle, score 500 + 50 a level, fill the tank and go to the next level, or from level 18 to the ending. |
| 3200–3232 | After a landing: the wrong pad repeats the level; missions 3 and 6 light a beacon (`SYS 37894`); missions 4, 5 and level 18 go on to the lift-off. |
| 3250–3258 | Put the lander back on its pad (`lx`, `lw` for the X>=256 half), wait for fire or a thrust key to be let go and pressed, and enter the flight loop at 160. |
| 3290 | The next level: new ground and the status bar. |
| 3300–3314 | Called by line 1100. Work out the mission (`mi`) and the weight of its cargo (`cg`); when a mission begins, fill the tank, add a lander and show its card until a key, a new press of fire or about 7 seconds. |
| 3400–3412 | Called by line 783, before line 785 ends a game with an empty tank. A lander lost on the way up, level 16 and the last level of missions 1-3 give a full tank; a rescue has at least 500 units (`sf` marks it for the message). |
| 3600–3622 | The ending: title picture and music with other text, then `SYS 37897` until F7 or fire. Afterwards set up the flight screen again and go on at level 19. |

## Embedded machine-code helpers

Ten modules are packed into the canonical full PRG. BASIC uses decimal `SYS`
addresses to call their fixed entry points.

| Module | Address | BASIC calls | Purpose |
| --- | --- | --- | --- |
| [`src/eva.s`](../src/eva.s) | `$5800-$5EF3`, `$7718-$77FF` | 22528 start; 22531 stop | Scene after a landing, run from the interrupt. 22534 in: 0 clean, 1 the right foot missed the pad, 2 the left. |
| [`src/boom.s`](../src/boom.s) | `$5F00-$61BA` | 24320 explode | Crash picture. Reads the lander's position from sprite 0 and returns when it is over. |
| [`src/dirge.s`](../src/dirge.s) | `$6200-$64D0` | 25088 start; 25091 stop | Game-over music, 18.5 seconds. 25094 is 1 while it plays. |
| [`src/dials.s`](../src/dials.s) | `$6500-$686E` | 25856 draw; 25859 update | Dashboard. In: fall speed + 128 at 25862, drift + 128 at 25863, fuel at 25864/25865. |
| [`src/fuel.s`](../src/fuel.s) | `$6870-$68F7` | called by the dials and the scene | Extra fuel of the later levels: difficulty * (20 + speed) / 1024 for each pass with the engine on. In: difficulty at 26736. Out: fuel used at 26737. |
| [`src/music.s`](../src/music.s) | `$6900-$6C3C` | 26880 install; 26883 uninstall | Three-voice IRQ title theme, arranged from the 1985 music. Its song data is at `$9000-$9354`. `$6906/$6907` publishes its length in jiffies. |
| [`src/sound.s`](../src/sound.s) | `$6D00-$70FB` | 27904 start; 27907 stop; 27910 level-up jingle; 27913 crash jingle; 27918 explosion | Interrupt-driven sound during flight and the demo. 27916 is 1 while a jingle plays. |
| [`src/terrain.s`](../src/terrain.s) | `$7100-$7577` | 28928 draw a level | Stars, column heights, pads and shaded rock in about 0.07 seconds. In: level at 28931. Out: random bytes used at 28932/28933, pad heights at 28934-28938 (0 = dropped), pad columns at 28939-28943. |
| [`src/cavern.s`](../src/cavern.s) | `$7A20-$7BE3`, `$7580-$75E7` | 31264 add the cavern | Rock roof over the refuelling pad from level 6. Out: the row of the roof at 30082, 0 for none. Also the low-fuel alarm, which the sound module calls. |
| [`src/rng.s`](../src/rng.s) | `$7800-$7FFF` | 30720 collect; 30723 refill; 30732 wait | TOD/RNG collection, 1024-byte table at `$7C00`, and jiffy-clock delays. |
| [`src/mission.s`](../src/mission.s) | `$9400-$9B59` | 37888 card; 37891 ground; 37894 sunrise; 37897 ending | Mission screens, night and the marked pad. In: mission at 37900, 0 for none. Out: marked pad at 37901, 0 for none. |
| [`src/title.s`](../src/title.s) | `$8000-$83FD`, `$C080-$CFDA` | 32768 unpack; 32771 show; 32774 stop | Title picture, split screen, sprites, logo light and scroller. |

The `wait` call reads its delay count from address 679. For example,
`POKE 679,26:SYS 30732` waits about 26/60 of a second on both PAL and NTSC
because the KERNAL jiffy interrupt runs at 60 Hz.

## Variable cheat sheet

| Name | Meaning |
| --- | --- |
| `po` / `pp` | LEM Y / X; `e2` marks the X>=256 half. |
| `m2` / `hm` | Vertical / horizontal momentum. |
| `p` / `f` / `q` | LEM outline pointer / matching black fill / thrust-active flag. |
| `fe` / `fu` | Current fuel / fuel at the start of this round. |
| `px` / `pw` / `py` / `pb` | Pad left X, width in glyphs, Y, and point value. |
| `rf` / `rz` / `fx` / `fy` | Refuel-pad marker/index and its flag sprite position. |
| `pf` / `lz` / `xz` | Landing verdict centre, matched pad index, and off-pad crash marker. |
| `fm` / `fh` | `$D010` X-high masks for flags only / lander plus flags. |
| `tp` / `pt` / `bs` / `hs` | Turn points, session score, the old points bonus (always 0), high score. |
| `fb` | Fuel earned by a landing in the centre of the pad. |
| `nm` / `nf` / `cr` | LEMs remaining, game-over flag, crash-resolution flag. |
| `am` / `al` / `tx` / `ap` | Attract flag, target pad, target X, and descent phase. |
| `v` / `s` / `pn` | VIC base, SID base, sprite-pointer base. |
| `mi` / `om` / `cg` / `tg` | Mission 0-6, the one whose card was shown last, cargo weight, marked pad. |
| `up` / `ct` / `lo` / `lx` / `lw` / `sv` | Lifting off, the height at which line 460 leaves the loop, the pad's Y, X and X>=256 half, crew saved. |
| `rb` / `ri` | RNG-table base `$7C00` and next-byte index. |
| `df` | Difficulty, 0-250: 0 at level 1, 6 more for a landing, 3 less for a crash but at least `4*lv-4`. |

## Related docs

| Document | Use it for |
| --- | --- |
| [README.md](../README.md) | Controls, build commands, packaging, and memory map. |
| [feature-layering.md](feature-layering.md) | Capacity measurements, verification evidence, and design constraints. |
| [src/sound.s](../src/sound.s) | Jingles, ambience and the constants that set how loud the ambience is. |
| [src/terrain.s](../src/terrain.s) | Terrain generator and painter: height walk, pad placement, slopes, shading and craters. |
| [src/music.s](../src/music.s) | Title music implementation and tempo constants. |
| [src/rng.s](../src/rng.s) | Entropy collector, PRNG table, and jiffy wait implementation. |
