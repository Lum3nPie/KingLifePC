"""Test normal maps for a KingLife texture pack (terrain, grass, buildings and characters).

For each chosen texture of a pack's work folder (<pack>.work/manifest.csv + png/<category>/<name>.png,
made by lk_texpack.py), this makes "<name>_n.dds" (buildings), "_ng" (ground, roads), "_nv" (grass)
or "_nc" (characters: clothes, armour, hair; skin and faces stay flat) next to "<name>.dds" in the
pack. Each group has its own strength in the game. A map:
  - height from the brightness (bright = high: grain, cracks, stone shapes), except along the
    large dark/light steps (a dark beam on light plaster): there a joint is used, both sides
    sloping down into the edge line, so dark beams do not look sunken;
  - normal = (-dh/dx, -dh/dy, 1), x to the right, y DOWN the image (DirectX style, "Y-"),
    with tiling (wrap) at the edges;
  - stored BC5_UNORM (x, y only; the shader rebuilds z) with all mip levels, by texconv.

The port reads them from the active pack (aurora: "<name>_n.png|dds" next to "<name>") and lights
them with the sun (F10 > Video > Normal maps). Only textures of the buildings.brres container whose
names say ground, road, grass, wall, roof... and the character models are chosen: no effects, UI,
windows, light masks or trees.

Usage: python -I make_normal_maps.py <work dir> <pack dir> [<pack dir> ...] [--texconv PATH]
       [--max-size 1024] [--list]
"""
from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

CONTAINER = "buildings.brres"
INCLUDE = re.compile(
    r"ground|road|grass|castle|roof|wall|renga|ruins|wood|tower|shinden|library|shudoin|magicschool|minka|"
    r"market|arena|guild|_bar|yadoya|douguya|bukiya|casino|zakkaya|relief|door|entotsu|park|kadan|funsui",
    re.I)
EXCLUDE = re.compile(
    r"lighton|shadow|specular|reflect|indirect|emboss|crack|window|kanban|tree|water|hana|plant|"
    r"ashiato|environment|cloth|frog|crystal|kage|reliefnuki|light", re.I)

# Character models (clothes, armour, hair; skin and faces are kept flat).
CHARACTERS = re.compile(r"/(characters|darklord|hugh|minister\w*|king\w*|mogul|penguin)\.brres", re.I)
GROUND = re.compile(r"ground|road", re.I)
GRASS = re.compile(r"grass", re.I)
# Group of a map = its file suffix, each with its own strength in F10 > Video > Textures.
SUFFIXES = ("_n", "_ng", "_nv", "_nc")  # buildings, ground, grass, characters


def chosen(manifest: Path) -> list[tuple[str, str, str, str]]:
    """(name, category folder, source texture name, suffix) of the chosen textures."""
    out = []
    with manifest.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            source = row["source"]
            if row.get("decision") != "pack":
                continue
            texture = source.rsplit("/", 1)[-1]
            if CONTAINER in source:
                if INCLUDE.search(texture) and not EXCLUDE.search(texture):
                    suffix = "_ng" if GROUND.search(texture) else "_nv" if GRASS.search(texture) else "_n"
                    out.append((row["name"], "buildings", texture, suffix))
            elif match := CHARACTERS.search(source):
                out.append((row["name"], match.group(1), texture, "_nc"))
    return out


