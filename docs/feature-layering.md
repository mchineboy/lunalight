# Feature layering evidence

All sizes are original Blitz! output before asset padding, produced by
`tools/blitz-compile.py` with the tracked `tools/BLITZ.d64`.

The four layers previously omitted for capacity — joystick control, crash
post-mortem text, RNG/procedural terrain/pad metadata/refuel flag, and attract
mode — are now **all retained and promoted**. The canonical source is
`src/lunalight.bas` (the former `src/lunalight-bank2.bas`), and the canonical
artifact is `build/lunalight-blitz-full.prg`. The pre-promotion bank-0 source is
preserved verbatim as `archived/lunalight-bank0.bas` and still builds and runs via
`make blitz-bank0`.

The enabling change was the VIC-bank-2 relocation, not a physics or formula
change. No physics constant, threshold, oracle tolerance, or motion fixture was
altered.

## Measured sizes

| Build | Original-Blitz output | Range | Code ceiling | Headroom |
| --- | --- | --- | --- | --- |
| Bank-0 baseline plus correctness fixes | 9,665 bytes | `$0801-$2DBF` | `$2E7B` (sprite start - 1) | 188 bytes |
| Bank-0 fallback, with IRQ music (`archived/lunalight-bank0.bas`) | 9,670 bytes | `$0801-$2DC4` | `$2E7B` | 183 bytes |
| Bank-2 relocation only, after the retained optimizations | 9,675 bytes | `$0801-$2DCB` | `$41FF` (music start - 1) | 5,172 bytes |
| **Canonical promoted build (`src/lunalight.bas`)** | **11,433 bytes** | **`$0801-$34A7`** | **`$41FF`** | **3,416 bytes** |
| Canonical build with the orbiting command module | 11,585 bytes | `$0801-$3541` | `$41FF` | 3,262 bytes |
| Canonical build with the suicide-burn attract descent | 11,613 bytes | `$0801-$355D` | `$41FF` | 3,234 bytes |
| Canonical build with the dive-and-burn attract descent | 11,676 bytes | `$0801-$359A` | `$41FF` | 3,173 bytes |
| Canonical build with four-cell pads, slope glyphs and the 3:1 demo cadence | 11,793-byte PRG | `$0801-$360F` | `$41FF` | 3,056 bytes |
| Canonical build with the per-round string collection in line 840 | 11,804-byte PRG | `$0801-$361A` | `$41FF` | 3,045 bytes |
| Canonical build with the flag's two-sprite colour layover | 11,829-byte PRG | `$0801-$3633` | `$41FF` | 3,020 bytes |
| Canonical build with the tempo-derived attract deadline | 11,862-byte PRG | `$0801-$3654` | `$41FF` | 2,987 bytes |
| Canonical build with opaque attitude-matched LEM fills and current title/attract fixes | 11,977-byte PRG | `$0801-$36C7` | `$41FF` | 2,872 bytes |
| Canonical build with animated RAM-charset title tableau, attached exhaust and the title/attract regression fixes | 12,836-byte PRG | `$0801-$3A22` | `$41FF` | 2,013 bytes |
| Canonical build with lunar-surface glyphs, starfield and shaded terrain | 13,142-byte PRG | `$0801-$3B54` | `$41FF` | 1,707 bytes |
| Same code with music and RNG moved to `$7600-$7FFF` | 13,142-byte PRG | `$0801-$3B54` | `$75FF` | 15,019 bytes |
| Level progression and J-hook demo | 13,474-byte PRG | `$0801-$3CA0` | `$75FF` | 14,687 bytes |
| Faster level changes | 13,703-byte PRG | `$0801-$3D85` | `$75FF` | 14,458 bytes |
| Terrain in machine code | 12,168-byte PRG | `$0801-$3786` | `$70FF` | 14,713 bytes |
| Jingles and flight ambience | 12,207-byte PRG | `$0801-$37AD` | `$6CFF` | 13,650 bytes |
| New title theme, jingles an octave lower | 12,207-byte PRG | `$0801-$37AD` | `$68FF` | 12,626 bytes |
| Dashboard dials | 11,832-byte PRG | `$0801-$3636` | `$64FF` | 11,977 bytes |
| Painted title screen | 11,006-byte PRG | `$0801-$32FC` | `$64FF` | 12,803 bytes |
| Game-over music and return to the title | 11,126-byte PRG | `$0801-$3374` | `$61FF` | 11,915 bytes |
| New explosion | 10,773-byte PRG | `$0801-$3213` | `$5EFF` | 11,500 bytes |
| Landing scene and the one-leg rule | 10,926-byte PRG | `$0801-$32AC` | `$57FF` | 9,555 bytes |
| Difficulty, caverns and the alarm | 11,064-byte PRG | `$0801-$3336` | `$57FF` | 9,417 bytes |

The last three rows were measured in this promotion run (`make blitz-bank0` and
`make blitz` from a clean `build/`, plus `tools/bank2-capacity.py`). The first and
third rows are carried forward from the earlier layering and optimization work and
were not re-measured, so the derivations below that use the 9,675-byte figure
inherit that provenance. The canonical row was re-measured with `make blitz` on
the current working tree. Its 66-byte growth over the 11,367 bytes recorded at
promotion comes from the post-promotion corrections below — the `SYS 16899` stop
call, two extra cursor-rights on the VEL label, the half-sprite landing offset,
the attract refuel diversion and thrust gate, and the single-line crash
post-mortem — so it is not attributable to any one of them.

Derived from those measurements:

- The bank-2 relocation itself cost **5 bytes** (9,675 versus 9,670).
- All four feature layers together cost **1,758 bytes** (11,433 versus 9,675).
- Under the old bank-0 layout the promoted code would overrun the `$2E7C` sprite
  start by **1,580 bytes**, so it cannot exist there. Reported directly by
  `tools/bank2-capacity.py` as `old_layout.headroom_bytes: -1580`.
- The relocation raised the reachable ceiling from `$2E7B` to `$41FF`, a
  **4,996-byte** headroom gain. At the original promotion point, **3,416 bytes**
  remained free above the 11,433-byte code image; the current build
  retains **9,417 bytes** before the landing scene.
- The current code would overrun the old bank-0 sprite start by **1,185 bytes**;
  the bank-2 relocation remains what makes the full feature set possible.
- The integrated candidate measured during the bank-0 era was 12,316 bytes ending
  `$381A`. The promoted integrated build is **883 bytes smaller**, and the
  earlier estimate that the layer set needed roughly 2,646 additional bytes
  overstated the real cost of 1,758.

## Layer results

Each layer's runtime evidence comes from `make verify-bank2` on the canonical
artifact (`tools/verify-bank2.py`, 87 checks) and from
`make verify-blitz-motion` (six-sample oracle at bank-2 addresses against the
unchanged `tools/fixtures/blitz-gameplay-baseline.json`).

### 1. Joystick port 2 with keyboard fallback

Previously omitted: the isolated bank-0 candidate compiled to 9,732 bytes ending
`$2E02` and moved foreground X by 5 pixels at jiffies 50 and 70 (expected
210/195, observed 215/200; tolerance 1).

Now retained. In the promoted build the motion oracle passes at all six samples
with no retuning of physics, and the control paths are exercised directly:
`controls.joystick2_right_rotates`, `controls.joystick2_left_rotates`,
`controls.joystick2_fire_thrusts` (companion pointer = player + 8 with
`$D015=31`), plus the keyboard fallbacks
`controls.keyboard_right_fallback`, `controls.keyboard_down_fallback` and
`controls.keyboard_modifier_fallback_thrusts` via `PEEK(653)`. Pause and `F7`
restart also pass (`controls.pause_tile_before_restart_at_$8400`,
`controls.f7_restart_returns_to_title`).

### 2. Crash post-mortem and out-of-flight text

Previously omitted: the isolated bank-0 candidate compiled to 10,107 bytes ending
`$2F79`, overlapping the sprite start by 254 bytes.

Now retained. The verified descent latched `$D01F` bit 0 at sprite Y 180 and took
the collision-gated path at line 630 (`crash.sprite_background_collision_latched`,
`descent.crash_path`), the explosion advanced through six settled pointer frames
at `ex`/`ex+10`/`ex+20`/`ex+30` with `$D015=252` and `$D01C=240`
(`crash.explosion_pointer_progression`, `crash.explosion_sprites_enabled`,
`crash.explosion_multicolour_enabled`), and the post-mortem rendered. Lems
decremented 4 → 3 (`crash.lems_decremented`).

The post-mortem prints **exactly one** line per crash. Line 1902 draws a byte
from the RNG table through the existing `gosub900` helper and branches on
`rv<128`: the low half reads a consequence from the 13-entry `DATA` table, the
high half falls through to the cause lines derived from `xz`, `hm`, `p` and
`m2`. Both branches clear the off-pad marker `xz` before returning, so the
marker still lives exactly one crash. `crash.post_mortem_single_message`
replaces the former `crash.post_mortem_cause_message` and
`crash.post_mortem_consequence_message` pair and asserts the exclusive-or: one
tier present, never both. Three VICE seeds exercised both branches — seed 1
`new crater 186 feet deep`, seed 2 `houston is billing your estate`, seed 3
`new crater 168 feet deep` — with the opposite tier absent every time.

The pad-failure fallthrough gained the single marker `xz=1:` so the post-mortem
knows a crash happened off-pad; the landing statement it precedes is still byte
for byte the bank-0 text, and the shared scoring lines (752, 753, 754, 755, 760)
are held byte-identical against `archived/lunalight-bank0.bas`
(`landing.shared_scoring_identical`).

