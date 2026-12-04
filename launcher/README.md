# KingLife launcher

`KingLife Launcher.exe` installs and starts KingLife, the PC port of My Life as a King (WiiWare, PAL).

- The player gives their own dump: a `.wad` file or a folder of extracted WAD contents (`.app` + `.tmd`,
  and `.tik` if the contents are still encrypted). Only WFCP PAL, title version 1, is accepted
  (SHA-1 of every content pinned in `Core/Pins.cs`). The add-on content (title 00010005-77464350) is optional.
- The launcher translates the dump's `main.dol` and compiles `KingLife.exe` **on the player's PC**
  (`build/KingLifeBuild.ps1`, toolkit in the package). The package holds no game code and no game data.
- It writes the game data, makes the patched script archives (`Core/ScriptPatcher.cs`, rules exported from
  `port/tools/make_fps60_scripts.py` by `port/tools/export_launcher_rules.py`), and installs in portable mode:
  settings and saves are in `UserData` of the install folder.
- After install: Play, Settings (Config.toml), add or remove the add-on content. Interface in English and French.
  The game text is English only in 1.2.
- Texture packs: choose the active pack, or build one from the player's own game files with an AI upscaler
  (`Ui/TexturePackForm.cs`, scripts in `port/tools/texpack`, copied to `texpack\` of the package and of the
  install). The upscaler kit and model are downloaded on the player's PC when they start a build. Since 1.2
  the builder also makes the normal maps of the pack (`make_normal_maps.py`; `texpack.ps1 -NoNormalMaps` skips them).

Make the package (maintainer PC): `pwsh launcher/build/Package-KingLife.ps1 [-Zip]` → `launcher/dist/KingLife-1.2`.

Package notes (tested 2026-12-03 on the maintainer PC):

- `Package-KingLife.ps1` calls the upstream `Prepare-PortableTools.ps1`, `Prepare-Dependencies.ps1` and
  `Prepare-NativePrebuilt.ps1` of `port/Wiicompiled/Launcher` (cache in its `artifacts/`) but not `Build-Installer.ps1`
  (its checks are for Mario Kart Wii). `Prepare-NativePrebuilt.ps1` cannot harvest from a path with spaces, so it
  runs through a junction `%ProgramData%\KingLife\wiicompiled`.
- The package (about 1.2 GB, mostly llvm-mingw) is checked for game code and data before it is kept: game file
  types, workspace folders `Assets`/`generated`, the SHA-1 of every pinned content, translated function names.
- Test install without the window: `"KingLife Launcher.exe" --install <dump or .wad> <folder> [--dlc <dlc>] --log <file>`.
  On this PC: about 45 s (precompiled aurora/runtime, x86-64-v3), folder and WAD dumps give the same data; the
  patched archives are byte-identical to `port/tools/make_fps60_scripts.py --out` with the same rules.
- Release zip: `Package-KingLife.ps1 -Zip` → `launcher/dist/KingLife-1.2.zip` (about 370 MB, one top folder
  `KingLife-1.2` with `README.txt` for players). Check an extracted copy with `-CheckOnly <folder>`. Tested:
  Explorer's "Extract All" engine (Shell) and `Expand-Archive`, extract to and install into paths with spaces,
  minimal PATH (System32 only), no junction prepared: install in about 45 s, peak about 810 MB in the
  install folder during the build, 261 MB after.
