# Texture packs and texture dumps

The port can replace the game's textures with your own PNG or DDS files, and it can write
the game's textures to disk so that you can edit or upscale them. No texture pack comes with
the port. With no pack, or with *Texture pack* set to *Off* (the default), the game looks as
it does on the Wii.

## Folders

All folders are in the user data folder of the port, next to `Config.toml`: `UserData\` in the
install folder (installed with the launcher), else `%LOCALAPPDATA%\WiiCompiled\`.

| Folder | Contents |
| --- | --- |
| `texture_packs\` | One folder for each pack. The folder name is the pack name. |
| `texture_dumps\` | Textures written by *Dump textures*, as PNG. |

Put the files of a pack directly in its folder, or in subfolders of it. Example:

```
texture_packs\
  HD Village\
    ui\tex1_256x64_6f1c2a90d1e3b4a7_5.png
    world\tex1_128x128_0b7e19c4a2f5d806_14.dds
  HD Village 2x\
    ...
```

You can keep many packs. Only one pack is active at a time.

## File names

The port uses the Dolphin file name format:

```
tex1_<width>x<height>_<texture hash>[_<palette hash>]_<format>.png|.dds
```

- `<texture hash>` is the XXH64 hash (16 hex digits) of the original texture data, top mip level.
- `<palette hash>` is only on palette textures (formats 8, 9, 10). It is the hash of the
  palette entries that the texture uses.
- `<format>` is the GX texture format number.
- `$` in place of a hash matches all hashes (wildcard).
- `_mip1`, `_mip2`... files next to a DDS or PNG give it more mip levels.

The name of a dumped file is the name that its replacement must have. To replace a texture,
make a new image with the same name (and the same aspect ratio), at any size, for example 2x or
4x. The names are the same from one session to the next.

PNG and DDS are both accepted. DDS can hold compressed formats (BC1 to BC7) and mip levels,
which use less video memory and load faster. Use DDS for big packs.

## Making a pack

1. Open the F10 menu, *Video*, *Textures*, and turn on **Dump textures**.
2. Play the parts of the game that you want to change. Each new texture is written once to
   `texture_dumps\`. A texture that is already in the folder is not written again.
3. Turn **Dump textures** off.
4. Edit or upscale the PNG files. Keep the file names.
5. Make a new folder in `texture_packs\` and put the new files in it.
6. In F10, select the pack in **Texture pack**.

With a pack active, *Dump textures* writes only the textures that the pack does not replace.
Use this to find the textures that are missing from your pack.

## Building a pack with the AI upscaler (experimental)

This uses the same method, model and options as the launcher of The Last Guardian port. The port
reads your own game files (it never changes them), upscales each texture with an AI model and
writes a pack. The packs are not distributed with the port.

In the launcher: **Texture packs**, then **Build a texture pack (experimental)**:

1. Choose the graphics card kind:
   - NVIDIA (CUDA, RTX 20 or newer): 1.9 GB download, 4.7 GB on disk.
   - AMD / Intel (DirectML, experimental): 0.2 GB download, 1.4 GB on disk.
   - CPU only: 0.1 GB download, 0.7 GB on disk. This is very slow.
2. Give a pack name, and choose **Scale** (2x or 4x), **Max size** and **All textures**.
3. Press **Start**. The launcher shows the progress and the time that is left.

The first build downloads:
- the generator kit (Python, PyTorch, spandrel, texconv) of The Last Guardian port, release
  `kit-v1` of github.com/tabnul/ps4-texturepack-generator (GPL-2.0-or-later);
- the model 4x-UltraSharp by Kim2091 from Hugging Face. Its licence is CC BY-NC-SA 4.0: no
  commercial use. Do not share the packs that you make with it.

Both are checked with SHA-256 and kept in `%LOCALAPPDATA%\KingLife\texpack-kit\`, so a new
install keeps them. Delete this folder to get the disk space back.

The pack goes to `texture_packs\<pack name>\` and is selected when the build is done. The log is
`texture_packs\<pack name>.build.log` (**Open log**). **Stop** ends the build. **Start** continues
it from where it stopped. Closing the window asks if you want to stop the build.

The launcher window **Texture packs** also selects the active pack, like F10 in the game.

Do not play while it builds: the build uses all of the graphics card.

What the builder does:
- It finds the textures in the TPL, BRRES (TEX0/PLT0) and BREFT files and the font sheets
  (BRFNT, compressed BRFNA) in the game archives, and gives each one the name that the port
  uses at run time.
- It leaves out the Wii system pictures that the port does not show (HOME menu, banner, save
  icon) and textures under 16 px (unless **All textures** is on).
- It gives the fully transparent pixels the colour of the nearest visible pixels (the game files
  keep black there, which gives dark borders).
- It upscales the colour 4x with the model in 512 px tiles. At the edges it gives the model the
  repeated texture (for tiled textures) or a mirror, so there are no dark lines or seams.
- Soft alpha also goes through the model, and the edge colour comes from the premultiplied
  colour. 1 bit alpha (cut-outs such as grass and leaves) is scaled, blurred and made sharp
  again, so the outlines are smooth and not steps. Intensity textures (I4, I8, fonts) use the
  upscaled intensity as alpha. Then it resizes to the chosen scale. Max size limits
  width x height to that value squared.
- It writes BC7 DDS files with all mip levels (texconv), in subfolders by game area (menu,
  buildings, characters, fonts...). Cut-outs keep their alpha coverage in the mip levels.
- When the builder gets a new upscale method, the next build makes all textures again.

Command line (same options as the Last Guardian generator):

```
powershell -NoProfile -ExecutionPolicy Bypass -File texpack\texpack.ps1 -Gpu nvidia|amd|cpu -Name "UltraSharp 4x" -Game lifeking-data -Packs UserData\texture_packs [-Scale 2|4] [-MaxSize 2048|4096|8192] [-MinSize 16] [-Jobs 1] [-EncodeJobs 6] [-All] [-Only text] [-Clean]
```

## Storybook pack (painted look, test)

`port/tools/texpack/make_storybook_pack.py` makes a second pack from an AI-upscaled pack: the
textures of the 3D world and of the characters are painted in the look of the series' official
artwork, for the cel shading "Storybook" look.

1. Paint: an edge-preserving filter (generalized Kuwahara, about 1.5 original texels) makes flat
   patches of paint.
2. Pigment: the paint is a little darker at the borders of the patches, with a light wash.
3. Pencil: thin sepia lines (difference of Gaussians) on the strong edges. They are lighter on
   the characters.
4. Encode: BC7 with all mip levels; alpha does not change.

Fonts, menus, icons, effects, the Wii pictures and the normal maps are copied from the source
pack without change, so the UI stays upscaled.

```
python port/tools/texpack/make_storybook_pack.py "<texture_packs>/UltraSharp 4x" "<texture_packs>/Storybook 4x" --texconv <texconv.exe> [--strength 0..2] [--lines 0..2] [--only text] [--device cuda|cpu]
```

It needs the kit Python (numpy, Pillow, torch) and the `<source>.work/png` folder of the source
pack. It only reads the source pack. Run it again to continue; new `--strength` or `--lines`
values make all textures again. On an RTX 5080: about 1 minute to paint 305 textures, then the
BC7 encode.

## Using a pack

- F10, *Video*, *Textures*, **Texture pack**: select a pack or *Off*. The change is live.
  Pack textures load in the background when the game draws them, so they can show some
  frames after the original ones.
- **Reload**: reads the pack folder again, after you add or change files.
- **Open texture_packs folder** / **Open texture_dumps folder** open the folders.

## Settings in Config.toml

All keys are in `[video]`.

| Key | Default | Meaning |
| --- | --- | --- |
| `texture_pack` | `""` | Name of the active pack folder. `""` = Off. |
| `texture_dumps` | `false` | Dump textures. |
| `texture_pack_dir` | (not set) | Another folder for the packs. |
| `texture_pack_budget_mb` | `0` | Memory for loaded pack textures, in MB. `0` = 4096. When the limit is reached, the textures not used for the longest time are released. |
| `texture_pack_log` | `false` | Writes each pack texture that loads to the log. |
| `texture_replacements` | `false` | Old option: loads `texture_replacements\` at startup when no pack is selected. |

## Limits

- Only textures that the game loads from its files can be replaced. Pictures that the game
  makes while it runs (copies of the screen, for example some effects) are not dumped and
  cannot be replaced.
- Dumping writes files while you play, so the game can stop for a short time when many new
  textures show at the same time.
- Very large packs on graphics cards with little memory: set `texture_pack_budget_mb` lower,
  or use DDS with BC compression.

## Normal maps (test)

A pack can give a texture a normal map: put `<name>_n.png` or `<name>_n.dds` next to `<name>.png`
or `<name>.dds`. The game lights it with the sun (the same sun direction as the character shadows,
which turns with the time of day). Only textures that have a `_n` file get it, so make them for
the surfaces that need relief. The suffix gives the group, and each group has its own strength:
`_n` buildings, `_ng` ground and roads, `_nv` grass and plants, `_nc` characters (clothes, armour).

- Format: x to the right, y down the image (DirectX style, "Y-"). Only red and green are read, so
  `BC5_UNORM` DDS with all mip levels is the best choice. Do not use an sRGB format.
- The port does not apply normal maps to menus and text, to effects that do not write depth, or
  to the shadow pass.
- F10 > Video: "Normal maps (test)" on/off, and "Buildings", "Ground", "Grass" and "Characters"
  strength, 0-200 %. In Config.toml: `[video] normal_maps = true`, `normal_map_strength`,
  `normal_map_ground_strength`, `normal_map_grass_strength`, `normal_map_character_strength`
  (100 each).
- Keys: F6 turns the texture pack off and back on (not saved, to compare), F7 turns normal maps
  off and on (saved).
- `port/tools/texpack/make_normal_maps.py <pack>.work <pack dir>... --texconv <texconv.exe>` makes
  test maps from the upscaled albedo for the terrain, grass and building textures of
  `buildings.brres` and for the character models (skin and faces are found by their colour and
  kept flat, eyes included). Height comes from the
  brightness, but along large dark/light steps (dark beams) a joint is used, so no side looks
  sunken (a guess, not a scan).