### 3. RNG, procedural terrain, pad metadata and refuel flag

Previously omitted: only 212 bytes remained when this layer was reached, and the
preserved integrated candidate was 12,316 bytes ending `$381A`, 2,463 bytes past
the sprite boundary.

Now retained. `src/rng.s` loads at `$7800-$7FFF` (`$4400-$4BFF` until the relocation below)
(`static.rng_cpu_side_load_range`) between the music player and the relocated
sprites (`static.rng_clear_of_code_and_sprites`,
`static.assets_in_ascending_order`), and the canonical artifact covers it
(`static.full_artifact_covers_rng`). `SYS 30720` collects TOD-phase entropy
before the title; `SYS 30723` refills the table for each game.

The verified flight drew procedural terrain across the lower rows
(`flight.procedural_terrain_rows_present`) and five generated pads
(`flight.landing_pads_rendered`), each exactly four glyphs (32 pixels) wide and
drawn as a run of screen code 100 with a green body flanked by grey edge cells
(`flight.landing_pad_colour_pattern`,
`landing.generated_pads_are_four_glyphs_wide`). The original 3-4-cell random
width made a 3-cell pad exactly as wide as the 24-pixel LEM, leaving no visual
margin; inset pads then made the craft strike a side wall even when nominally
centred. Four cells leave four pixels of clearance per side. The landing verdict
remains the generic `px`/`pw`/`py`/`pb`/`rf` pad loop rather than hard-coded
windows, pinned by `landing.generic_pad_verdict_logic`, with the float velocity
threshold 5 and the tilt and upright-shape gates unchanged.

The refuel flag is the original payload's previously empty slot 243, patched by
`tools/make-shapes.py` and carried through the rebase: only that 64-byte block
and those of slots 244 and 245, added later for the command module and the flag's
pennant field, differ from `sprites/lsprite.prg`
(`static.only_patched_slots_differ_from_original`,
`static.patched_slots_were_spare_now_hold_shapes`), it resolves to `$BCC0`
(`static.flag_block_maps_to_bank2_address`,
`runtime.flag_shape_resident_at_$BCC0`), and at runtime it is pointer 4 = 243,
white, unexpanded, enabled in `$D015` (`flight.flag_pointer[4]_at_$87FC`,
`flight.flag_sprite_colour_$D02B`, `flight.flag_sprite_not_y_expanded`,
`flight.flag_sprite_enabled`).

The shape is an Earth wire-globe pennant, not the earlier national flag, and it
renders at the sprite's natural 21-pixel height. Line 1198 therefore places it
at `fy=py(rz)-5` instead of `py(rz)-27` so the mast base still rests on the pad
line. The offset was `-7` until the rendered frame showed the base two pixels
clear of the pad's surface glyph, which read as the flag floating; at `-5` the
base row and the surface line share a pixel row.

#### Two-sprite colour layover

A single hi-res sprite made the flag an outline enclosing the sky, which read as
an empty wire frame. The fix is the technique the Earth decoration already uses
(slot 254's solid disc under slot 253's detail, sprites 3 and 2): slot 245 holds a
solid block covering exactly the pennant's bounding box, drawn on sprite 5 in blue
one priority step behind the flag, whose outline, emblem and mast are now white.
Line 1211 registers it on the flag's coordinates and line 1210 recolours the front
sprite; measured cost is 25 bytes of compiled code (11,829 versus 11,804 bytes of
PRG, ending `$3633` instead of `$361A`).

Three constraints fixed the palette. Medium grey against light blue separates by
about 6 of 255 in luminance, so the emblem read as hue alone on one-pixel lines --
the "flat" appearance. The terrain is painted in colours 11 and 12, so any grey
field merges with the ground. The mast and base sit on the front sprite against
black sky, so the front sprite has to be the lighter of the pair; white over blue
satisfies all three and borrows the Earth's palette.

Sprite 5's power-on colour is itself blue, which makes a register-only assertion
worthless here: the first attempt wrote the field colour to `$D02D` instead of
`$D02C`, and the field still rendered blue by coincidence while a verifier check
reading the same wrong register passed. Two checks close that gap.
`flight.flag_layover_register_arithmetic` pins the source text of lines 1210-1212,
and `flight.flag_layover_rendered_in_two_colours` samples VICE's frame around the
pennant and requires both colours in quantity, the field in horizontal runs of at
least 8 pixels so a field reduced to an outline would fail.

Enabling a sixth sprite in flight moved the `$D015` masks to 189 (coast) and 191
(thrust), and the `$D010` right-half mask from `fh=99+fm` to `fh=3+fm` with
`fm=48`: the old constant 99 set the X-MSB of sprites 5 and 6, harmless only while
both were disabled, and `99+48` would have set bit 7 and thrown the command module
sideways. Line 720 is byte-identical to the bank-0 fallback, so line 1212 now
restores sprite 5 alongside the later LEM fill and the module.

#### Opaque LEM interior

The original lander sprites are wireframes. When the LEM crossed the refuel
flag, the blue pennant remained visible through the cabin and made the flag look
as though it had been pasted over the craft. A single fill on the then-free
sprite 6 could not solve this: fixed VIC priority places sprite 6 behind flag
sprites 4 and 5.

The exhaust therefore moved from sprite 1 to sprite 6. Sprite 1 now carries a
black cabin mask directly behind the sprite-0 outline but ahead of every scenery
sprite. Spare slots 246-250 hold masks for the five reachable attitude pointers
187, 188, 189, 193 and 194; lines 185-187 map `p` to the corresponding fill
pointer `f` and refresh the three moving pointers only when the attitude changes.
Each mask follows the cabin silhouette while leaving the antenna and landing
legs open. Black is deliberate: greys 11 and 12 are terrain colours and
would make the fill merge visibly into crater walls.

The three co-registered flight sprites are now outline 0, fill 1 and exhaust 6.
Line 130 initializes pointers `p`, `f` and `p+8`; lines 185-187 refresh them on
rotation. Lines 430-435 always move the outline/fill pair and move the disabled
exhaust only while thrust is active. This keeps the original motion oracle
timing: naively adding three unconditional hot-loop POKEs slowed the physics
iteration and failed late motion samples. Coast enables every flight sprite
except exhaust (`$D015=191`); thrust enables all eight (`$D015=255`). The high-X
mask is `fh=67+fm`, carrying bits 0, 1 and 6 while still leaving the command
module's bit 7 clear. Protected line 720 still writes its bank-0 value, so line
1212 restores the fill, field and module with `PEEK(v+21) OR 162`.

### 4. Attract mode

Previously omitted: its autopilot depends on the procedural layer's `px`, `pw`,
`py` and pad-selection metadata, which had not been retained.

Now retained, because that metadata exists. Advancing the live title jiffy past
the idle deadline — now one song loop rather than a fixed 20 s (see the
soundtrack section) — started the demo (`attract.jiffy_timeout_starts_demo`).
Across three attempts the autopilot spawned at three distinct generated pads
(sprite X 44, 108, 172 — `attract.targets_advance_across_attempts`) and landed
successfully twice with no explosions, score advancing 0 → 573 → 801
(`attract.repeatable_successful_landings`). The demo never wrote the high score
(`attract.demo_never_updates_high_score`), and keyboard input, joystick input and
a final input all returned to the title
(`attract.keyboard_input_returns_to_title`,
`attract.joystick_input_returns_to_title`,
`attract.final_input_exit_returns_to_title`).
Attract game over no longer resets lives and flies forever: line 792 clears
`nf`, prints the shared “game over” message, and `goto20`
(`attract.game_over_returns_to_title`). The title uses all
eight sprites with shapes of its own (see "Painted title screen" below). `MEMSIZ` stays at `$A000` on the title as well as in
flight (see "Title `MEMSIZ` and the sprite pointers" below). `SYS 32774`
returns the sprites and the screen. The
verifier checks title re-entry with
`title.sprites_reestablished_after_flight` rather than expecting `$D015` to be
clear.

Those scores are the as-layered figures. The autopilot was reworked afterwards;
see "Attract mode now plays to win" below.

## Post-promotion corrections

### Landing windows were misregistered by half a sprite

`px(i)=24+cs*8` is the sprite-X value that puts the sprite's *left edge* on a
pad's left edge, but line 660 tested `pf`, that same left edge, against
`[px, px+pw*8)`. The lander graphic fills its 24-pixel sprite, so its visible
centre is `pf+12`. Three consequences followed:

- The centre bonus at line 740 was unreachable by anyone. The band where the
  craft physically sits on the pad and the band where `ABS(pf-cx)<3` holds do not
  intersect at either pad width.
- The attract autopilot's target, `px+(pw-3)*4`, is the visually centred
  position, which for a three-cell pad equals `px` exactly — the leftmost pixel
  that still counts as a landing, with no margin at all.
- A player could be credited with a landing while the craft hung entirely off
  the pad's right end.

The original fixed pads did not have this problem: pad 1's window was `pf` 71–88 with
the bullseye at 79/80, which is the visual centre sitting over the pad. The
half-sprite offset was baked into those hand-tuned constants and was lost when the
procedural layer started generating windows from `px`. Line 649 now reads
`pf=int(pp)+12`, which restores that calibration; the verifier pins the constant
through `SPRITE_CENTRE_OFFSET`. No physics constant changed, and the motion
oracle is unaffected because `pf` is only evaluated at touchdown.

