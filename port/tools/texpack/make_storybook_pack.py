# SPDX-License-Identifier: GPL-3.0-or-later
"""Storybook texture pack: the upscaled textures of a pack, painted in the look of the series'
official artwork (watercolour and pencil), for the port's cel shading "Storybook" look.

It reads the work PNGs of a pack made by lk_texpack.py (<pack>.work/png, the AI-upscaled colour
and alpha of your own game files) and, for each texture of the 3D world:

  1. paint     an edge-preserving filter (generalized Kuwahara) makes flat patches of paint,
               the size of about 1.5 texels of the original texture, so the stones, planks and
               cloth keep their shapes but lose the photo-like noise;
  2. pigment   the paint is a little darker along the borders of the patches (watercolour that
               dries at its edges) and has a slow, light wash;
  3. pencil    thin sepia lines (difference of Gaussians on the original detail) on the strong
               edges: beams, window frames, joints between stones, folds of the clothes;
  4. encode    BC7 DDS with all mip levels (texconv), cut-outs keep their alpha coverage.

The alpha does not change. Fonts, menus, icons, effects, the Wii pictures and the normal maps of
the source pack are copied without change.

  python make_storybook_pack.py <source pack folder> <new pack folder> [--texconv EXE]
         [--device cuda|cpu] [--only TEXT] [--strength 0..2] [--lines 0..2]

The game files and the source pack are only read. Run it again to continue a stopped build.
"""
import argparse
import csv
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lk_texpack  # noqa: E402

METHOD = "storybook-1"
# Pack subfolders (lk_texpack.category) that are painted; the others are left out.
WORLD = {"buildings", "models", "airship", "menuModel"}
CHARACTERS = {"characters", "hugh", "king3", "king_goth", "minister", "minister3", "minister_goth",
              "mogul", "penguin", "darklord"}


def log(text):
    lk_texpack.log(text)


def load_manifest(work):
    sizes = {}
    path = work / "manifest.csv"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                sizes[row["name"]] = (int(row["width"]), int(row["height"]))
    return sizes


