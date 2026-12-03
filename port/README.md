# KingLife: My Life as a King PC port (v1.1)

A native Windows build of *My Life as a King* (WiiWare, PAL, `WFCP`), made by **static
recompilation**: the game's PowerPC code is translated to C++ by
[WiiCompiled](https://github.com/patchzyy/Wiicompiled) and runs on its runtime (rendering through
aurora/Dawn: Direct3D 12, Vulkan or Metal). No emulator at runtime.

**No game files are in this repository.** You need your own dump of the WiiWare title
(00010001-57464350): the decrypted contents `00000000.app` to `00000009.app` and the DOL
(content `00000001.app`).

## Licence

Everything under `port/` is **GPL-3.0** (see `port/LICENSE`): it patches WiiCompiled (GPL-3.0) and
reuses the foreign-game patches of
[HarvestMoonAnimalParadeRecomp](https://github.com/RodoLy/HarvestMoonAnimalParadeRecomp) (GPL-3.0).
The decompilation in the rest of this repository keeps its own licence.

## What works (v1.1)

- Boots to the title screen, new game, prologue and play.
- Controls: any pad (Xbox Series, DualSense...) through SDL, keyboard, mouse as the pointer. The
  game reads the pad as a GameCube controller. The face buttons go by position, as on a Wii Classic
  Controller: right (Xbox B) confirms, bottom (Xbox A) cancels, left (Xbox X) calls Chime, top
  (Xbox Y) is the top view. Both axes of the right stick are turned around, so the view moves the
  way it is pushed. F10 opens the settings (bindings, graphics API, resolution...).
- Sound, 16:9 picture that keeps its shape in any window size or in full screen (black bars).
- **Frame rate of your choice** (new in v0.9; native 60 FPS since v0.2): F10 and the game's Options
  menu offer Auto (the highest the screen shows), 30 (the original), 60, 90 or 120 FPS, after a
  restart. The game logic runs at that rate with game, animations, cutscenes, effects, menus and music
  at their normal speed, without frame interpolation. `LIFEKING_FPS=<rate>` overrides the setting.
  It needs a patched copy of the data archive, the same for every rate, which `build.ps1` makes from
  your own content 2 into `port/lifeking-mod60` (see `docs/NOTES.md`).
- New in v1.1: the title screen ("Press A" blink, menu fades) and the demo run at the correct speed
  above 30 FPS.
- **Texture packs and texture dumps** (new in v1.1): F10 > Video > Textures chooses the active pack
  (live) and turns the PNG dump of the game's textures on or off. Folders and file names are in
  [`texture-pack.md`](texture-pack.md). The KingLife launcher can build a pack from your own game
  files with an AI upscaler.
- The game text is English only in v1.1 (the language choice is disabled).
- The app is called **KingLife** (`KingLife.exe`, blue crystal icon drawn by `tools/make_icon.py`); the
  window shows "KingLife <version>", written once in `runtime/include/lifeking_version.h`.

- **Add-on content (DLC)**: the 15 packs of the WiiWare DLC (title 00010005-77464350), from your own
  dump. Put its decrypted contents (`00000000.app`... with `0001000577464350.tmd` and `.tik`) in a
  folder and run `python port/tools/install_dlc.py <folder>`: it checks them against the TMD, copies
  them to `port/lifeking-data/dlc/` and makes their 60 FPS copies. `--remove` takes them out again.

Tip: leave F10's frame interpolation Off. It costs a lot on the render thread, and since the game's
logic is tied to its frames, it slowed the game and the music in heavy scenes (Chime, buildings).

F10 > Graphics also has (new in v0.5) "Field of view", "Max detail (LOD)" and "UI scale", one
slider per UI category, saved in the config and applied at once. A field of view above 100 % can put
the camera under the ground in some cutscenes.

New in v0.8 (shadows and title screen were already in the branch after v0.5):

- "Shadow resolution", "Shadow distance" and "Soft shadows" for the characters' shadows. The game
  starts on the title screen without the Wii strap screen or the save check window; the logo,
  copyright and title menu keep their 4:3 shape on the 16:9 picture; the "Purchase Add-on content"
  entries are gone (title menu and Chime); talk windows beside a speaker point their tail at the
  speaker at every UI scale.
- **Camera "Original" / "Modern"** (game Options menu, or F10 > Controllers > Camera; saved as
  `[camera] mode`). Modern: free turn around the king with the mouse (the window holds the mouse
  while you play; F10 and prompts let it go) or the right stick, look up to the sky, collision with
  the scenery and the ground, smooth zoom with the wheel or L2 / R2, objects at the sides kept when
  you look down from far. Cutscenes keep the game's camera. Code: `runtime/src/hle/lifeking_camera.cpp`.
- **Keyboard and mouse** next to the controller, on port 0 (`ApplyLifeKingKeyboardMouse` in
  `runtime/src/hle/input/pad.cpp`). Keys by position (AZERTY, QWERTY in brackets): Z Q S D (W A S D)
  walk, arrows D-pad, Space / Enter / E / left click confirm, Backspace / Esc / right click back,
  C Chime, Tab top view, A (Q) Start, Left Shift Z, 1 / 2 L / R, J / L and I / K camera. Esc opens
  the Options while the king walks and is Start in a scene that can be skipped; holding the right
  button 0.5 s also skips. Mouse in the menus (hover selects, click confirms, wheel moves), on the
  name keyboard and the building menu arrows (`runtime/src/hle/lifeking_menu_mouse.cpp` with
  `tools/menu_mouse.nut`, `keyboard_mouse.nut`, `build_menu_mouse.nut`); the top view cursor follows
  the mouse past the window edge; "Mouse camera speed" in F10 (`[camera] mouse_sensitivity`).
- **The game's Options menu** holds the F10 settings, in Controls, Display, Interface and Sound
  (`tools/options_menu.nut` replaces the game's `MenuOption` class in the patched scripts;
  `runtime/src/hle/lifeking_options.cpp`). View / Create on a pad open it while the king walks.
- **Controller hot-plug**: SDL's controller detection runs on its own thread, so a pad that connects
  (Bluetooth or USB) no longer freezes the game for seconds (aurora `lib/gamepad.cpp`).
- Sideways walking at the same speed as forward (the game's `_xMovementMax` 26 raised to 55, in the
  data patch).
- No crash when the Windows audio service is unavailable or restarts: the error handler lets
  Win32 error codes such as 0x6BA (RPC_S_SERVER_UNAVAILABLE) reach their own handler
  (`runtime/src/main.cpp`).

The script changes (60 FPS, Options menu, mouse in the menus) are written by
`tools/make_fps60_scripts.py` from your own game data into `port/lifeking-mod60`, which is never
committed.

## Building

Tools: .NET 8 SDK, CMake >= 3.25, Ninja, LLVM-MinGW (clang), Python 3.

```powershell
winget install Microsoft.DotNet.SDK.8 Kitware.CMake MartinStorsjo.LLVM-MinGW.UCRT
pip install ninja
```

Layout (all inside `port/`, ignored by git except `tools/`, `patches/`, `project/`):

```
port/
  Wiicompiled/          clone of WiiCompiled at 27ff3b0 + patches/*.patch
  lifeking-data/DATA/   the game's data (see below)
  lifeking-data/content/ the decrypted .app contents
  tools/  patches/  project/
```

1. WiiCompiled:
   ```powershell
   git clone https://github.com/patchzyy/Wiicompiled port/Wiicompiled
   cd port/Wiicompiled
   git checkout 27ff3b0
   git submodule update --init
   git apply ../patches/wiicompiled-lifeking.patch
   git -C aurora-main apply ../../patches/aurora-lifeking.patch
   mkdir projects/lifeking/native
   copy ../project/recomp.yml projects/lifeking/recomp.yml
   mkdir Assets/lifeking; copy <your 00000001.app> Assets/lifeking/main.dol
   dotnet build translator/src/Translator.Cli/Translator.Cli.csproj -c Release
   ```
2. The function map: `python tools/index_project.py` at the repository root writes
   `docs/index/functions.tsv`; turn it into `projects/lifeking/MAP.txt` (one `addr 0xADDR` line per
   function), see `docs/NOTES.md`.
3. Game data: copy the decrypted `.app` files to `port/lifeking-data/content/`, then extract the U8
   archives (content 2 first, then 3 to 8 on top) into `port/lifeking-data/DATA/files`:
   ```powershell
   python port/tools/u8extract.py port/lifeking-data/content/00000002.app port/lifeking-data/DATA/files
   ```
   and create `DATA/sys/boot.bin` (0x440 bytes starting with `WFCPGD`), `DATA/sys/bi2.bin` and a
   minimal `DATA/sys/fst.bin` (see `docs/NOTES.md`).
4. Build: `pwsh port/tools/build.ps1` (writes the layer, translates, builds `KingLife.exe` in
   `port/Wiicompiled/build/lifeking-native`, then the 60 FPS data patch).

Run `KingLife.exe` from its folder (`set LIFEKING_FPS=30` first for 30 FPS). The game data folder is found next to the build; it can also
be set in `%LOCALAPPDATA%\WiiCompiled\Config.toml` (`[paths] dvd_root`).

## How it was made

See `docs/NOTES.md` (sections "PC port strategy" and after): the SDK functions were named in the
decompilation (Dolphin's signature database, then alignment with Mario Kart Wii's map), WiiCompiled's
natives placed at this game's addresses (`tools/make_layer.py`, `tools/tables/`), and the runtime
completed for a WiiWare title (ES contents, ticket views, DVD-on-NAND, Bluetooth start-up wait,
GXSetDrawDone/GXWaitDrawDone, Classic Controller).