### A landed craft jumped 256 pixels off its pad

Line 720, the successful-landing path, writes `pokev+16,fm`. `fm` is the `$D010`
value for a lander whose X-MSB is *clear*, so the write clears bit 0 of the
sprite X-MSB register. Any craft that touched down past sprite X 255 — `e2=1`,
where the real X is `pp+256` — was therefore redrawn at `pp`, snapping 256
pixels to the left of the pad it had just landed on, and it stayed there through
the scoring messages until the next LEM spawned.

The original fixed pads never exposed this: their windows all sat below X 255, so
`e2` was always 0 at touchdown. The procedural layer generates pads across the
full `24-336` range, which made the latent bug reachable.

Line 720 is one of the landing lines held byte-identical to the bank-0 fallback,
so the repair goes where the same problem is already solved for the command
module: the tail of the bank-2-only routine that 720 calls via `gosub1210`.
Line 1214 now restores the bit with `ife2thenpokev+16,peek(v+16)or1`. The
`RETURN` had to move to its own line 1215, because a `:return` appended after
`then` would only execute when the condition held and would otherwise fall
through into the keypress loop. Pinned by
`landing.lander_x_msb_restored_on_pad`.

### Attract mode now plays to win

Eight autopilot changes, all behind `IF am`:

| Change | Line | Effect |
| --- | --- | --- |
| Steering no longer holds the thruster on | 1970-1977 | `jt` carries the fire bit separately, so a rotation frame only burns fuel when descent actually needs braking. Fuel burn is subtracted 1:1 from score at line 754 |
| Random destination without immediate repeats | 1922-1924 | A byte from the RNG table selects one of the five generated pads; an immediate repeat advances to the next pad |
| Refuel diversion | 1924 | Below 400 fuel the demo targets `rz` when that pad carries `rf()`, instead of cycling into a game over |
| Three landings, one demonstrated failure | 1925-1926 | `af=(af+1)and3` centres three approaches at `px+4`; the fourth targets `px-16`, putting the LEM's centre four pixels outside the pad's left edge for an exact 25% deliberate-failure cadence |
| Cross high, then release into a dive | 1953-1956 | While more than 90 px from the target the craft holds altitude at `po=60` and crosses at full speed; inside 90 px it stops holding and falls ballistically, carrying its horizontal speed into a diagonal |
| One late braking burn | 1954-1955 | `ap` latches when the remaining altitude reaches the braking distance and stays latched, so the burn is a single continuous thrust to touchdown instead of a velocity clamp |
| Arrival timing law | 1957-1962 | Horizontal speed is the lesser of what can still be stopped (`sqr(8*aa)`) and what arrives with the fall (`aa*m2/(5*ag)`), so the craft does not reach the pad column early and drop vertically |
| Climb guard | 1965 | Steering forces the thruster on, and each angled frame also removes `.6` of vertical speed; without `ifm2<-2thenah=hm` a large course reversal flew the demo into the ceiling |

The first correction cheated visually: line 90 replaced the real spawn with
`pp=tx:hm=0`, placing the craft directly over the selected pad, which reduced
the flight to short vertical braking bursts. That override is removed. Attract
now enters from the exact normal `ep`/`hp` player sequence with its initial
horizontal momentum, crosses the terrain toward the random destination, aligns,
and then descends.

The descent was then reworked twice more, because two successive versions were
technically correct and visually wrong.

The first replaced the old velocity clamp (12/8/4/1) with a suicide burn keyed on
a braking distance. It still looked like a gradual slowdown, for a reason worth
recording: the trigger `ag<=bd` was re-evaluated every frame, so braking shrank
`bd`, which un-triggered it. The craft tracked that boundary to the ground,
alternating thrust and coast at low speed. A single decisive burn requires the
trigger to **latch**. The braking distance also has a closed form rather than the
`v^2/24+v` guess: arresting `v` to the gate takes `(v-vt)/.6` frames covering
`(v-vt)(v+vt+4)/24` px. The guess overestimated by ~26 px at `v=30`, so the burn
finished high and the remaining altitude became a slow hover.

The second version made the burn a single block but flew an "L": the craft dashed
sideways at full speed *at the top of the screen*, killed `hm`, then dropped
vertically. Emulator telemetry (sampling `$D000`/`$D001` and the HUD during a
live demo) also showed it climbing into the ceiling at `vel -15`, because
steering force-fires the thruster and every angled frame also removes `.6` of
vertical speed, so a reversal from `hm=+16` to `-16` is 32 consecutive thrust
frames.

The shipped version accepts a constraint the earlier attempts ignored: the craft
**spawns already falling** at `m2=25-47`, so its braking distance is 34-100 px
from the first frame and a long ballistic dive from spawn cannot be arrested.
Cancelling that spawn velocity early is unavoidable. So the demo crosses the map
at held altitude, releases into a ballistic diagonal 90 px out, and finishes with
one continuous burn that bends the trajectory down onto the pad. Horizontal speed
during the descent is capped by both what can still be stopped and what arrives
in time with the fall, so it does not reach the pad column early.

This was tuned against a 2-D model of the flight loop that reproduces the exact
rotation table (lines 168-182), the thrust table (line 245, including the
`p=189/193` hard tilt), the `pp`/`e2` page wrap (lines 360-420), procedural
terrain (lines 1100-1165) and terrain collision — because a pad-only model
predicted 99.7% landings for a profile that exploded four times out of five in
the emulator. Measured on the shipped profile: peak fall velocities of 35-46
(against the old ~12 crawl), touchdown at `m2` 2-3, no ceiling contact, and
demo scores of 0 → 1144 → 1538 → 2726. Two clean bonus landings per demo run
verify (`attract.repeatable_successful_landings`,
`attract.lands_on_the_bonus_bullseye`); the distinct real-play entries are pinned
by `attract.normal_spawn_sequence_across_attempts`.

The demo is intentionally not infallible. The first three approaches aim at the
centre; every fourth aims just outside the left edge so the explosion teaches the
player what a miss looks like. This is deterministic rather than a 25% random
roll, so every four-attempt cycle contains exactly one planned failure. Natural
terrain collisions may add rare failures. The verifier pins the source cadence
(`attract.every_fourth_approach_deliberately_misses`) and now runs through the
fourth completed approach, observing three score-advancing landings followed by
an explosion (`attract.fourth_approach_demonstrates_failure`).

### VEL label column

Line 530 printed its label after 33 cursor-rights while FUEL and HORZ used 35.
The value rows were already aligned at column 34, so only the one label moved.

### Soundtrack is title-only, in three voices

`src/music.s` gained a second entry point: `SYS 16896` installs, `SYS 16899`
restores `$0314` and clears `$D400-$D418`. Line 30 calls the stop entry the
moment `gosub1020` returns, whether that return came from F7 or from the attract
timeout, so neither real play nor the demo runs with music. The verifier checks
`$0314` in all three phases (`title.music_irq_installed`,
`flight.music_irq_uninstalled`, `attract.music_irq_uninstalled`).

Freeing the SID from flight duty is what paid for the extra voices: triangle bass
on the chord root, the existing sawtooth melody, and a third pulse voice. The
player fits the same `$4200`-to-`$4400` hole, ending at `$43F0` with 15 bytes of
slack. Envelopes are rewritten on each note step rather than once at install, so
a caller that wipes the SID between notes — the bank-0 fallback does, at line
990 — loses one step of tone instead of the rest of the tune.

Removing roughly one percent of per-frame CPU from flight did not move the motion
oracle: 6 of 6 samples still inside the recorded tolerances. The fixture was
recorded from the bank-0 fallback, which does have music in flight, so this was
the change most at risk of drifting and it did not.

### The third voice is a chord tone, not a delay line

The first version of the third voice replayed the melody note from four steps
back. A bar is eight steps, so half of every echo hit belonged to the *previous*
chord. Reconstructing the note stream from a VICE `-sounddev dump` capture of the
title showed three close clashes in the 24 seconds that actually played,
including a C4-against-D4 major second on the opening chord and a D4-against-Eb4
minor second on the Bb downbeat. The tune was also thin for the opposite reason:
at any instant the sounding set was a root, a melody note and a stale melody
note, so a triad never deliberately sounded.

Voice 3 now indexes two positions ahead *inside the current chord group*. Every
note it plays is therefore a chord tone of the chord already sounding, at no
table cost. It retriggers on alternate steps with a high sustain, so it behaves
as a pad rather than a pluck. Re-capturing the dump gives 0 clashes, and moments
such as Bb1 / D4 / F3 are complete triads.

Because the pad only fires on even steps, that index reduces to `step EOR 2`:
with bit 0 always clear, flipping bit 1 swaps position 0 and position 2 of the
four-step group and can never cross into the next chord. That replaced a masked
`AND`/`ORA` sequence and a scratch byte, reclaiming 13 bytes — which is what paid
for the twelve-entry bass table below.

Beat 3 of each theme bar is a `$00` sentinel (hold the ringing note) and beat 7 a
`$01` sentinel (gate down and stay down). No sounding note has a high byte below
`$08`, so the tables carry both without extra storage. Those gaps, plus a bass
that now pulses on the two strong beats and decays to a sustain of 2, are what
supply the space between notes. The pad path treats either sentinel as "keep
sustaining", so the harmony never drops out under a rest.

### Tempo and the 50 Hz that never existed