def paint(rgb, texel, kind, strength, lines, device):
    """rgb: (H, W, 3) float32 0..1 (sRGB). texel: upscaled pixels per original texel."""
    import numpy as np
    import torch
    import torch.nn.functional as F

    world = kind == "world"
    r = max(1, int(round((1.5 if world else 1.0) * texel * min(strength, 1.5))))
    sigma = max(0.6, 0.45 * texel)  # pencil line width, about half a texel
    pad = r + int(3 * 1.6 * sigma) + 2
    modes = lk_texpack._edge_modes(rgb)
    img = np.pad(rgb, ((pad, pad), (0, 0), (0, 0)), mode=modes[0])
    img = np.pad(img, ((0, 0), (pad, pad), (0, 0)), mode=modes[1])
    x = torch.from_numpy(np.ascontiguousarray(img)).to(device).permute(2, 0, 1).unsqueeze(0)  # 1,3,H,W
    H, W = x.shape[2], x.shape[3]

    def box(t, k):
        return F.avg_pool2d(t, k, stride=1)  # valid: size - k + 1

    # 1. Generalized Kuwahara: 4 quadrants of (r+1)^2, weighted by 1 / variance^q.
    k = r + 1
    m = box(x, k)                 # m[i, j] = mean of x[i..i+r, j..j+r]
    m2 = box(x * x, k)
    var = (m2 - m * m).sum(1, keepdim=True).clamp_min(0)
    h, w = H - 2 * r, W - 2 * r   # output covers x[r..H-r, r..W-r]
    acc = torch.zeros(1, 3, h, w, device=device)
    wsum = torch.zeros(1, 1, h, w, device=device)
    for dy in (0, r):
        for dx in (0, r):
            mq = m[:, :, dy:dy + h, dx:dx + w]
            vq = var[:, :, dy:dy + h, dx:dx + w]
            wq = 1.0 / (1e-4 + vq) ** 2
            acc += mq * wq
            wsum += wq
    painted = acc / wsum
    orig = x[:, :, r:H - r, r:W - r]

    # Luma of the original for the lines, and of the paint for the pigment edges.
    lw = torch.tensor([0.2126, 0.7152, 0.0722], device=device).view(1, 3, 1, 1)

    def gauss(t, s):
        rad = max(1, int(3 * s))
        g = torch.arange(-rad, rad + 1, device=device, dtype=torch.float32)
        g = torch.exp(-(g * g) / (2 * s * s))
        g = (g / g.sum()).view(1, 1, 1, -1)
        t = F.conv2d(F.pad(t, (rad, rad, 0, 0), mode="replicate"), g)
        return F.conv2d(F.pad(t, (0, 0, rad, rad), mode="replicate"), g.transpose(2, 3))

    y = (orig * lw).sum(1, keepdim=True)
    yp = (painted * lw).sum(1, keepdim=True)

    # 2. Pigment: darker along the borders of the patches, and a light, slow wash.
    gx = yp[:, :, :, 2:] - yp[:, :, :, :-2]
    gy = yp[:, :, 2:, :] - yp[:, :, :-2, :]
    grad = torch.zeros_like(yp)
    grad[:, :, :, 1:-1] += gx.abs()
    grad[:, :, 1:-1, :] += gy.abs()
    grad = gauss(grad, max(0.8, 0.35 * texel))
    pooling = (grad * 4.0).clamp(0, 1) * 0.22 * strength
    out = painted * (1.0 - pooling)
    gen = torch.Generator(device="cpu").manual_seed(1234)
    noise = torch.rand(1, 1, max(2, h // int(16 * texel) + 2), max(2, w // int(16 * texel) + 2), generator=gen)
    wash = F.interpolate(noise.to(device), size=(h, w), mode="bicubic", align_corners=True)
    out = out * (1.0 + (wash - 0.5) * 0.07 * strength)

    # 3. Pencil: difference of Gaussians on the original luma, dark side only, thin.
    if lines > 0:
        d = gauss(y, sigma) - gauss(y, sigma * 1.6)
        ink = ((-d - 0.006) / 0.025).clamp(0, 1)
        ink = ink * ink * (3 - 2 * ink) * (0.7 if world else 0.25) * lines
        sepia = torch.tensor([0.23, 0.14, 0.09], device=device).view(1, 3, 1, 1)
        out = out * (1 - ink) + sepia * ink

    out = out.clamp(0, 1)[:, :, pad - r:pad - r + rgb.shape[0], pad - r:pad - r + rgb.shape[1]]
    return out[0].permute(1, 2, 0).cpu().numpy()


def main(argv=None):
    p = argparse.ArgumentParser(description="KingLife Storybook texture pack (painted look)")
    p.add_argument("source", help="the AI-upscaled pack, e.g. ...\\texture_packs\\UltraSharp 4x")
    p.add_argument("pack", help="new pack folder, e.g. ...\\texture_packs\\Storybook 4x")
    p.add_argument("--work", help="work folder of the source pack, default <source>.work")
    p.add_argument("--texconv", help="texconv executable, default bin/texconv.exe")
    p.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    p.add_argument("--only", help="only textures whose pack subfolder or name contains this text")
    p.add_argument("--strength", type=float, default=1.0, help="paint strength, 0..2 (1 = default)")
    p.add_argument("--lines", type=float, default=1.0, help="pencil line strength, 0..2")
    p.add_argument("--encode-jobs", type=int, default=6)
    args = p.parse_args(argv)

    import numpy as np
    import torch
    from PIL import Image

    start = time.time()
    source, pack = Path(args.source).resolve(), Path(args.pack).resolve()
    src_work = Path(args.work).resolve() if args.work else source.parent / (source.name + ".work")
    png_in = src_work / "png"
    if not png_in.exists():
        raise SystemExit(f"no work PNGs in {png_in}: build the source pack first (lk_texpack.py make)")
    texconv = Path(args.texconv) if args.texconv else lk_texpack.default_texconv()
    if not texconv or not texconv.exists():
        raise SystemExit("texconv not found: use --texconv")
    device = args.device if args.device == "cpu" or torch.cuda.is_available() else "cpu"
    work = pack.parent / (pack.name + ".work")
    png_out = work / "png"
    method_file = work / "method.txt"
    settings = f"{METHOD} strength={args.strength} lines={args.lines}"
    old = method_file.read_text(encoding="utf-8").strip() if method_file.exists() else None
    if old is not None and old != settings:
        log("the paint settings changed: all textures are made again")
        shutil.rmtree(png_out, ignore_errors=True)
        for dds in pack.rglob("tex1_*.dds"):
            dds.unlink()
    work.mkdir(parents=True, exist_ok=True)
    method_file.write_text(settings + "\n", encoding="utf-8")
    sizes = load_manifest(src_work)
    cutout_file = src_work / lk_texpack.CUTOUT_LIST
    cutouts = set(cutout_file.read_text(encoding="utf-8").split()) if cutout_file.exists() else set()

    todo = []
    for png in sorted(png_in.rglob("tex1_*.png")):
        cat = png.parent.name
        if cat in WORLD:
            kind = "world"
        elif cat in CHARACTERS:
            kind = "character"
        else:
            continue
        if args.only and args.only not in cat and args.only not in png.stem:
            continue
        todo.append((png, cat, kind))
    log(f"Storybook pack: {len(todo)} textures to paint on {device} ({settings})")

    t0, done, failed = time.time(), 0, 0
    for i, (png, cat, kind) in enumerate(todo, 1):
        out = png_out / cat / png.name
        if out.exists():
            continue
        try:
            im = Image.open(png)
            im.load()
            rgba = np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0
            ow, oh = sizes.get(png.stem, (0, 0))
            texel = rgba.shape[1] / ow if ow else 4.0
            rgb = paint(rgba[:, :, :3], texel, kind, args.strength, args.lines, device)
            result = np.concatenate([rgb, rgba[:, :, 3:4]], axis=2)
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".tmp.png")
            Image.fromarray((result * 255.0 + 0.5).astype(np.uint8), "RGBA").save(tmp)
            tmp.replace(out)
            done += 1
        except Exception as e:  # one bad texture must not stop the pack
            failed += 1
            log(f"FAIL {png.name}: {e}")
        if i % 25 == 0 or i == len(todo):
            spent = (time.time() - t0) / 60
            log(f"{i}/{len(todo)} painted, {spent:.1f} min")
    log(f"painted {done} new, {failed} failed")

    jobs = []
    for png, cat, kind in todo:
        painted = png_out / cat / png.name
        if painted.exists() and not (pack / cat / (png.stem + ".dds")).exists():
            jobs.append((painted, pack / cat))
    if jobs:
        lk_texpack.encode(texconv, jobs, args.encode_jobs, cutouts)

    # The other textures of the source pack (fonts, menus, icons, effects, normal maps) are copied
    # without change, so the UI stays upscaled. Normal maps still fit the painted colour.
    painted_names = {(cat, png.stem) for png, cat, kind in todo}
    copied = 0
    for src in source.rglob("tex1_*.dds"):
        rel = src.relative_to(source)
        if (rel.parent.name, src.stem) in painted_names:
            continue
        dst = pack / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    if copied:
        log(f"{copied} textures copied from {source.name} without change")

    count = sum(1 for _ in pack.rglob("tex1_*.dds"))
    size = sum(q.stat().st_size for q in pack.rglob("tex1_*.dds"))
    (pack / lk_texpack.PACK_INFO).write_text(
        f"KingLife texture pack\nstyle: Storybook (painted, {settings})\nsource: {source.name}\n"
        f"textures: {count}\nbuilt: {time.strftime('%Y-%m-%d %H:%M')}\n", encoding="utf-8")
    log(f"done in {(time.time() - start) / 60:.1f} min: {pack} ({count} files, {size / 1048576:.0f} MB)")


if __name__ == "__main__":
    main()
