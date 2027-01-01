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
make verify-bank2-capacity   # the same with the free memory filled
make d64                     # build/lunalight.d64
make mospeed                 # the alternate compiler's version
```

It takes the compiler disk, the original sprites, the recorded reference flight and the bank-0 game from
`../phase2-2026`, which is locked.