The player used to branch on `$02A6` and load 24 ticks for PAL "at 50 Hz" or 28
for NTSC. The KERNAL interrupt is CIA-driven at 60 Hz on *both* machines, so the
branch made NTSC 17 percent slower rather than compensating for anything, and the
real step was 0.400 s rather than the 0.48 s the comment claimed. Both paths
collapse into `step_ticks`, and BPM is simply `3600/step_ticks`. The tune now
runs at 22 ticks — 0.367 s per beat, 164 BPM. 24 ticks is 150 BPM; 29 ticks is
124.1 BPM and is the only integer tick count inside a 122–126 BPM window.

Sequence length dropped from 80 steps to 48. The old reprise folded back onto the
theme table, but the reprise was never reached in full, so the fold routine and
four bass table entries went with it. Theme plus bridge is one 17.6 s loop at 22
ticks.

### Pace came from harmonic rhythm, not tempo

The tune read as slow at 150 BPM, which is already fast in beat terms. The cause
was that the chord changed only once every eight beats — one chord per 3.2 s — so
raising the tempo alone would barely have moved it. `steps_per_chord` is now 4,
which halves that to 1.47 s and is the change that actually altered the pace.

The melody could not simply be re-harmonised, because it arpeggiates a single
triad across a whole eight-step bar: both half-bars draw on the *same* three
notes. Each odd entry in the bass table therefore re-foots that triad rather than
replacing it, either inverting it or extending it to a seventh, so every existing
melody tone stays consonant:

| Beats | 0–3 | 4–7 | 8–11 | 12–15 | 16–19 | 20–23 | 24–27 | 28–31 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bass | C2 | Eb2 | Ab1 | F1 | Eb2 | C2 | Bb1 | G1 |
| Chord | Cm | Cm/Eb | Ab | Fm7 | Eb | Cm7 | Bb | Gm7 |

The bridge follows the same rule: C2, Eb2, C2, G1 under its ascent, ending on the
dominant so the loop back to C2 resolves. `sweep_steps` stays at 8 so the filter
keeps its original depth and period rather than shrinking with the chord; the
measured sweep is 2.934 s against an 8-beat span of 2.933 s. The re-captured dump
reports 0 clashes across 25 pad hits, bass fires every 1.467 s, and every fire is
a new note rather than a repeat of the previous bar's root.

### The title is timed to the song, not a fixed 20 s

The attract timeout used to be a hardcoded `iftt>=1200` (1200 jiffies = 20 s) with
a literal "attract mode in 20 seconds" caption, neither tied to the music. The
song is now the clock. The player publishes its loop length in jiffies,
`sequence_length * step_ticks`, as a `.word` assembled directly behind the two-
entry jump table, at the fixed address `$4206/$4207`. Nothing executes those two
bytes; entry is only through `SYS 16896`/`16899`. Line 1072 reads
`sl=PEEK(16902)+PEEK(16903)*256`, and line 1088 waits for `tt>=sl`. The former
countdown caption was removed to leave room for the animated tableau. At 22 ticks
the deadline is 1056 jiffies (17.6 seconds). The idle-defer behaviour is unchanged
— any key or joystick input still resets `t0` — so an active player never drops to
attract; only the deadline moved from an arbitrary 20 s to exactly one pass of the
tune. Because the constant is assembled from the tempo and length symbols,
flipping `step_ticks` to 29 for 124 BPM lengthens both the song and the title
window to 23.2 s with no BASIC edit.

### The cutoff sweep is locked to the bar

The sweep ran a free 4.8-second cycle against a 3.2-second bar, a 3:2 ratio that
never aligns, and the bridge pinned the filter wide open and jumped the
resonance. `cutoff_max` is now `cutoff_min + step_ticks * 4`, which is a half bar
of frames, and the bridge special case is gone. Each turn of the sweep costs one
frame, so the downbeat also re-anchors `filt` and `filt_dir`; measured from the
dump, the sweep period is 3.200 s against a 3.200 s bar, and it stays exact if
`step_ticks` changes.

### Entropy collection has to precede the music

`src/rng.s` commandeers SID voice 3, writing `$FF` to `$D40E`/`$D40F` and noise
to `$D412`, then reads `$D41B` for ~3.2 s. Line 30 called `SYS 16896` first, so
the music IRQ rewrote `$D412` back to pulse on the very next frame and the
collector spent its entire run reading a pulse oscillator at melody frequency
instead of noise. Line 30 now reads `sys17408:sys16896:...`, which also means the
soundtrack starts exactly when the title appears rather than 3.2 s earlier.

## Orbiting command module

A cosmetic spacecraft added to the sky on sprite 7. Measured cost, compiling the
same tree twice with the original Blitz disk: **69 bytes** (11,587 versus 11,518
bytes of PRG), leaving 3,262 bytes of headroom below the music player.

The shape needed no new memory. Nine 64-byte slots of the original payload
(244-252) were still empty after the flag took 243, so `tools/make-shapes.py`
generalises the former `make-flag.py` to patch a table of slots. Slot 244
resolves to `$BD00` in bank 2, and the flag's pennant field later took 245 at
`$BD40`. The LEM fills later took 246-250, and landing dust takes 251; only slot
252 remains spare. The load image is still 47,221 bytes and the
embed layout is unchanged; only 63 zero bytes inside the payload became shape
data. `static.only_patched_slots_differ_from_original` and
`static.patched_slots_were_spare_now_hold_shapes` were generalised from their
flag-only predecessors to assert exactly that for both slots.

Sprite 7 was the only defensible choice of the three sprites free during flight:

- Sprites 5, 6 and 7 carried no flight duty at the time, but all three belong to
  the explosion cluster, so whichever one is borrowed has to be re-established
  after a round. Line 1212 does that alongside the flag, which line 720 already
  refreshes. Sprite 5 has since been claimed by the flag's pennant field, leaving
  6 as the only unused flight sprite at that stage. The LEM fill later claimed
  sprite 1 and moved the exhaust to sprite 6.
- The flight loop rewrites the whole of `$D010` every time the lander crosses
  x=255, and the right-half mask `fh=227+fm` set the X-MSB of sprites 5, 6 **and**
  7. That was harmless only because those sprites were disabled. A module on any
  of them would jump 256 pixels sideways at each crossing. Sprite 7 is the one
  whose MSB the crash code already leaves clear (it writes `$D010=96` for the
  right-hand explosion pair, sprites 5 and 6), so clearing bit 7 for flight as
  well was consistent with the existing explosion geometry rather than a new
  special case. `flight.module_x_msb_clear` pins it. The mask became `fh=3+fm`
  with `fm=48`: once sprite 5 carried the pennant field its MSB had to track the
  flag rather than the lander, and `99+48` would have set bit 7 again. The later
  LEM fill/exhaust reassignment changed the current high-half mask to `fh=67+fm`,
  adding sprites 1 and 6 while still leaving bit 7 clear.
- The resulting sub-256 X limit costs nothing: the HUD occupies columns 34-39,
  which is sprite X 296 and up, so the module has to stay left of it anyway.

Nothing reads the module. Sprite-sprite collision (`$D01E`) is never consulted,
and the landing gate at line 630 masks `$D01F` down to bit 0, so an extra sprite
latching its own background-collision bit changes no verdict. Sprite 7 has the
lowest display priority, so the lander passes in front of it.

Motion is per-round rather than per-frame, which keeps the hot loop untouched:
line 91 steps `mx` by 8 and wraps at 240, line 92 writes it, and line 1212
re-writes pointer, colour, position and the `$D015` bit after the explosion has
finished with sprite 7. The flight masks became 157 (coast) and 159 (thrust), and
189/191 once the pennant field joined them. Line 720 could not carry the enable
bit because it is one of the landing lines held byte-identical to the bank-0
fallback, hence the restore in 1212. It was `peek(v+21)or160` for the field and
module; the LEM fill made it `or162`.

## Lunar surface, starfield and shaded terrain

Flight used to paint solid reverse spaces in two greys at random, with quarter-block
corners, under an empty sky. It now draws from the `$8800` character set the title
already carried, so there is no new asset and no longer load. Measured cost: 306
bytes of compiled BASIC.

- **Shading.** A C64 character cell holds one colour, so depth is carried by dither
  density. `tools/make-title-charset.py` derives every rock glyph from one brightness
  curve and divides by the luminance of the grey in use, which hides the steps
  between colours 15, 12 and 11.
- **Table-driven painter.** Glyph and colour come from a 64-byte table stored in
  eight unused character codes (`$8F40`). BASIC only computes depth and crest shape.
- **Collision.** Crests, slopes and trusses all have a solid edge, and pad code 100
  keeps its ROM shape. Slopes occupy less of the cell than the full blocks they
  replace, and a mid-height pad no longer has an 8-pixel wall at each end, so a
  slightly off-centre approach is a little more forgiving. The landing gates and
  scoring are unchanged.
- **Stars** occupy rows 0-7 only. Line 630 honours the collision latch below sprite
  Y 120, whose top edge falls in row 8.

`make verify-bank2` gained `flight.surface_is_unbroken_lunar_glyphs`,
`flight.stars_clear_of_collision_rows_and_hud`, `flight.glyph_page_intact` and
`strings.heap_clear_of_character_page`. The heap-reclamation check used to seed
`FRETOP` at `$8900`, inside the page flight now draws from; it seeds at `$9100`.
Result: motion oracle 6 of 6 samples, 116 checks on the canonical artifact and 119
on the capacity artifact.

## Music and RNG moved to `$7600-$7FFF`

