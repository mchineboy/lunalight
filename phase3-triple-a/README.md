# Phase 3: missions and an ending

The version in development. It began as an exact copy of [Phase 2](../phase2-2026/README.md)'s source and
aims at the top Commodore 64 games of the late 1980s.

- **Design:** [docs/missions.md](docs/missions.md)
- **Map of the BASIC source:** [docs/lunalight-bas.md](docs/lunalight-bas.md)
- **Why the game is built the way it is:** [Phase 2's layering notes](../phase2-2026/docs/feature-layering.md)

```bash
make                         # build/lunalight-blitz-full.prg, the game
make run                     # build and start it in VICE
make verify-blitz-gameplay   # terrain, motion and runtime checks
make verify-missions         # only the missions and the ending, flown by an autopilot
make verify-bank2-capacity   # the same with the free memory filled
make d64                     # build/lunalight.d64
```

The alternate compiler, MOSpeed, has run out of room: its version of the missions needs memory that the
screen uses, so `make mospeed` stops with an error. Phase 2 still builds with it.

It takes the compiler disk, the original sprites, the recorded reference flight and the bank-0 game from
`../phase2-2026`, which is locked.
