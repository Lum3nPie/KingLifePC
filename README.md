# KingLife

**KingLife** is a native Windows port of *My Life as a King* (WiiWare, PAL, `WFCPGD`), the city-building
game from 2008. The port is a **static recompilation**, not an emulator: the game's PowerPC code is
translated to C++ by [WiiCompiled](https://github.com/patchzyy/Wiicompiled) and runs on its runtime,
with rendering through [aurora](https://github.com/encounter/aurora) (Direct3D 12 or Vulkan).

Current version: **1.2**.

> **No game files are in this repository, and none are distributed.** To build and play KingLife you
> need your own dump of the game (and of its add-on content, if you want it).

## Features

- **Frame rate of your choice** (new in v0.9; native 60 FPS since v0.2). F10 and the game's Options
  menu offer Auto (the highest rate the screen shows), 30 (the original), 60, 90 or 120 FPS, after a
  restart. Gameplay, animations, cutscenes, effects, menus and music keep their normal speed, without
  frame interpolation. In v1.1 the title screen ("Press A" blink, fades) and the demo also run at the
  correct speed above 30 FPS.
- **Texture packs and texture dumps** (new in v1.1). The port can replace the game's textures with
  PNG or DDS files (one folder for each pack, one active pack, changed live in F10 > Video >
  Textures), and it can write the game's textures to PNG files. See
  [`port/texture-pack.md`](port/texture-pack.md). No texture pack comes with the port. F6 turns the
  texture pack off and on again (new in v1.2).
- **Normal maps (test)** (new in v1.2). Buildings, ground, grass and character clothes get relief,
  lit by the game's sun: F10 > Video > Textures "Normal maps (test)" and one strength for each of
  the four groups, or F7 for on/off. The maps are `<name>_n.dds` (buildings), `_ng` (ground, roads),
  `_nv` (grass) and `_nc` (characters) files in the pack; the launcher's pack builder makes them
  (`port/tools/texpack/make_normal_maps.py`).
- **Launcher** (new in v1.1, in `launcher/`): it installs KingLife from your own dump (it compiles
  the game on your PC), adds the DLC, and builds an AI-upscaled texture pack from your own game
  files ("Texture packs" button). See [`launcher/README.md`](launcher/README.md).
- **English text.** The game text is English only in v1.2: the language choice is disabled.
- **Controllers.** Xbox, DualSense and other SDL pads, laid out by position like a Wii Classic
  Controller: right button (Xbox B) confirms, bottom (Xbox A) cancels, left (Xbox X) calls Chime,
  top (Xbox Y) is the top view. The right stick moves the view the way it is pushed. View / Create
  opens the Options while the king walks. Controllers can be plugged in or connected (Bluetooth) at
  any moment: the game does not freeze while a new one is detected (new in v0.8). F10 opens the
  settings (bindings, graphics API, resolution...).
- **Keyboard and mouse** (new in v0.8), always on next to the controller, so you can change at any
  moment. Keys go by position (AZERTY names, QWERTY in brackets):

  | Action | Keys and mouse |
  | --- | --- |
  | Walk | Z Q S D (W A S D) |
  | Confirm (A) | Space, Enter, E, left click |
  | Back (B) | Backspace, Esc, right click |
  | Chime | C |
  | Top view | Tab |
  | Skip a scene (Start) | A (Q), Esc, or hold the right button 0.5 s |
  | D-pad | Arrows |
  | Camera | Mouse (Modern camera), right button + move (Original camera), J / L and I / K |
  | Zoom | Mouse wheel (Modern camera) |
  | Z, L, R | Left Shift, 1, 2 (top row) |
  | Options | Esc while the king walks |

  In the menus the mouse selects the option under it, a click confirms and the wheel goes up and
  down; this also works on the name keyboard and on the arrows of the building menu. In the top view
  the cursor follows the mouse without stopping at the window edge. F10 > Controllers has
  "Mouse camera speed" (10-500 %).
- **Modern camera** (new in v0.8). Choose "Original" (the game's camera) or "Modern" in the game's
  Options menu or in F10 > Controllers > Camera. Modern turns freely around the king with the mouse
  (the window holds the mouse; F10 lets it go) or the right stick, looks up to the sky, does not go
  through walls or the ground, and zooms with the mouse wheel or L2 / R2. The view is wider when you
  look down from far, so nothing goes missing at the sides. Cutscenes always use the game's camera.
- **Options menu with the port's settings** (new in v0.8): the game's own Options menu shows the
  F10 settings in four groups (Controls, Display, Interface, Sound), applied at once.
- **16:9 picture** that keeps its shape in any window size or in full screen, with black bars.
- **Add-on content (DLC).** The 15 packs of the WiiWare DLC, installed from your own dump with
  `port/tools/install_dlc.py`.
- **Display settings in F10 > Graphics** (new in v0.5): field of view (75-150 %), "Max detail (LOD)"
  to keep far models at full detail, and "UI scale": one slider per part of the interface (clock,
  notifications, dialogue, system messages, keyboard, menus, help bar, titles, icons over
  characters, room banner), 50-100 %, each element staying in its corner or centre.
- **Character shadows** (new in v0.8): sharper shadows ("Shadow resolution" up to 8192), shadows
  that reach further ("Shadow distance" Near / Medium / Far, following the field of view) and
  "Soft shadows" from Off to 10 %, all in F10 > Graphics.
- **Straight to the title screen** (new in v0.8): no Wii strap screen, no "Checking Wii system
  memory" window, the logo and copyright drawn at their 4:3 shape on the 16:9 picture, the title
  menu centred between them, and no "Purchase Add-on content" entry (the Wii Shop is gone; add-on
  content comes from your own dump).
- **Fixes in v0.8**: the king walks sideways as fast as forward (the game's sideways limit was half),
  and the game no longer closes when the Windows audio service stops or restarts (RPC error
  0x6BA). Sound, and a native `KingLife.exe` with its own icon.

## What you need

- Windows (x64).
- Your own decrypted dump of the WiiWare title `00010001-57464350` (contents `00000000.app` to
  `00000009.app`). The DLC (`00010005-77464350`) is optional.
- To build: .NET 8 SDK, CMake 3.25 or later, Ninja, LLVM-MinGW (clang) and Python 3.

## Building and playing

The full steps (WiiCompiled clone and patches, game data layout, build script) are in
[`port/README.md`](port/README.md). In short:

1. Clone WiiCompiled into `port/Wiicompiled` at the pinned commit and apply `port/patches/`.
2. Put your decrypted contents in `port/lifeking-data/content/` and extract the game data.
3. Run `pwsh port/tools/build.ps1`. It builds `KingLife.exe` in
   `port/Wiicompiled/build/lifeking-native` and makes the 60 FPS data patch from your own files.
4. Optional: `python port/tools/install_dlc.py <folder with your DLC contents>`.
5. Start `KingLife.exe` from its folder.

## Repository layout

- `port/`: the PC port (WiiCompiled patches, recompiler project, build and data tools).
- `config/`, `src/`, `include/`: a decompilation of the game, built with
  [decomp-toolkit](https://github.com/encounter/decomp-toolkit). It is the reference used to name the
  game's functions for the port.
- `docs/NOTES.md`: the project notes (how the port was made, 60 FPS work, controller, DLC, UI scale,
  shadows, title screen, camera, keyboard and mouse).

## Licence

Everything under `port/` is **GPL-3.0** (see `port/LICENSE`), because it patches WiiCompiled
(GPL-3.0) and reuses the foreign-game patches of
[HarvestMoonAnimalParadeRecomp](https://github.com/RodoLy/HarvestMoonAnimalParadeRecomp) (GPL-3.0).
The rest of the repository comes from
[dtk-template](https://github.com/encounter/dtk-template) and keeps its CC0 licence (`LICENSE`).
*My Life as a King* belongs to its rights holders. This project is not affiliated with them.

## Credits

- [WiiCompiled](https://github.com/patchzyy/Wiicompiled): Wii static recompiler and runtime.
- [HarvestMoonAnimalParadeRecomp](https://github.com/RodoLy/HarvestMoonAnimalParadeRecomp):
  foreign-game support for the WiiCompiled runtime.
- [aurora](https://github.com/encounter/aurora): GX rendering layer (on Dawn) and SDL input.
- [decomp-toolkit](https://github.com/encounter/decomp-toolkit) and
  [dtk-template](https://github.com/encounter/dtk-template): the decompilation tooling.
- [Dolphin](https://github.com/dolphin-emu/dolphin): reference for the hardware and the SDK.