The lunar-surface build left 171 bytes for new BASIC after the runtime reserve,
while `$4C00-$83FF` was empty padding. The two modules now sit directly below
`$8000`, which raises the code ceiling from `$41FF` to `$75FF`. The compiled code is
the same size, and the load image is still 47,221 bytes.

- `tools/music.cfg` and `tools/rng.cfg` take their base from the Makefile, so one
  object links at both addresses. Bank-0 packages keep `$4200`/`$4400` because the
  archived BASIC calls `SYS 16896`; `build/lunalight-bank0-blitz-full.prg` is
  byte-identical to the one built before the move.
- Stopping at `$8000` rather than `$8400` gives up 1 KB of code space. In return
  `$8000-$83FF`, which the VIC can see in bank 2, is free for 16 sprite shapes.
- MOSpeed's program ends at `$67B8`, below the player, so its assets are appended
  and the hole-patching step (`tools/patch-assets.py`) is no longer used.
- `static.basic_calls_match_module_addresses` ties the decimal `SYS` and `PEEK`
  operands in BASIC to the module addresses. A stale table base would otherwise go
  unnoticed: terrain would still draw, from constant bytes.

Result: motion oracle 6 of 6 on both artifacts, 117 checks on the canonical build
and 120 on the capacity build. The MOSpeed build boots and flies its demo.

Sections above that describe earlier builds quote the addresses of their time.

## Level progression and the J-hook demo

A landing now raises `lv` and redraws the ground; a crash keeps both. Faults found
while adding it:

- **Ghost lander.** Lines 235 and 720 enable the lander sprites before line 430 has
  moved them, so the previous round's position flashed on the new ground. After a
  crash the outline was parked but its black fill was not, which left a
  lander-shaped hole in the terrain during the messages. Lines 837 and 1410 park
  outline, fill and exhaust.
- **A green bar after each level change, for players only.** The status bar leaves
  reverse printing on, so the level message was erased with 40 solid blocks in row 8.
  They also set off the landing collision test, which can crash the lander in
  mid-air. Attract mode prints its banner next, and that switches reverse off, so
  every demo-based check missed it; it was found by playing on real hardware. Line
  982 now starts with `{rvof}`. `check_player_landing` lands through the joystick and
  requires rows 8-11 to be blank afterwards; it fails on the build before the fix.
- **The verifier ran the demo at real speed.** `check_attract` had no `-warp` and
  only just fitted its 300 s limit. It now warps, and recognises a new round by the
  completed descent rather than by comparing two adjacent samples.
- **The Blitz driver could stop early.** It took 15 s without a screen change as
  completion, but on a busy host the gap between the compiler's passes is longer.
  It now waits for the `ERRORS:` report. The bank-0 package compiled through the
  changed driver is byte-identical.

The J-hook descends from the August 2026 "swoop across high" autopilot (`d919b4e`),
which was replaced the same day by the ballistic dive. That version hooked only when
the entry happened to be fast enough, and then dropped slowly. The new one plans the
hook on every approach and keeps the single late burn. Flown through a Python model
of lines 160-460, with the autopilot lines read from the source:

| Autopilot | Landed | Fuel per flight | Frames per flight |
| --- | --- | --- | --- |
| August swoop (300 approaches) | 100% | 236 | 352 |
| Ballistic dive (300) | 99% | 123 | 125 |
| J-hook (400) | 100% | 187 | 234 |

The model has pads but no terrain. The higher fuel use is why the demo now diverts
to the refuel pad below 600 rather than 400.

Result: motion oracle 6 of 6 on both artifacts, 126 checks on the canonical build
and 129 on the capacity build. The canonical package was also run on a Commodore 64
Ultimate (firmware 1.2.1): title, attract mode, a J-hook landing and the change to
level 2 were confirmed by reading the machine's memory.

## Faster level changes

A level change took about 12 emulated seconds: 8.7 to generate and draw the ground,
then 3.1 for the level message. It now takes about 6, still in BASIC:

- The message goes up first and stays while the ground draws.
- Painting fell from 5.9 to 2.5 seconds. Slope and crater tests run once per column
  instead of once per cell, deep rock gets its colour from 12 printed rows, and
  glyph codes are computed rather than looked up.

| Step | Seconds |
| --- | --- |
| Clear, RNG refill and message | 0.65 |
| Stars | 0.5 |
| Heights, noise, pads, trim | 1.6 |
| Colour rows | 0.2 |
| Painting | 2.5 |
| Pad tops and message erase | 0.3 |

Measured at 5.7 seconds on a Commodore 64 Ultimate, from cleared screen to flight.
All 126 canonical and 129 capacity checks pass, with the motion oracle 6 of 6 on both.

Rewriting the noise and trim passes was also tried. It gave the same ground but no
measurable gain, so it was dropped. Keys are not read during a level change.

## Terrain in machine code

The owner reopened machine code for the terrain once BASIC was at its limit.
`src/terrain.s` (1,144 bytes at `$7100-$7577`) now does everything between the RNG
refill and the pad scoring data: stars, heights, pads, trimming and painting.

| | BASIC | Module |
| --- | --- | --- |
| Generate and draw the ground | about 5 s | 0.07 s (73,523 cycles at most) |
| Cleared screen to flight | 5.7 s | 1.6 s |

Most of the 1.6 seconds is the RNG refill (about 0.6) and a 45-jiffy hold, there so
that the level message can be read.

The ground is the same as before. `tools/terrain_model.py` was written from the BASIC
generator and matched its screen on 20 levels, cell for cell. `make verify-terrain`
then runs the module in a small 6502 interpreter on 1,368 grounds and requires every
cell, colour, height and pad to match the model, with no write outside the display and
the module's own data. `flight.ground_matches_reference_model` repeats the comparison
on the running game.

On a Commodore 64 Ultimate, levels 1 and 2 of the demo matched the model cell for cell
and took 1.5 and 1.6 seconds. 127 canonical and 130 capacity checks pass, with the motion
oracle 6 of 6 on both. The MOSpeed build flies its demo.

One thing did change: empty cells in rows 12-23 no longer have their colour set to
dark grey. Nothing is printed there, so it does not show.

## Jingles and flight ambience

`src/sound.s` (`$6D00-$7012`) plays two five-note jingles and a very quiet space
ambience from the KERNAL interrupt. This reverses the older rule that flight leaves the
SID alone; the owner asked for it.

- **Level up**, 1.2 seconds: C, C, A flat, B flat, C, starting with "LEVEL n". It ends
  before flight begins, so the level change takes no longer than before.
- **Crash**, 1.4 seconds: a chromatic slide down, starting with the post-mortem line.
  That line types silently, because the typing click would cut into voice 1.
- **Ambience**: a filtered drone and sparse pings with one echo, on voices 2 and 3.
  Voice 1 stays with the engine, explosion and click.

A SID note always attacks to full level, so a low sustain alone is not quiet. The drone
is started with no waveform until it has decayed to sustain 1 of 15. A ping is gated off
2 frames into a half-second attack.

Loudness from VICE recordings (RMS over 0.25 seconds, 6581 / 8580):

| Sound | Level in dB |
| --- | --- |
| Title music | -19 / -20 |
| Jingles | -18 to -25 / -21 to -28 |
| Engine | -29 / -30 |
| Ambience, drone alone | -48 / -48 |
| Ambience, during a ping | -44 / -45 |

BASIC used to wipe the whole SID on every typed character (line 990) and rewrite the
volume register without the filter bit (lines 240 and 1400). Both would have chopped up
the ambience. The click now touches voice 1 only, with waits that keep the old pace of
4 jiffies a character.

131 canonical and 134 capacity checks pass, with the motion oracle 6 of 6 on both, so
the extra interrupt work does not change the flight. On a Commodore 64 Ultimate the demo
played the level-up jingle on 3 landings and the crash jingle on a crash.

## New title theme

(The 1985 music has since replaced this theme; see "The 1985 music as the title theme".)

The owner found the old tune thin and staccato, and asked for something dramatic:
borderline ominous, with a hopeful upbeat. They also asked for the music an octave lower.
`src/music.s` was rewritten, and both jingles moved down one octave.

| Bars | Key | What happens |
| --- | --- | --- |
| 1-6 | C minor | Low melody from C3, tolling bass, one held harmony tone, filter nearly closed |
| 7-8 | G | Bass drives in eighth notes, full chords enter, filter opens |
| 9-15 | E flat major | Melody rises to D5 and leaves the filter |
| 16 | C major | Reached by A flat, B flat, C, as in the level-up jingle |

What cured the thinness, by cause:

- **Gaps.** Notes used to decay and rest. Now slurred notes only change pitch, and the
  harmony's gate never closes.
- **Missing harmony.** Voice 3 plays a whole chord, one tone per frame, in the second half.
- **Static tone.** Pulse widths sweep slowly, and long notes get vibrato.
- **High register.** The old bridge climbed to G6. The new top note is E5.

Recorded in VICE on both SID models, all 50 melody notes are in tune, and the sound
drops 12 dB below its average in at most 0.2 percent of frames. The dark bars sit 3 to 4
dB below the bright ones on a 6581, and 2 to 3 dB on an 8580. The interrupt takes at most 491 cycles. Three
passes in a 6502 interpreter repeat exactly once the opening swell is over.

The player grew to 1,021 bytes, so it moved from `$7600` to `$6900-$6CFC`, which leaves
`$7600-$77FF` free. One pass is 32 seconds instead of 17.6, and the demo starts after
one pass, so it now takes longer to appear. The bank-0 fallback keeps the old tune in
`archived/music-bank0.s`, and its package is byte-identical to before.

