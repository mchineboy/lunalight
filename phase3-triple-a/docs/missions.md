# Missions and the ending

Night has fallen on the Moon, the beacons are out and six crew are stranded. Relight the Moon and bring
them home. The campaign has six missions of three levels each.

![Mock-ups of the mission card, the night level, docking and the ending](missions-storyboard.png)

*Mock-ups assembled from Phase 2 screens before any of this was built. The finished screens differ in
detail.*

| Mission | Levels | Goal | New |
| ------- | ------ | ---- | --- |
| 1. Tranquility Base | 1-3 | Land on any pad | Nothing; it plays like Phase 2 |
| 2. Supply Run | 4-6 | Bring the cargo to the marked pad | One pad blinks; cargo burns extra fuel |
| 3. The Long Night | 7-9 | Light three beacons | Dark ground, lit pads |
| 4. Stranded | 10-12 | Rescue three crew | Land, lift off, dock with the command module |
| 5. Deep Rescue | 13-15 | Rescue the other three | The same, from inside a cavern |
| 6. Lunalight | 16-18 | Light the last beacon and get out | Night and cavern, then the final docking |

After level 18 comes the ending. Then the game flies on without missions until the fuel runs out.

## Rules

- Gravity, thrust, the landing limits and the one-leg rule are those of Phase 2.
- A landing on the wrong pad scores, but the level repeats. The difficulty still rises by 6, as for every
  landing, so it cannot be used to play forever.
- A landing within 3 pixels of the pad's centre earns 150 units of fuel and no extra points, up to a full tank.
- Finishing a mission gives a full tank and one more lander, up to four.
- A crash keeps the ground and the mission's progress, as in Phase 2.
- In mission 4 the marked pad is an open one. In mission 5, and on levels 17 and 18, it is the refuelling pad
  in the cavern. Docking fills the tank, and so does landing on level 16.
- A lift-off begins on fire. Falling back onto the pad gently is allowed; touching anything else is a crash,
  which costs a lander and repeats the level, landing included.
- This fuel, and the full tank for finishing missions 1-3, arrives before the game checks for an empty tank. A
  landing on the last drop, or running dry on the way up, does not end the game.
- The mission card and the lift-off both wait until fire has been let go; the lift-off also waits for the keyboard's thrust keys.
- The crew bring spare fuel: a lift-off starts with at least 500 units. After a crash on the way up the next
  lander has a full tank; landing twice on one tank left too little to finish.
- To dock, rise under the command module upright, within 12 pixels of its middle, no faster than 5 and
  drifting no more than 2. Reaching it faster or further off is a crash. Far to the side, nothing happens.
- The demo flies without missions.

## Where it lives

- `src/lunalight.bas`: the rules. Lines 830-832 and 3200-3290 follow a landing, 3000-3006 a touch during
  lift-off, 3100-3130 the docking, 3300-3314 the start of a mission, 3400-3412 the fuel a landing
  brings and 3600-3622 the ending.
- `src/mission.s` at `$9400`: the cards, the night, the marked pad, the sunrise and the ending's picture.
  It draws the ground by calling `src/terrain.s` and `src/cavern.s`, so the ground itself is unchanged.
- The marked pad blinks inside the dashboard's fixed time (`src/fuel.s` calls it), so the flight loop keeps
  its pace.

## Checks

`make verify-missions` compiles the game with a selectable first level and flies it with an autopilot: the
card with fire held, landings and a lift-off without fuel, a soft fall back onto the pad, the
wrong pad and the right one, the night and its beacon, a crash on the way up, a docking, a rescue out of a
cavern, the ending and the level after it.
