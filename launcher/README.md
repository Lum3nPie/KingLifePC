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
  The game text is English only in 1.0.

Make the package (maintainer PC): `pwsh launcher/build/Package-KingLife.ps1 [-Zip]` → `launcher/dist/KingLife-1.0`.