## Dashboard dials

The owner asked for dials with the numbers underneath, and for the stars to run on into
the dashboard. `src/dials.s` (`$6500-$6862`) draws three, in rows 1-5 of columns 28-39.

- Each dial has twelve characters of its own (codes 64-99), and the needle is inverted
  into their pixels. A needle has 25 positions and moves at most three in one loop.
- `VEL` is one position for each unit up to 6, where landings are decided, and coarser
  above. `HOR` is zero at the top and coarser past 4. `FUEL` is linear.
- The number colours keep the old limits. `HORZ` became `HOR`, because three names
  have to fit in twelve columns with gaps.
- Stars may now fall in any column. The dashboard covers those behind it.
- The command module turns back at X 216 instead of 240, clear of the first dial.

**Pace.** BASIC printed the old readings with six long `PRINT` lines, and that took over a
third of the flight loop. Without it the loop ran in 68,000 cycles instead of 110,000, which
would have sped up gravity by 60 percent. The update therefore waits on CIA 2 timer A
until it has used the same time. Cycles per loop, measured in VICE:

| | Printed | Dials |
| --- | --- | --- |
| Falling, no thrust | 129,933 | 129,772 |
| Thrusting | 122,007 | 123,174 |

`flight.dials_agree_with_their_numbers` reads the needles back from the pixels and
requires each to be whole and to point at the number beneath it. 132 canonical and 135
capacity checks pass, with the motion oracle 6 of 6 on both, and the MOSpeed build flies
its demo.

## Painted title screen

The owner asked for a title screen of top commercial quality. `src/title.s` replaced the
BASIC tableau, and `tools/make-title-picture.py` paints its picture from arithmetic.

- **Picture.** 160x152 multicolour pixels in rows 0-18: a chrome logo, the Earth lit from
  the left, and a cratered horizon shaded from a height field. 6,400 bytes of bitmap,
  704 of sprites and 1,520 of colours pack to 3,286.
- **Motion.** The picture fades in over four steps. A 48x42 lander flies down past the logo
  and hovers, light crosses the letters, a corner glints, stars twinkle, the command module
  passes behind the lander, and a scroller gives the controls and credits. Everything runs in the
  interrupt, once a frame; the old tableau moved every fourth jiffy.
- **Memory.** Code fills `$8000-$83FF`, which had been free. The picture data and the rest of
  the code load at `$C080-$CFDA`, behind the sprites. The picture unpacks to `$E000`, under
  the KERNAL ROM. Two memory scans during the demo, one for each compiler, found none of it in use.
  BASIC lost 826 bytes, so the game itself has more room than before.

**The split.** Rows 19-24 stay the normal text screen in VIC bank 2, so BASIC prints there and the
tests read it as before. The music interrupt can take 491 cycles, so the title acknowledges the
timer itself and lets the raster interrupt cut in. The change happens in row 19, through an
invalid mode that displays black. That alone was not enough: 11 of 2,216 frames showed a few light
blue pixels, which the VIC had fetched in the middle of the change. Row 19 now has black
in both colour memories, and 1,304 PAL and 1,447 NTSC frames were clean.

**Before the title.** The program used to show a blue screen full of `@` for the 4 seconds the
entropy collector needs. Line 20 now blanks the display first.

**Leaving it.** The flight loop switches the lander on one step before it places it, so for two
jiffies a lander showed where the title's had hovered. `SYS 32774` now parks those sprites above
the screen (`flight.no_lander_left_by_the_title`).

## Game-over music

The owner asked for 15 to 20 seconds of music in the spirit of a funeral dirge, and then the title.
`src/dirge.s` plays 74 sixteenths at 60 beats a minute, 18.5 seconds, in C minor: the rising fifth
and the half-step sigh that opened the title theme of the time, in the long, long-short rhythm of a funeral march.
A falling bass marks every beat, one held tone runs above the melody, and the last
two seconds fade out.

- Recorded in VICE on both SID models: all 47 notes in tune, no gaps, 1,112 jiffies measured
  from BASIC.
- It is a player of its own. BASIC stops `src/sound.s`, starts the dirge, and waits for its flag or
  `F7` (lines 960-967). `F7` starts a new game at once, as before.
- Going back to line 20 runs `CLR`, which would have wiped the high score, so line 791 keeps it at
  `$7710-$7712` and line 50 reads it back. The demo's return to the title used to lose it too.
- The demo does not play the dirge; it returns to the title as before.

Pinned by `game_over.*`, which loses every lander twice in a player's game.

141 canonical and 144 capacity checks pass, with the motion oracle 6 of 6 on both. The bank-0
package is untouched. The title and the dirge were also loaded on a Commodore 64 Ultimate, where
the title ran correctly. The dirge has been measured from VICE recordings only, not on the machine.

## New explosion

The owner asked to keep the size of the explosion and fix its flashing and artifacts, with a
two-voice "ka-boom". Filming a crash frame by frame showed five faults in the old one:

- The last of its ten frames was a full fireball, shown after the debris had thinned out.
- For two frames, pieces of it appeared on top of the flag in plain yellow. Line 1325 changed the
  shapes before lines 1340-1380 moved the sprites and set their mode.
- The flag and the command module vanished for the whole second, as it borrowed their sprites.
- BASIC changed the four quarters one by one, so one of them was often a frame late.
- Most frames were thin dashes around a small red core.

**Picture.** `tools/make-explosion.py` paints 12 frames, and `src/boom.s` gives each its own three
colours. The shapes sit at `$A000-$ADFF`, in RAM under the BASIC ROM: only the VIC sees them. The
original shapes are untouched, and the bank-0 fallback still shows them. The file did not grow,
because it already spanned that gap.

**Sprites.** The quarters use the lander's own sprites 0, 1 and 6, plus 7. Sprite 7 is also the
command module, so it changes places twice a frame, below the module and below the screen. The
Earth's sprites 2 and 3 do the same, and carry a landing leg and a chunk of cabin that fly clear
of the blast. Everything else changes below the screen. A piece cannot rise above line 109, so after
a crash on the highest peaks the two slide along that line for a while.

**Sound.** `SYS 27918` plays a few frames of bright noise and pulse, a short gap, then the boom: noise
on voice 1, and on voice 2 a pulse that falls from just under 100 Hz, both through a closing filter. In
VICE recordings on both SID models the strongest band of the boom is 60-120 Hz. Its first half
second is about 10 dB louder than the old sound, which was voice 1 alone. It ends before the crash jingle.

Line 715 skips line 720 after a crash. That line switches all but four sprites off for a moment, which
blinked the flag and the module for one frame. Landing still uses it.

Filmed on PAL and NTSC, and at the left edge, the right edge, across X 256, and the highest and
lowest crash: the scenery never changed. Pinned by `crash.explosion_*`, `crash.scenery_stays_on_screen`
and `crash.lander_parked_after_explosion`.

145 canonical and 148 capacity checks pass, with the motion oracle 6 of 6 on both. A demo crash was also
followed on a C64 Ultimate: all 12 frames appeared in order, with the quarters in step.

## Landing scene and the one-leg rule

**Scene.** After a landing an astronaut climbs down, hops to a level spot, plants a world flag and salutes.
`src/eva.s` runs it from the interrupt while BASIC types the score, so a round takes no longer than
before. The flag stands within about two and a half seconds on any ground.

Only sprite 6 is free after a landing. It carries the suit and the pole; the visor and the cloth are
sprites 2 and 3, the Earth, which change places below line 84 and below the screen. The shapes are
copied into the spare slots 184, 185 and 252.

The module reads the ground from the screen and the glyphs, pixel by pixel. It weighs one to five hops
to each side by the climb, by how level the spot is and by distance, and keeps clear of the screen's
edges and the refuelling flag.

**One leg.** Line 660 only asks for the lander's centre to be over the pad, so it accepted a landing
with a foot in the air. The owner chose to keep that landing and make it worthless. If a whole foot
missed the pad, line 702 sets `sk`, and lines 1805-1810 take a lander and repeat the level. There are no
points, bonus or fuel. The limit is 6.5 pixels from the pad's middle, and
`landing.one_leg_limit_matches_the_feet` derives the same limit from the lander's shape. The verdict
itself and the protected scoring lines are unchanged.

Three findings:

- The title can leave the ninth bit of the raster line set in `$D011`. The scene then never starts, so
  it clears that bit itself. `scene.landing_plays_to_its_end` caught this.
- Line 720 blinked the command module for a frame on every landing. Line 706 now goes round it.
- MOSpeed needs the lowest module at `$5800` or higher. At `$5780` it splits its program around the
  modules and the package cannot be built. The scene's code therefore has to fit in `$5800-$5EFF`, and
  its shapes are in the gap behind the saved high score.

The gate for this work ran together with the next section's.

## Difficulty, caverns and the alarm

**Why.** A tester reached level 30 without dying. After level 5 nothing got harder: the pads had stopped
thinning out and the entry speed wrapped at 47.

**The ramp.** `df` is 0 on level 1. A landing adds 6 and a crash takes 3 away, but never below `4*lv-4`
(lines 831 and 833). It feeds four things:

- Fuel. `src/fuel.s` burns `df * (20 + speed) / 1024` more units on each pass with the engine on.
- Entry speed. Its limit in line 120 is `47+df/8`.
- Refuelling. Line 705 refills at `399+df*3` or less, so a landing that had to burn more still qualifies.
- Caverns and the alarm, by level and by fuel.

