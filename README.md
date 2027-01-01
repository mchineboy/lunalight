# lunalight

Commodore 64 lunar lander by Steven Hardison and Tyler Hardison
([MIT License](LICENSE)).

**[Download the latest release](https://github.com/mchineboy/lunalight/releases/latest)** · No build required

- **VICE:** [Download the ready-to-play PRG](https://github.com/mchineboy/lunalight/releases/latest/download/lunalight-blitz-full.prg), autostart it in VICE and press **F7** to begin.
- **Disk image:** [Download the D64](https://github.com/mchineboy/lunalight/releases/latest/download/lunalight-blitz.d64), mount it as drive 8, type `LOAD"*",8,1`, then `RUN`. Press **F7** at the title screen.

**Watch on YouTube**

- [How Lunalight evolved from 1985 to 2026](https://youtu.be/fSv5jpQ2jqM) (2:14) compares the original game with the updated version and shows all three landing outcomes.
- [Lunalight Flight School](https://youtu.be/MYLfIdBQM_I) (2:21) shows how to make a steady descent, brake late to save fuel, and cross a ridge to reach another pad.

![Lunalight title screen and attract-mode landing](phase2-2026/docs/lunalight-gameplay.gif)

## The three phases

| Folder | What it is | State |
| ------ | ---------- | ----- |
| [`phase1-original`](phase1-original/README.md) | Steven Hardison's complete 1985 game, on its original disk | Locked |
| [`phase2-2026`](phase2-2026/README.md) | The 2026 version, v1.5.000: painted title, the 1985 music as a full theme, shaded terrain, caverns, landing scene and rising difficulty | Locked |
| [`phase3-triple-a`](phase3-triple-a/README.md) | Missions and an ending, aimed at the top C64 games of the late 1980s | In development |

Each folder is a complete game. Phase 3 began as a copy of Phase 2's source and borrows four things
from it that never change: the Blitz! compiler disk, the original sprites, the recorded reference
flight and the oldest build, which the checks compare with.

```bash
make                 # build Phase 3
make run             # build and start Phase 3 in VICE
make verify          # check the locks, then run Phase 3's checks
make run-phase1      # start the 1985 game
make run-phase2      # build and start the 2026 version
make verify-locks    # prove that Phases 1 and 2 have not changed
```

`make phase2-TARGET` and `make phase3-TARGET` reach any target of a phase's own Makefile. You need
`petcat`, `x64sc` and `c1541` from VICE, `ca65` and `ld65` from cc65, and Python 3. Windows setup:
[docs/windows-setup.md](docs/windows-setup.md).

**How the lock works.** [`phases.sha256`](phases.sha256) lists the SHA-256 of every file in Phases 1 and 2.
`make verify-locks` and GitHub's checks fail if a file was changed, added or removed. GitHub also rebuilds
Phase 2 and compares it with [the released game](phase2-2026/release) byte for byte.

**Releases.** Tags `v1.*` build Phase 2. Tags `v2.*` build Phase 3 and are published as pre-releases, so the
download links above keep pointing at the finished 2026 version.

## License

Released under the [MIT License](LICENSE). Copyright (c) 1985 Steven Hardison;
copyright (c) 2026 Steven Hardison.
