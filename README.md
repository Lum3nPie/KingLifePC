# KingLife

**KingLife** is a native Windows port of *My Life as a King* (WiiWare, PAL, title `WFCPGD`), the
city-building game from 2008. The port is a **static recompilation**, not an emulator: the game's
PowerPC code is translated to C++ by [WiiCompiled](https://github.com/patchzyy/Wiicompiled) and runs on
its runtime. Rendering goes through [aurora](https://github.com/encounter/aurora) on Dawn
(Direct3D 12 or Vulkan).

Latest tag: **v1.2**. The current version is **1.5** (1.3, 1.4 and 1.5 have no tag). Features marked *(in development)* are
in the patches of this branch but not yet in a tagged version. Features marked *(test)* can change.

> [!IMPORTANT]
> **No game files are in this repository, and none are distributed.** This includes the game code,
> the game data, the add-on content and any texture pack made from the game's textures. To build and
> play KingLife you must use **your own dump** of the game that you own (and of its add-on content,
> if you want it). The launcher and the build tools make everything on your PC from your dump.

## Features

### Controls

- **Controllers.** Xbox, DualSense and other SDL pads, laid out by position like the Wii Classic
  Controller: right button (Xbox B) confirms, bottom (Xbox A) cancels, left (Xbox X) calls Chime,
  top (Xbox Y) opens the top view. The right stick moves the camera. You can connect a controller
  (USB or Bluetooth) at any time; the game does not freeze while it finds the new pad.
- **Keyboard and mouse**, always on next to the controller. Keys go by position (AZERTY names,
  QWERTY in brackets):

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
  | First person on / off | V |

- **Mouse in the menus.** The option under the mouse is selected, a click confirms and the wheel
  scrolls. This also works on the name keyboard and on the arrows of the building menu. In the top
  view the cursor follows the mouse.
- **Modern camera.** "Original" (the game's camera) or "Modern": it turns freely around the king
  with the mouse or the right stick, does not go through walls or the ground, and zooms with the
  mouse wheel or L2 / R2. Cutscenes always use the game's camera.
- **First person.** V (or F10 > Controls > First person) puts the view in the king's eyes while he
  walks: the mouse or the right stick looks around, R3 or a middle click looks level again. Look down
  to see your own body and feet. The king is a little self-aware: look at your feet or at the sky for a
  moment, or walk into a wall, and he says a word about it. Options: look speed, show own body,
  self-aware comments. Talks, cutscenes, building views and the top view keep the game's camera.
  Off by default.

### Picture and performance

- **16:9 picture** that keeps its shape in any window size or in full screen (black bars). The title
  screen logo and copyright keep their 4:3 shape.
- **Native 60 to 120 FPS.** Frame rate Auto (the refresh rate of your display), 30 (the original),
  60, 90 or 120 FPS, applied at the next start. Gameplay, animations, cutscenes, effects, menus and
  music keep their normal speed. There is no frame interpolation.
- **Field of view** (75-150 %), **max detail (LOD)** for far models, and **character shadows** with
  higher resolution (up to 8192), longer reach and soft edges.
- **Picture settings** *(in development)*: gamma, contrast and saturation, in SDR and HDR, with every
  graphics API. At the default values the picture does not change.
- **HDR output (test)** *(in development)*: HDR10 (PQ, Rec.2020, 10-bit) or scRGB, with peak
  brightness, paper white and highlight expansion. Off, On, or Auto (on when Windows HDR is on). HDR
  needs the Direct3D 12 graphics API; with Vulkan the picture stays SDR.
- **Anti-aliasing and ambient occlusion (test)** *(in development)*: MSAA 4x (applied at the next
  start), SMAA (edge smoothing filter, a port of SMAA 1x "High"; menus and text stay sharp), and SSAO
  with strength, radius and softness. Menus and text are not darkened; characters keep a small radius (no dark patch at the feet).
  With cel shading on, SSAO is worked out at about 1080 lines to save GPU time; Full resolution
  (off by default) uses the full internal resolution (finer, no dotted look, slower).
- **Picture effects (test)** *(in development)*, in F10 > Effects, all off by default:
  - **Colour grading**: exposure, temperature, tint, vibrance, shadows, highlights and film contrast,
    six looks (Neutral, Warm storybook, Golden hour, Cool morning, Vivid, Soft film), and colour
    look-up tables (LUT strip PNGs, 1024x32 or 4096x64 as made for ReShade) put in the `luts` folder
    next to `Config.toml`. Menus and text are not graded unless you choose to.
  - **Sharpening**: AMD FidelityFX CAS (contrast adaptive sharpening), 0-100 %; menus and text stay
    as they are unless you choose to sharpen them too.
  - **Depth of field**: blurs what is far from the focus (auto focus on the centre of the screen, or a
    fixed distance), with strength, focus range and an optional near blur. **Tilt-shift** mode blurs the
    top and bottom of the picture for a miniature look (centre and width of the sharp band). Menus and
    text stay sharp.
  - **Bloom**: soft glow around the sky, the sun and bright walls (strength, threshold, radius). Menus and
    text do not glow.
  - **Contact shadows**: small sharp shadows from the sun where the game's own shadows miss them (feet,
    objects on tables, corners, door niches). Strength and length; characters always cast short ones. Smooth (off by default) blurs
    them a little, so they do not look dotted.
  - **Sun rays**: shafts of light from the bright sky, from the sun disc drawn in the sky (strength, length).
  - **Upscaling: AMD FSR 1** (EASU + RCAS sharpening, MIT): when Display > Resolution is lower than the
    window (for example Native 1x or 2x on a 4K screen), a sharper upscale than the plain scaler.
  - **Upscaling: NVIDIA DLSS, AMD FSR 3.1, AMD FSR 4, Intel XeSS** *(test)*: temporal upscalers, also
    anti-aliasing. Effects > Upscaling > Mode sets the render size from the window size, like modern
    games: Native AA (DLAA), Ultra Quality, Quality, Balanced, Performance, Ultra Performance (Display >
    Resolution is then not used). They need Direct3D 12 (Display > Graphics API). The game's menus and
    text are put back from the plain upscale, so they do not smear. Motion comes from the depth and the
    game camera: animated characters have no motion of their own; a ghosting fix puts the current
    picture back on moving characters. With Storybook (cel shading), the outlines are drawn after the
    upscaler so they keep their detail, follow the fades, depth of field and sun rays, and do not ghost.
    DLSS: NVIDIA RTX GPU, "DLSS model" K (DLSS 4), L or M (DLSS 4.5). FSR 4: Radeon RX 9000 only (on
    other GPUs the status line says it is not offered; use FSR 3.1). F10 shows what runs.
    **The upscaler DLLs are not in this repository and not in the release** (their licences allow
    binary distribution only). Put them in an `upscalers` folder next to `KingLife.exe`; the future
    launcher/installer will ask whether to download them:
    - DLSS: `sl.interposer.dll`, `sl.common.dll`, `sl.dlss.dll`, `nvngx_dlss.dll` (NVIDIA Streamline SDK
      v2.14.16, `bin/x64`).
    - FSR 3.1 / FSR 4: `amd_fidelityfx_loader_dx12.dll`, `amd_fidelityfx_upscaler_dx12.dll` (AMD
      FidelityFX SDK).
    - XeSS: `libxess.dll` (Intel XeSS SDK 3.0.2, `bin`).
  - **DLSS Frame Generation** *(test)*: with DLSS, Effects > Upscaling > Frame generation: Off, 2x, 3x,
    4x, Match the screen (game FPS x N = the refresh rate, for example 60 FPS on 240 Hz = 4x; the game
    keeps its own FPS and speed), NVIDIA dynamic (DLSS picks N; it can lower the game's FPS). RTX 40 or 50
    (3x and more: RTX 50), Hardware-accelerated GPU scheduling on. It needs GPU time: if the game falls
    below its FPS (it then runs slower), use a lower DLSS mode (Quality in place of DLAA at 4K). Off in
    menus. Extra DLLs from the same Streamline `bin/x64`: `sl.dlss_g.dll`, `nvngx_dlssg.dll`,
    `sl.reflex.dll`, `sl.pcl.dll`. The old Frame interpolation option is removed.
  - **Variable refresh rate (VRR)** *(test)*: the "VRR (G-SYNC / FreeSync)" box next to VSync presents without waiting for the retrace
    (tearing allowed) so G-SYNC or FreeSync can follow the game. Turn on G-SYNC for windowed and full
    screen in the NVIDIA driver.
- **Photo mode (test)** *(in development)*: **F12** hides the game's menus and text and blocks the game
  controls (a small panel shows the options; Esc or F12 leaves). **F11** saves the picture, with every
  effect and without the F10 menu or the panel, as a PNG in the `screenshots` folder next to
  `Config.toml`. The game is not paused.
- **Cel shading (test)** *(in development)*: flat brightness bands and dark outlines, with a
  "Storybook" look (pencil lines, hatching, paper, watercolour). F8 turns it on
  and off. Menus and text boxes can stay as they are.

### Textures

- **Texture packs.** The port can replace the game's textures with PNG or DDS files (one folder for
  each pack, one active pack, changed live), and it can dump the game's textures to PNG files.
  F6 turns the active pack off and on. See [`port/texture-pack.md`](port/texture-pack.md).
- **Pack builder.** The launcher's "Texture packs" window makes an AI-upscaled pack from **your own**
  game files, on your PC. The upscaler is downloaded on your PC when you start a build.
- **Normal maps (test).** Buildings, ground, roads, grass and character clothes get relief, lit by
  the game's sun. One strength for each group; F7 turns them on and off. The pack builder makes the
  maps (`port/tools/texpack/make_normal_maps.py`).

### Game content and text

- **Add-on content (DLC).** The 15 packs of the WiiWare add-on content, installed from your own
  dump (launcher, or `port/tools/install_dlc.py`). The Wii Shop entries are removed from the menus.
  At **New Game**, a window lets you choose the add-on content of the new kingdom: Outfits, Quests
  and places, Tribes (each On or Off). Each save keeps its own choice, and the save slots show it
  ("DLC: All", "DLC: Off" or the groups that are on).
- **Up to 100 save slots.** The save list scrolls (3 rows on screen) and shows the newest save
  first. New Game puts a free slot at the top. Slots 1-3 stay in `ARCH.SAV` as before; slots 4-100
  are noted in `LKSLOTS.SAV` and saved in `DAT3.SAV` to `DAT99.SAV`, in the same save folder.
  Your old saves stay as they are and load as before. No delete in the list yet.
- **Language selection** *(in development)*: English, plus every text pack that is installed, in F10
  and in the game's Options menu (applied at the next start). Text packs are made by
  `port/tools/make_lang_packs.py` from translated text tables.
- **French translation** *(in development)*: a French translation of the game text (gameplay and
  story) is in progress. Its text pack is not in this repository yet, and the launcher does not
  install text packs yet.
- **Straight to the title screen**: no Wii strap screen and no "Checking Wii system memory" window.

### Settings and extras

- **F10 settings window.** Pages: Display, Picture, World and shadows, Textures, Cel shading,
  Controls, Audio, Interface and Debug. It has the key bindings, resolution, graphics API, frame
  rate, the size of the F10 window itself, and a **UI scale** for each part of the game's interface
  (clock, dialogue, menus, help bar...), with each element kept in its corner. Settings are saved in
  `Config.toml`.
- **The game's Options menu** also shows the port's settings, in four groups (Controls, Display,
  Interface, Sound).
- **Discord status** *(in development)*: shows the chapter and the day of your game (for example
  "Chapter 2 / Day 37"), or "On the title screen". It talks only to the Discord app on your PC (no
  account, no token, nothing else on the network). F10 > Interface > Discord, or `[discord] enabled`
  in `Config.toml`, turns it off.
- **Launcher** (in [`launcher/`](launcher/README.md)). It checks your dump (a `.wad` or extracted
  contents of the PAL title, version 1), translates and compiles `KingLife.exe` **on your PC**,
  installs the game in portable mode, adds or removes the add-on content, edits the settings and
  builds texture packs. Interface in English and French. The launcher package holds no game code and
  no game data.

## What you need

- Windows (x64).
- Your own decrypted dump of the WiiWare title `00010001-57464350` (contents `00000000.app` to
  `00000009.app`), or its `.wad`. The add-on content (`00010005-77464350`) is optional.
- To build without the launcher: .NET 8 SDK, CMake 3.25 or later, Ninja, LLVM-MinGW (clang) and
  Python 3.

## Building and playing

**With the launcher** (recommended): see [`launcher/README.md`](launcher/README.md).

**By hand**: the full steps (WiiCompiled clone and patches, game data layout, build script) are in
[`port/README.md`](port/README.md). In short:

1. Clone WiiCompiled into `port/Wiicompiled` at the pinned commit and apply `port/patches/`.
2. Put your decrypted contents in `port/lifeking-data/content/` and extract the game data.
3. Run `pwsh port/tools/build.ps1`. It builds `KingLife.exe` in
   `port/Wiicompiled/build/lifeking-native` and makes the data patch (frame rate, menus) from your
   own files.
4. Optional: `python port/tools/install_dlc.py <folder with your add-on contents>`.
5. Start `KingLife.exe` from its folder.

## Repository layout

- `port/`: the PC port (WiiCompiled and aurora patches, recompiler project, build, data and texture
  tools).
- `launcher/`: the launcher and installer (C#, .NET 8).
- `config/`, `src/`, `include/`: a decompilation of the game, built with
  [decomp-toolkit](https://github.com/encounter/decomp-toolkit). It is the reference that names the
  game's functions for the port.
- `docs/NOTES.md`: the project notes (how the port was made, and how each feature works).

## Legal

- This repository contains **no** game code, game data, add-on content, or texture packs or other
  files derived from them. Do not open issues or pull requests that contain them.
- You must provide your own dump of a copy of the game that you own. The launcher and the tools make
  the game files, the patched data and the texture packs on your PC, from your dump, for your own use.
  Do not share these files.
- *My Life as a King* and its content belong to their rights holders. This project is not affiliated
  with them, nor endorsed by them.

## Licence

Everything under `port/` is **GPL-3.0** (see `port/LICENSE`), because it patches WiiCompiled
(GPL-3.0) and reuses the foreign-game patches of
[HarvestMoonAnimalParadeRecomp](https://github.com/RodoLy/HarvestMoonAnimalParadeRecomp) (GPL-3.0).
The rest of the repository comes from
[dtk-template](https://github.com/encounter/dtk-template) and keeps its CC0 licence (`LICENSE`).

## Credits

- [WiiCompiled](https://github.com/patchzyy/Wiicompiled): Wii static recompiler and runtime.
- [HarvestMoonAnimalParadeRecomp](https://github.com/RodoLy/HarvestMoonAnimalParadeRecomp):
  foreign-game support for the WiiCompiled runtime.
- [aurora](https://github.com/encounter/aurora): GX rendering layer (on Dawn) and SDL input.
- [decomp-toolkit](https://github.com/encounter/decomp-toolkit) and
  [dtk-template](https://github.com/encounter/dtk-template): the decompilation tooling.
- [Dolphin](https://github.com/dolphin-emu/dolphin): reference for the hardware and the SDK.