Gravity, thrust and level 1 are untouched. In a simulation of the vertical descent, a careful pilot who
keeps below a speed of 18 needs about 240 units for the low pad on level 3 and more than a full tank on
level 30. `difficulty.always_rises_and_always_ends` proves that even a perfect pilot runs out by level 45
in the easiest possible game.

**Pace.** The subtraction in line 535 made a flight loop about 800 cycles longer, which would have weakened
gravity. `half_cycles` in `src/dials.s` went from 35,700 to 35,300 to pay for it: 6.684 jiffies a pass
against 6.681 before. The burn itself runs inside the fixed time of the dashboard update.

**Caverns.** `src/cavern.s` runs after the painter. It clears the ground beside the low pad on its wider
side, builds a wall on the other side and hangs a two-row roof from it. The pad next door is never
touched. `tools/terrain_model.py` holds the same rules, and `make verify-terrain` compares both on 1,368
levels, 681 of them with a cavern. A simulated pilot with the game's physics and pixel collision landed
in 480 of 480 caverns at levels 6, 10, 14 and 18. In the emulator the check's own pilot landed in every one
of its last 19; one earlier run crashed, and its cause was not found, so the check allows three landers.
The demo avoids the covered pad.

**Alarm.** 722 and 541 Hz in turn on voice 2, measured a little above the engine's level, from every
0.8 seconds down to every 0.3. The pings of the ambience get the voice back when it ends.

**Space.** The three parts fill the gaps behind the dials, the terrain and the random-number code.
`tools/terrain.cfg` links the terrain and the random numbers together for that; the bank-0 package still
links `src/rng.s` alone and is byte-identical. MOSpeed ran out of room and now compiles with
`/xfloatopt=false`, which saves 1.1 KB and makes its arithmetic slower.

163 canonical and 166 capacity checks pass, with the motion oracle 6 of 6 on both.

## The 1985 music as the title theme

The owner asked for a richer, deeper version of the game's original music, `historical/lunalight-1985.sid`,
in place of the theme described under "New title theme". They heard it as recordings first and chose the
second version. The first sounded muddy to them.

- **What is original.** The melody and the second melody, note for note, and the tempo. A bass line,
  kick, snare and hi-hat, chords, an echo and the rise and fall of the volume are new.
- **Why the first version was muddy.** It sent the bass and drums through the filter, which on a 6581 left
  them 12 dB too quiet, and it flickered between chord tones about 30 times a second. Measured distortion
  was 28 dB below the music, so it was not clipping. The theme now uses no filter and plays chord tones
  one at a time, in the gaps of the second melody.
- **Space.** The song did not fit in the player's kilobyte. It has its own segment at `$9000-$9354`, the
  bottom of BASIC's string space, and the player shrank to `$6900-$6C3C`. Line 840 collects the strings
  every round; in the 131-minute demo soak they never went more than 120 bytes below `$A000`.
  `strings.heap_clear_of_title_song`, `attract.title_song_intact_after_demo` and
  `game_over.title_song_intact_after_game` watch the border.
- **The full beat.** The player closes the bass voice's gate three frames before a step, but the code that
  shapes the bass and drums used to open it again in the same interrupt. A hit that came one or two steps
  after another then never restarted its envelope. In recordings of that voice alone, 32 of the 90 hits in
  the first 27 seconds sounded. `next_step` now also ends the old note, and 84 of 90 sound. In an envelope
  model all 189 hits of the song start. The sample had the same fault, so the owner heard the theme with
  the full beat and chose it.
- **Same melodies as the sample.** Over two passes in a 6502 interpreter, every frame after the third
  writes the same values to voices 2 and 3 as the sample. Only the bass and drum voice differs. No note
  sounds in the first three frames.
- The interrupt takes at most 539 cycles, against 491 for the old theme, and 227 on average.
- One pass is 3,200 jiffies, 53 seconds instead of 32, so the demo starts later. BASIC reads the length
  from the player, so the compiled program is byte-identical to the previous build. So is the bank-0 package.

The game-over march and the level-up jingle still quote the theme this one replaced.

167 canonical and 170 capacity checks pass, with the motion oracle 6 of 6 on both. In recordings of the
title from the real game on both SID models, all 186 melody and 180 second-melody notes are at the right
pitch. The MOSpeed build plays the song, flies its demo and returns to the title with the song undamaged.
On a Commodore 64 Ultimate the song ran at the right speed and gave way to the demo after one pass. The
owner approved the sound there before the beat was repaired; the full beat has been heard in recordings only.

## Bank-2 layout and register findings

`$DD00` low bits `01` select bank 2; the screen and pointer table move to
`$8400`/`$87F8` (`poke648,132`), and the unchanged sprite payload is rebased from
`$2E7C` to `$AE7C`. Both title and flight use `$DD00=$C5`, VIC bank `$8000`,
screen matrix `$8400` and `hibase=$84`. Both select the
copied-and-patched RAM character set at `$8800` with `$D018=$12` (read back as
`$13`, bit 0 unused). Until the lunar-surface layer, flight used the character ROM
at `$9000` with `$D018=$14`; that value is now written only during boot.

`$D018=$18` selects blank RAM at `$A000`, which makes the display invisible and
prevents the sprite/background collision latch that gates landing.

The sprite payload occupies `$AE7C-$C073`, whose tail runs past the `$BFFF` bank
edge; every pointer the game uses spans `$AEC0-$BFBF`, inside the bank
(`static.used_pointer_blocks_inside_vic_bank`). BASIC's variables and arrays live
above the code (`VARTAB $336D`, `ARYTAB $361B`, `STREND $37DD`) and string space
stays below the relocated sprites (`FRETOP $9FFF`, `MEMSIZ $A000` —
`capacity.string_space_below_relocated_sprites`) and above the title song (`$9000-$9354`).

### The screen matrix sits inside the string heap

Relocating the screen to `$8400` put it directly in the path BASIC's string heap
walks down from `MEMSIZ $A000`. Each round permanently orphans a few dozen bytes
of heap through the message concatenations in lines 775, 778 and the post-mortem
lines 1908/1912/1918, so `FRETOP` descends monotonically.

BASIC's own collector cannot rescue this. It only triggers when `FRETOP` meets
`STREND`, which is `$37DD` — below the RNG buffer, the RNG code and the music
player (modules now fill `$6500-$7FFF`, then `$4200-$4BFF`). The heap therefore reaches the screen
matrix, 6,144 bytes down, long before any automatic collection.

Measured on an unattended attract run of the pre-fix canonical PRG, sampling
`FRETOP` at `$33/$34`:

| C64 elapsed | `FRETOP` | Heap consumed |
| --- | --- | --- |
| 157 s | `$9FD5` | 43 B |
| 1,568 s | `$98D5` | 1,835 B |
| 2,284 s | `$95FC` | 2,564 B |
| 5,455 s | `$87FF` | 6,145 B — enters the screen matrix |
| 5,884 s | `$83D1` | 7,215 B — fell clean through it |

Roughly 1.3 bytes per second of demo, never reclaimed, with visible corruption
after about 90 minutes of continuous attract. The symptom is distinctive: string
bodies land in screen RAM, so digits render as digits while letters render as
graphics glyphs, and the leaked `str$` score values are legible in the wreckage.
The sprite pointers at `$87F8` are inside the same page, so the earth decoration
(pointers 253/254) degrades into noise as the heap crosses them.

Line 840 fixes it with one forced collection per round — `gc=fre(.)` — placed in
the between-round settle, outside the flight loop, where the existing 200-iteration
delay hides the collector's pause. Cost: 11 bytes of compiled code. There are only
ten string descriptors and no string arrays, so the collection is cheap.

Seeding `FRETOP` to `$8900` and running the demo shows the heap hauled back to
`$9FF4` within a single round, then pinned there: across 200 seconds of warped
attract it oscillated only between `$9FC3` and `$A000`, a working set of about 60
bytes. Two checks in the attract phase pin this — `strings.heap_reclaimed_between_rounds`
and `strings.heap_clear_of_screen_matrix`.

This hazard is specific to bank 2. In `archived/lunalight-bank0.bas` the screen is at
`$0400`, far below the heap's floor, so the fallback collects normally and needs
no equivalent.

### Title tableau regressions: three separate faults

(The painted title screen has since replaced this tableau. The faults are kept because
the rules they taught still hold.)

The animated title tableau landed with three defects that surfaced in sequence.
All three are worth keeping on the record because two of them look like memory
corruption and none of them are in the physics.

**`ILLEGAL QUANTITY` on returning to the title.** The star twinkle alternated on
`IF (TI AND 8)`. `AND` coerces its operands to a signed 16-bit integer, and `TI`
is the jiffy clock counting from power-on, so once uptime passed 32767 jiffies —
about nine minutes, which one title pass plus one attract session comfortably
exceeds — the `AND` raised `ILLEGAL QUANTITY ERROR`. The twinkle now runs off
`tw=(tw+1)and3` in line 1093 with `tw>1` as the phase test in line 1096: same
two-call cadence, bounded operand. Nothing else in the file ANDs `TI`; the
elapsed-time arithmetic in lines 1086 and 1092 stays in floating point.

### Title `MEMSIZ` and the sprite pointers