def skin_mask(rgb: np.ndarray, size: int) -> np.ndarray:
    """About 1 on skin and faces (eyes, mouths and brows inside the skin included), 0 elsewhere."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    top, low = rgb.max(axis=-1), rgb.min(axis=-1)
    sat = (top - low) / np.maximum(top, 1e-4)
    skin = (r >= g) & (g >= b) & (top > 0.55) & (sat > 0.12) & (sat < 0.55) & ((r - g) > 0.04) & ((r - g) < 0.30)
    # Keep only large skin areas (not small specks on clothes).
    area = blur(skin.astype(np.float32), max(2.0, size / 128.0)) > 0.5
    # Fill what the skin encloses (eyes, mouths, brows): the parts not reached from the edge of the
    # image without crossing skin.
    other = Image.fromarray(np.where(area, 0, 255).astype(np.uint8), "L").copy()  # writable
    h, w = area.shape
    for x, y in [(x, 0) for x in range(0, w, 8)] + [(x, h - 1) for x in range(0, w, 8)] +                 [(0, y) for y in range(0, h, 8)] + [(w - 1, y) for y in range(0, h, 8)]:
        if other.getpixel((x, y)) == 255:
            ImageDraw.floodfill(other, (x, y), 128)
    face = area | (np.asarray(other) == 255)
    # Soften the border.
    return np.clip(blur(face.astype(np.float32), max(1.0, size / 256.0)) * 2.0 - 0.5, 0.0, 1.0)


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    """Separable Gaussian blur with wrap-around (tiling textures)."""
    radius = max(1, int(round(sigma * 3)))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    kernel = np.exp(-(x * x) / (2 * sigma * sigma))
    kernel /= kernel.sum()
    for axis in (0, 1):
        acc = np.zeros_like(a)
        for offset, weight in zip(range(-radius, radius + 1), kernel):
            acc += weight * np.roll(a, offset, axis=axis)
        a = acc
    return a


def normal_map(albedo: Image.Image, max_size: int, flat_skin: bool = False) -> Image.Image:
    rgba = albedo.convert("RGBA")
    w, h = rgba.size
    scale = min(1.0, max_size / max(w, h))
    if scale < 1.0:
        rgba = rgba.resize((max(4, int(w * scale)) // 4 * 4, max(4, int(h * scale)) // 4 * 4), Image.LANCZOS)
    a = np.asarray(rgba, dtype=np.float32) / 255.0
    rgb = a[..., :3]
    # Under transparent pixels GX keeps any colour: use the mean, so cut-out edges stay flat.
    alpha = a[..., 3]
    if (alpha < 0.5).any() and (alpha >= 0.5).any():
        rgb = np.where((alpha < 0.5)[..., None], rgb[alpha >= 0.5].mean(axis=0), rgb)
    size = max(rgb.shape[0], rgb.shape[1])

    unit = max(1.0, size / 512.0)

    # Relief from the brightness (bright = high), as in the first test maps: grain, cracks and
    # stone shapes. Slopes scaled so the steepest 5 % lean about 45 degrees.
    lum = rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114
    height = blur(lum, 1.0)
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5

    # But a large step from a dark part to a light one (a dark beam on light plaster) would make the
    # dark part look sunken. Along those steps only, use a joint instead: both sides slope down into
    # the edge line, so neither side is lower than the other.
    smooth = np.stack([blur(rgb[..., c], unit * 1.5) for c in range(3)], axis=-1)
    ex = np.roll(smooth, -1, axis=1) - np.roll(smooth, 1, axis=1)
    ey = np.roll(smooth, -1, axis=0) - np.roll(smooth, 1, axis=0)
    step = np.sqrt((ex * ex + ey * ey).sum(axis=-1))
    big = step > max(np.percentile(step, 90), 0.08)
    bevel = max(2, int(round(unit * 2.5)))
    dist = np.where(big, 0.0, float(bevel)).astype(np.float32)
    for _ in range(bevel):
        for dx_, dy_, d in ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
                            (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
            dist = np.minimum(dist, np.roll(np.roll(dist, dx_, axis=1), dy_, axis=0) + d)
    near = dist < bevel
    joint = blur(np.clip(dist / bevel, 0.0, 1.0), unit * 0.5) * bevel * 0.8
    jx = (np.roll(joint, -1, axis=1) - np.roll(joint, 1, axis=1)) * 0.5
    jy = (np.roll(joint, -1, axis=0) - np.roll(joint, 1, axis=0)) * 0.5

    slope = np.hypot(dx, dy)
    steep = np.percentile(slope[~near] if (~near).any() else slope, 95)
    k = 1.0 / steep if steep > 1e-5 else 0.0
    nx = np.where(near, -jx, -k * dx)
    ny = np.where(near, -jy, -k * dy)
    nz = np.ones_like(dx)
    if flat_skin:
        keep = 1.0 - skin_mask(rgb, size)
        nx, ny = nx * keep, ny * keep
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack([nx / length, ny / length, nz / length], axis=-1) * 0.5 + 0.5
    out = np.concatenate([rgb, np.ones_like(rgb[..., :1])], axis=-1)
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("work", type=Path)
    parser.add_argument("packs", type=Path, nargs="+")
    parser.add_argument("--texconv", type=Path)
    parser.add_argument("--max-size", type=int, default=1024)
    parser.add_argument("--list", action="store_true", help="only list the chosen textures")
    args = parser.parse_args()

    entries = chosen(args.work / "manifest.csv")
    print(f"{len(entries)} textures chosen")
    if args.list:
        for name, category, texture, suffix in entries:
            print(f"  {name}{suffix}  {category}/{texture}")
        return 0
    if args.texconv is None or not args.texconv.exists():
        print("texconv.exe not found (--texconv)", file=sys.stderr)
        return 1

    made = 0
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        for name, category, texture, suffix in entries:
            source = args.work / "png" / category / f"{name}.png"
            if not source.exists():
                print(f"  skip {name} ({texture}): no {source.name}")
                continue
            png = temp / f"{name}_n.png"
            normal_map(Image.open(source), args.max_size, flat_skin=suffix == "_nc").save(png)
            result = subprocess.run(
                [str(args.texconv), "-nologo", "-y", "-f", "BC5_UNORM", "-m", "0", "-dx10", "-o", str(temp), str(png)],
                capture_output=True, text=True)
            dds = temp / f"{name}_n.dds"
            if result.returncode != 0 or not dds.exists():
                print(f"  FAIL {name}: {result.stdout.strip()} {result.stderr.strip()}")
                continue
            for pack in args.packs:
                target = pack / category
                if (target / f"{name}.dds").exists() or (target / f"{name}.png").exists():
                    shutil.copyfile(dds, target / f"{name}{suffix}.dds")
                    # A map of another group from an older run could be found first: remove it.
                    for other in SUFFIXES:
                        for ext in (".dds", ".png"):
                            if other != suffix:
                                (target / f"{name}{other}{ext}").unlink(missing_ok=True)
            made += 1
            print(f"  {name}{suffix}.dds  {texture}")
    print(f"{made} normal maps made")
    return 0


if __name__ == "__main__":
    sys.exit(main())