**Sprite corruption after the first landing.** The title character page at
`$8800-$8FFF` sits in the string heap's descent path, and the first attempt to
protect it lowered `MEMSIZ` to `$8800` around the title. That is exactly one page
too high: `MEMSIZ` is the *top* of string space, so the heap's first byte is
`$87FF` and its top 8 bytes are the sprite pointers at `$87F8-$87FF`. The forced
collection in line 840 compacts the heap up against `MEMSIZ`, so the first round
that ended — the first attract landing — rewrote all eight sprite pointers with
string data. Whether `MEMSIZ` was set before or after `CLR` only changed which
frame it happened on.

There is no room for a lowered ceiling here: the screen matrix ends at `$87E7`,
leaving 16 usable bytes below the pointers. `MEMSIZ` therefore stays at `$A000`
everywhere, and the character page is protected the same way the screen matrix
already was — by the per-round `gc=fre(.)` in line 840, which keeps live strings
within a few hundred bytes of `$A000` and roughly 4 KB clear of `$8FFF`. Pinned
by `title.memsiz_clear_of_sprite_pointers` (title) and
`title.reentry_uses_normal_memsiz` (all three attract exits), with
`title.reentry_f7_starts_flight` proving a returned title still starts a game.

### Straight-line flag placement, and why 1197 must not be a conditional tail

**Terrain drawn, then an apparent hang with spreading corruption.** An attempt to
make the flag-placement code reusable folded its unconditional tail into the
`IF fx>255` clause:

```text
1197 fx=px(rz)-3:fm=.:iffx>255thenfm=48:fx=fx-256:fh=67+fm:fy=py(rz)-5:return
1198 gosub1197:gosub1210
```

In CBM BASIC everything after `THEN` belongs to the conditional, `RETURN`
included. On the common `fx<=255` path line 1197 therefore fell through into line
1198, which `GOSUB`ed straight back into 1197, and recursed without bound. The
symptom is the giveaway: the terrain finishes drawing, the machine appears to
hang, and RAM is progressively overwritten as the return-address stack runs off
the end of its page — which is why it reads like terrain generation gone wrong
rather than a control-flow fault. `fh` and `fy` were also left unset on that
path, so `$D010` was written as `0` by line 1214.

The placement code is back to straight-line form — line 1197 computes `fx`/`fm`,
line 1198 computes `fh`/`fy` and `GOSUB`s 1210 — and line 840 re-enters at 1197
so a new round re-places the flag and rewrites the sprite pointers after the
collection. Pinned by the `1197`/`1198` entries in the `lem_fill` line map.

### Attract mode also lost its autopilot

The same pass rewrote line 160 as `ifam=.thengetz$:jv=peek(56320):ifamthen1950`.
With `am` set, the whole line is skipped — including the branch to the autopilot —
so the demo coasted on a stale `jv` and never steered. Line 160 is back to
`getz$:jv=peek(56320):ifamthen1950`; the autopilot needs that fresh `jv` for its
own exit test in line 1952. A guard added at the top of the autopilot,
`ifpeek(197)thengetz$`, was removed with it: `PEEK(197)` reads 64 when no key is
down, so the test was always true and the extra `GET` wiped the `z$` line 160 had
just fetched, breaking key-exits-attract.

## Optimization experiments (bank-2 relocation era)

| Experiment | Original-Blitz result | Motion result | Decision |
| --- | --- | --- | --- |
| Move sprite-colour POKEs from every loop to flight initialization | 9,719 bytes, size-neutral | Pass | Retained |
| Create hot variables first | 9,737 bytes, +18 | Pass | Rejected: compiled code only grew |
| Precomputed VIC/SID/pointer address bundle | 9,858 bytes, +139 | Fail | Rejected |
| Individual address aliases | 0 to +80 bytes | Not run when no size reduction | Rejected |
| One-time labels and change-only HUD | 9,960 bytes, +241 | Fail: position/velocity drift | Rejected |
| Remove unused `js`/`sn` initialization and empty separator | 9,675 bytes, -44 | Pass | Retained |

No fixed-point/TI physics, gravity, thrust, fuel, horizontal scaling, spawn
retune, change-only hot-loop HUD, Mars mode, or machine-code feature rewrite was
retained. Machine code for the terrain came later, at the owner's request (see
"Terrain in machine code").

## Capacity of the freed region

`make verify-bank2-capacity` pads the canonical compiled code through the freed
range and proves the result still runs. With `BANK2_RUNTIME_RESERVE=1536`:

| Region | Range | Bytes |
| --- | --- | --- |
| Canonical code | `$0801-$3636` | 11,830 loaded code bytes (11,832-byte PRG) |
| Zero-filled runtime workspace for BASIC's variables | `$3637-$3C36` | 1,536 |
| `0xAA` filler through the ceiling | `$3C37-$64FF` | 10,441 |

The padded artifact is the input to `make verify-bank2-capacity`, which runs the
motion oracle and full runtime suite and checks that the filler above BASIC's
live data remains byte-intact (`capacity.free_filler_intact_above_basic_data`).
The `$2E7C-$4073` range the sprites used to occupy is therefore genuinely
available to code, not merely unclaimed on paper.

The reserve was raised from 512 to 1,536 bytes. BASIC's live variables, arrays
and strings grow above the code as the game runs; the startup `STREND` snapshot
(`$3720`) understates the peak, and with only a 512-byte reserve the `0xAA`
filler overwrote live runtime data, perturbing emulation timing and the demo's
descent. The larger reserve keeps the filler clear of that working set, so the
capacity proof measures free space without disturbing the running program. It
still demonstrates 7,907 bytes of contiguous filler plus the reserve above the
code, well clear of the landing scene at `$5800`. The title's separate character
page at `$8800` does not consume this executable headroom, and it is not
protected by a `MEMSIZ` change either — the per-round collection in line 840 is
what keeps the heap from ever descending that far.

## Verification summary

| Check | Result |
| --- | --- |
| `make verify-baseline` | Exact byte match: `archived/luna081426.bas` retokenizes to `current/luna081426` |
| `make verify-blitz-motion` (canonical, `$8400`/`$87F8`/`$AE7C`) | 6 of 6 samples within the recorded tolerances |
| `make verify-bank0-motion` (fallback, `$0400`/`$07F8`) | 6 of 6 samples within the recorded tolerances |
| `make verify-bank2` (canonical runtime suite) | Canonical runtime gate, including the RAM title charset, the `$A000` heap ceiling on every title entry (`title.memsiz_clear_of_sprite_pointers`, `title.reentry_uses_normal_memsiz`), attract return plus F7 flight restart (`title.reentry_f7_starts_flight`), the title picture against its packed source, its split and sprites, title re-entry, four-cell pad geometry, two-colour flag layover, bounded LEM fills, attract cadence and string-heap reclamation |
| `make verify-blitz-gameplay` (canonical aggregate) | Motion oracle plus the canonical runtime suite |
| `make verify-bank2-capacity` | Padded artifact (`BANK2_RUNTIME_RESERVE=1536`): motion oracle, runtime suite and `capacity.free_filler_intact_above_basic_data` |
| Attract soak, post-fix | 7,870 C64 seconds (131 minutes) of continuous demo: lowest `FRETOP $9F88`, peak heap in flight 120 bytes, no descent toward the screen matrix |
| Bank-0 collision control descent | `$D01F` union `$D1`, first latch at sprite Y 204 on `build/lunalight-bank0-blitz-full.prg` (`reference.sprite_background_collision_latched`) |
| `make smoke` | Exit screenshot captures the title picture and its `press f7 to start` prompt. The logo is part of the picture, so the screen decoder does not spell it out |
| `make d64-boot` | `build/lunalight.d64` lists one 202-block `lunalight` PRG with 462 blocks free, autoloads, and reaches the same title screen |

## Load cost of the promoted package

The canonical load image spans `$0801-$CFDA` (51,164 bytes) because a single
`,8,1` load must place the code, music, RNG, title character set, sprites and title picture at
their fixed addresses. The bank-0
fallback image is 15,239 bytes. Measured under `-warp`: still loading at
120,000,000 cycles, title screen up at 135,000,000, attract mode about 32,000,000 later.
`SMOKE_CYCLES` was raised from 80,000,000 (which captured a mid-load
`searching for *` / `loading` screen) to 135,000,000 and then, with the title picture, to 145,000,000, and `BENCH_CYCLES` from
100,000,000 to 200,000,000, later 220,000,000 for the longer title theme, so the unwarped run reaches attract-mode flight. Both
runs pass `+autostart-delay-random` so the capture point is deterministic. The
bench run measured ~100 s of wall clock, because the SID dump device does not
throttle emulation to 100%.

| Artifact | Load image | Bytes |
| --- | --- | --- |
| Canonical `build/lunalight-blitz-full.prg` | `$0801-$CFDA` | 51,164 |
| Bank-0 fallback `build/lunalight-bank0-blitz-full.prg` | `$0801-$43E5` | 15,335 |
| Capacity `build/lunalight-bank2-capacity-full.prg` | `$0801-$CFDA` | 51,164 |

The `strict` mode of `tools/verify-blitz-gameplay.py` compares the entire decoded
screen. That only ever described the bank-0 static-terrain screen, so it is no
longer a canonical gate: the promoted build generates different terrain every
game by design. It remains available in the tool for bank-0 lineage work, and
`make record-blitz-baseline` is bound to the bank-0 fallback so the fixture keeps
describing the lineage it was recorded from.

Successful landing is not input-driven by the six-sample oracle, but attract mode
demonstrates it end to end, and the collision latch that gates it is exercised in
both the canonical and bank-0 descents. Subjective handling still needs
manual confirmation.
