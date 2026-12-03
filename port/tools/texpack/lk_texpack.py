# SPDX-License-Identifier: GPL-3.0-or-later
"""KingLife texture pack builder.

Same method, model and options as the texture pack generator of The Last Guardian port
(github.com/tabnul/ps4-texturepack-generator, GPL-2.0-or-later), for the Wii game files:

  1. scan    finds every GX texture in the game files (TPL, BRRES, BREFT, fonts, in U8/LZ containers)
             and gives it the name the port looks for at run time (tex1_<w>x<h>_<hash>..._<fmt>);
  2. upscale decodes it, fills the colour under transparent pixels, runs the AI model (default
             4x-UltraSharp, spandrel + PyTorch) on the colour and on the alpha in 512 px tiles,
             smooths 1 bit (cut-out) alpha edges, resizes to the target size;
  3. encode  writes BC7 DDS files with all mip levels (texconv), cut-outs keep their coverage.

The game files are only read. Run it again with the same command to continue a stopped build.

  python lk_texpack.py [--device auto|cuda|directml|cpu] [--model FILE] [--texconv EXE]
                       make <game folder> <pack folder> [options]
  python lk_texpack.py scan <game folder> [out.csv]
  python lk_texpack.py info
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import containers  # noqa: E402
import gxtex  # noqa: E402

TILE = 512
PAD = 32
PACK_INFO = "kinglife-pack.txt"
# Change it when the upscale changes: a build with an older method makes all textures again.
METHOD = "2"
CUTOUT_LIST = "cutouts.txt"
# Wii system pictures the port never draws (HOME menu, channel banner, save icon).
NOT_DRAWN = ("HomeButton", "meta/banner", "meta/icon", "saveicon")


def log(text):
    print(text, flush=True)


# ---------------------------------------------------------------------------------------------
# Defaults: the script can sit in the Last Guardian kit (kit/kinglife/) or on its own.

def _first_existing(candidates):
    for c in candidates:
        if c and Path(c).exists():
            return Path(c)
    return None


def default_texconv():
    exe = "texconv.exe" if os.name == "nt" else "texconv"
    return _first_existing([HERE / "bin" / exe, HERE.parent / "generator" / "bin" / exe, shutil.which(exe)])


def default_model():
    for folder in (HERE / "models", HERE.parent / "generator" / "models"):
        if not folder.is_dir():
            continue
        files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".safetensors", ".pth"))
        preferred = [p for p in files if p.stem == "4x-UltraSharp"]
        if preferred or files:
            return (preferred or files)[0]
    return None


def game_roots(game):
    """The folders the port reads: content/ (and dlc/ when present), else the folder itself."""
    game = Path(game)
    roots = [game / sub for sub in ("content", "dlc") if (game / sub).is_dir()]
    return roots or [game]


# ---------------------------------------------------------------------------------------------
# Scan

def scan(game, min_size, everything):
    """Returns manifest rows (one per unique name), sorted by source."""
    rows = {}
    for root in game_roots(game):
        for tex in containers.walk_folder(root):
            name = tex.name("")
            if name in rows:
                continue
            side = max(tex.width, tex.height)
            if any(part in tex.source for part in NOT_DRAWN):
                decision = "not drawn"
            elif everything:
                decision = "pack"
            elif side < min_size:
                decision = "small"
            elif tex.fmt in gxtex.PALETTE_FORMATS and not tex.tlut:
                decision = "no palette"
            else:
                decision = "pack"
            rows[name] = {
                "name": name, "source": f"{root.name}/{tex.source}", "width": tex.width, "height": tex.height,
                "format": gxtex.FORMAT_NAMES[tex.fmt], "decision": decision, "tex": tex,
            }
    return sorted(rows.values(), key=lambda r: r["source"])


def write_manifest(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["name", "source", "width", "height", "format", "decision"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def category(source):
    """Subfolder in the pack, from where the texture was found (menu, models, effects...)."""
    parts = [p for p in source.split("/") if p not in (".", "")]
    parts = parts[2:] if len(parts) > 2 else parts[1:]  # drop "content/0000000N.app"
    top = (parts[0] if parts else "other").split("#")[0]
    if top.endswith((".brfna", ".brfnt")):
        return "fonts"
    if "." in top:
        top = top.split(".")[0]
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in top) or "other"


# ---------------------------------------------------------------------------------------------
# Upscale (needs numpy, Pillow, torch, spandrel: all in the kit)

def target_size(width, height, scale, max_size):
    """width/height x scale, then made smaller (same aspect) so w*h <= max_size^2, then rounded up
    to a multiple of 4 (BC block size, the port refuses other sizes)."""
    w, h = width * scale, height * scale
    limit = max_size * max_size
    if w * h > limit:
        f = (limit / (w * h)) ** 0.5
        w, h = max(int(w * f), 1), max(int(h * f), 1)
    w, h = min(w, 16384), min(h, 16384)
    return (w + 3) // 4 * 4, (h + 3) // 4 * 4


def pick_device(kind):
    import torch

    if kind in ("auto", "cuda") and torch.cuda.is_available():
        api = "ROCm" if getattr(torch.version, "hip", None) else "CUDA"
        return torch.device("cuda"), f"{api} {torch.cuda.get_device_name(0)}"
    if kind in ("auto", "directml"):
        try:
            import torch_directml

            return torch_directml.device(), "DirectML " + torch_directml.device_name(torch_directml.default_device())
        except ImportError:
            pass
    if kind not in ("auto", "cpu"):
        raise SystemExit(f"device {kind} is not available")
    torch.set_num_threads(os.cpu_count() or 1)
    return torch.device("cpu"), "CPU"


class Upscaler:
    def __init__(self, model_path, device_kind):
        import torch
        from spandrel import ModelLoader

        self.torch = torch
        self.device, self.label = pick_device(device_kind)
        # Same calls as the Last Guardian generator (device.py): fp16 on CUDA/ROCm only.
        self.model = ModelLoader().load_from_file(str(model_path)).to(self.device).eval()
        self.scale = self.model.scale
        self.half = self.device.type == "cuda" and self.model.supports_half
        if self.half:
            self.model.model.half()

    def run(self, rgb):
        """rgb: float32 numpy (H, W, 3) 0..1 -> (H*s, W*s, 3)."""
        import numpy as np

        torch = self.torch
        h, w, _ = rgb.shape
        s = self.scale
        out = np.zeros((h * s, w * s, 3), np.float32)
        dtype = torch.float16 if self.half else torch.float32
        with torch.inference_mode():
            for y in range(0, h, TILE):
                for x in range(0, w, TILE):
                    y0, x0 = max(y - PAD, 0), max(x - PAD, 0)
                    y1, x1 = min(y + TILE + PAD, h), min(x + TILE + PAD, w)
                    tile = torch.from_numpy(np.ascontiguousarray(rgb[y0:y1, x0:x1].transpose(2, 0, 1)))
                    tile = tile.unsqueeze(0).to(self.device, dtype)
                    res = self.model(tile).float().clamp(0, 1).cpu().numpy()[0].transpose(1, 2, 0)
                    ty, tx = (y - y0) * s, (x - x0) * s
                    th, tw = min(TILE, h - y) * s, min(TILE, w - x) * s
                    out[y * s:y * s + th, x * s:x * s + tw] = res[ty:ty + th, tx:tx + tw]
        return out


def fill_transparent(rgb, valid):
    """Gives the fully transparent pixels the colour of the nearest visible pixels (push-pull).
    The game files keep black there: the model and the mip levels would pull it into the edges
    (dark borders). rgb: float (H, W, 3); valid: bool (H, W)."""
    import numpy as np

    from PIL import Image

    if valid.all() or not valid.any():
        return rgb
    levels = []
    c, w = rgb * valid[..., None], valid.astype(np.float32)
    while True:
        levels.append((c, w))
        h, wd = w.shape
        if h == 1 and wd == 1:
            break
        ph, pw = h % 2, wd % 2
        c = np.pad(c, ((0, ph), (0, pw), (0, 0)), mode="edge")
        w = np.pad(w, ((0, ph), (0, pw)), mode="edge")
        c = (c[0::2, 0::2] + c[1::2, 0::2] + c[0::2, 1::2] + c[1::2, 1::2]) / 4
        w = (w[0::2, 0::2] + w[1::2, 0::2] + w[0::2, 1::2] + w[1::2, 1::2]) / 4
    c, w = levels[-1]
    col = c / np.maximum(w, 1e-6)[..., None]
    for c, w in reversed(levels[:-1]):
        up = np.stack([_resize(col[..., i], w.shape[1], w.shape[0], Image.BILINEAR) for i in range(3)], 2)
        col = c + (1 - np.minimum(w, 1))[..., None] * up
    return np.where(valid[..., None], rgb, col).astype(np.float32)


def _edge_modes(img):
    """Per axis: "wrap" when the texture repeats (its two edges match), else "symmetric"."""
    import numpy as np

    modes = []
    for axis in (0, 1):
        if img.shape[axis] < 4:
            modes.append("symmetric")
            continue
        edge = np.abs(img.take(0, axis) - img.take(-1, axis)).mean()
        inner = np.abs(np.diff(img, axis=axis)).mean()
        modes.append("wrap" if edge <= 1.5 * inner + 0.004 else "symmetric")
    return modes


def run_model(up, img, modes):
    """Upscales img (H, W, 3) with a border, so the model sees the next pixels at the edges
    (the repeated texture, or a mirror) and not black: no dark lines or seams at the edges."""
    import numpy as np

    h, w, _ = img.shape
    py, px = min(16, h * 4), min(16, w * 4)
    img = np.pad(img, ((py, py), (0, 0), (0, 0)), mode=modes[0])
    img = np.pad(img, ((0, 0), (px, px), (0, 0)), mode=modes[1])
    s = up.scale
    return up.run(img)[py * s:(py + h) * s, px * s:(px + w) * s]


def upscale_to(up, img, modes, tw, th):
    """img (H, W, C) -> (th, tw, C). Above the model scale (6x, 8x with a 4x model) a second pass
    runs on the first result, made smaller to target / model scale: 8x = 4x, down to 2x, 4x."""
    import numpy as np

    out = run_model(up, img, modes)
    if tw > out.shape[1] * 1.01 or th > out.shape[0] * 1.01:
        s = up.scale
        mw, mh = max(1, -(-tw // s)), max(1, -(-th // s))
        mid = np.stack([_resize(c, mw, mh) for c in out.transpose(2, 0, 1)], 2)
        out = run_model(up, np.clip(mid, 0, 1), modes)
    return np.stack([_resize(c, tw, th) for c in out.transpose(2, 0, 1)], 2)


def _resize(channel, tw, th, method=None):
    import numpy as np
    from PIL import Image

    if channel.shape[1] == tw and channel.shape[0] == th:
        return channel
    return np.asarray(Image.fromarray(channel.astype(np.float32), "F").resize(
        (tw, th), Image.LANCZOS if method is None else method))


def gaussian_blur(img, sigma):
    """Gaussian blur of a float (H, W) array, mirrored edges (numpy only)."""
    import numpy as np

    r = max(1, int(sigma * 3 + 0.5))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2).astype(np.float32)
    k /= k.sum()
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        p = np.pad(img, pad, mode="symmetric")
        n = img.shape[axis]
        acc = np.zeros_like(img)
        for i, w in enumerate(k):
            acc += w * (p[i:i + n] if axis == 0 else p[:, i:i + n])
        img = acc
    return img


def _smoothstep(x, lo, hi):
    import numpy as np

    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def upscale_texture(up, tex, png_path, scale, max_size):
    """Writes the upscaled PNG. Returns True for a cut-out texture (alpha only 0 or 255)."""
    import numpy as np
    from PIL import Image

    rgba = gxtex.decode(tex.width, tex.height, tex.fmt, tex.data, tex.tlut or None, tex.tlut_format)
    src = np.frombuffer(bytes(rgba), np.uint8).reshape(tex.height, tex.width, 4)
    tw, th = target_size(tex.width, tex.height, scale, max_size)
    rgb = src[:, :, :3].astype(np.float32) / 255.0
    alpha = src[:, :, 3]
    grey = tex.fmt in (gxtex.I4, gxtex.I8)  # intensity formats: alpha = intensity
    has_alpha = not grey and alpha.min() < 255
    values = np.unique(alpha)
    cutout = has_alpha and len(values) <= 2 and values[0] == 0 and values[-1] == 255
    if has_alpha:
        rgb = fill_transparent(rgb, alpha > 0)
    modes = _edge_modes(rgb)

    color = upscale_to(up, rgb, modes, tw, th)
    color = np.clip(color, 0, 1)
    if grey:
        lum = color @ np.array([0.299, 0.587, 0.114], np.float32)
        out = np.stack([lum] * 4, 2)
    elif not has_alpha:
        out = color
    else:
        a = alpha.astype(np.float32) / 255.0
        if cutout:
            # 1 bit alpha (CMPR, RGB5A3 cut-outs): scale, blur away the pixel steps, then make
            # the edge sharp again (about 1.5 pixels wide): smooth round outlines.
            f = tw / tex.width
            big = gaussian_blur(np.clip(_resize(a, tw, th), 0, 1), max(f * 0.5, 1.0))
            big = _smoothstep(big, 0.5 - 0.75 / max(f * 0.5, 1.0) * 0.5, 0.5 + 0.75 / max(f * 0.5, 1.0) * 0.5)
        else:
            # Soft alpha goes through the model too: smooth round edges, not the steps of
            # the small original. The colour of the edges comes from the premultiplied colour
            # (colour x alpha), like a normal resize: faint edge pixels keep their weight.
            big = np.clip(upscale_to(up, np.repeat(a[..., None], 3, 2), modes, tw, th).mean(2), 0, 1)
            pm = upscale_to(up, rgb * a[..., None], modes, tw, th)
            straight = np.clip(pm / np.maximum(big, 1e-3)[..., None], 0, 1)
            w = np.clip((big - 0.02) / 0.2, 0, 1)[..., None]
            color = w * straight + (1 - w) * color
        out = np.concatenate([color, np.clip(big, 0, 1)[..., None]], 2)
    img = Image.fromarray((out * 255.0 + 0.5).astype(np.uint8), "RGBA" if out.shape[2] == 4 else "RGB")
    png_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = png_path.with_suffix(".tmp.png")
    img.save(tmp, compress_level=1)
    os.replace(tmp, png_path)
    return cutout


_W = {}


def _worker_init(model, device, scale, max_size):
    _W.update(up=Upscaler(model, device), scale=scale, max_size=max_size)


def _worker_run(item):
    tex, png, source = item
    try:
        cutout = upscale_texture(_W["up"], tex, png, _W["scale"], _W["max_size"])
        return source, png, cutout, None
    except Exception as e:  # keep going: one bad texture must not stop the build
        return source, png, False, str(e) or type(e).__name__


# ---------------------------------------------------------------------------------------------
# Encode (texconv)

def encode(texconv, jobs_list, encode_jobs, cutouts=()):
    """jobs_list: (png path, dds folder). Runs texconv in batches of 8 files, encode_jobs at a time.
    Cut-out textures keep their alpha coverage in the mip levels (they do not fade at a distance)."""
    batches = {}
    for png, folder in jobs_list:
        batches.setdefault((folder, png.stem in cutouts), []).append(png)
    work = []
    for (folder, cut), pngs in batches.items():
        for i in range(0, len(pngs), 8):
            work.append((folder, cut, pngs[i:i + 8]))
    running, done, total = [], 0, len(jobs_list)
    flags = ["-nologo", "-y", "-f", "BC7_UNORM", "-m", "0"]
    while work or running:
        while work and len(running) < encode_jobs:
            folder, cut, pngs = work.pop(0)
            folder.mkdir(parents=True, exist_ok=True)
            extra = ["--keep-coverage", "0.5"] if cut else []
            cmd = [str(texconv), *flags, *extra, "-o", str(folder), *[str(p) for p in pngs]]
            running.append((subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE), pngs))
        time.sleep(0.05)
        for proc, pngs in list(running):
            if proc.poll() is None:
                continue
            running.remove((proc, pngs))
            if proc.returncode:
                err = proc.stderr.read().decode(errors="replace").strip()
                log(f"FAIL texconv on {pngs[0].name} (+{len(pngs) - 1}): {err[:200]}")
            done += len(pngs)
            if done % 64 < len(pngs) or done == total:
                log(f"{done}/{total} encoded")


# ---------------------------------------------------------------------------------------------
# Commands

def cmd_info(args):
    import platform

    log(f"python {platform.python_version()}")
    try:
        import torch

        log(f"torch {torch.__version__}")
        try:
            _, label = pick_device(args.device)
            log(f"auto picks: {label}")
        except SystemExit as e:
            log(str(e))
    except ImportError:
        log("torch: not installed")
    log(f"model: {args.model or default_model()}")
    log(f"texconv: {args.texconv or default_texconv()}")


def cmd_scan(args):
    rows = scan(args.game, args.min_size, args.all)
    out = Path(args.out) if args.out else None
    if out:
        write_manifest(rows, out)
    packed = sum(r["decision"] == "pack" for r in rows)
    log(f"{len(rows)} textures, {packed} to upscale" + (f", list in {out}" if out else ""))


def cmd_make(args):
    start = time.time()
    game, pack = Path(args.game).resolve(), Path(args.pack).resolve()
    if not any(r.exists() for r in game_roots(game)):
        raise SystemExit(f"no game files in {game}")
    if game in pack.parents:
        raise SystemExit("the pack folder must not be inside the game folder")
    model = Path(args.model) if args.model else default_model()
    texconv = Path(args.texconv) if args.texconv else default_texconv()
    if not model or not model.exists():
        raise SystemExit("no upscale model (.safetensors or .pth): use --model")
    if not texconv or not texconv.exists():
        raise SystemExit("texconv not found: use --texconv")
    work = Path(args.work) if args.work else pack.parent / (pack.name + ".work")
    png_root = work / "png"

    log("game: My Life as a King (WiiWare)")
    rows = scan(game, args.min_size, args.all)
    write_manifest(rows, work / "manifest.csv")
    todo = [r for r in rows if r["decision"] == "pack" and (not args.only or args.only in r["source"])]
    log(f"{len(todo)} colour textures at {args.scale}x")

    # A work folder from an older upscale method: make every texture again.
    method_file = work / "method.txt"
    old = method_file.read_text(encoding="utf-8").strip() if method_file.exists() else None
    if old != METHOD and (png_root.exists() or any(pack.rglob("tex1_*.dds"))):
        log("the upscale method changed: all textures are made again")
        shutil.rmtree(png_root, ignore_errors=True)
        (work / CUTOUT_LIST).unlink(missing_ok=True)
        for dds in pack.rglob("tex1_*.dds"):  # files of this builder only
            dds.unlink()
        for folder in sorted((d for d in pack.rglob("*") if d.is_dir()), reverse=True):
            if not any(folder.iterdir()):
                folder.rmdir()
    work.mkdir(parents=True, exist_ok=True)
    method_file.write_text(METHOD + "\n", encoding="utf-8")
    cutout_file = work / CUTOUT_LIST
    cutouts = set(cutout_file.read_text(encoding="utf-8").split()) if cutout_file.exists() else set()

    # 1. upscale
    pending = [r for r in todo if not (png_root / category(r["source"]) / (r["name"] + ".png")).exists()]
    if len(pending) < len(todo):
        log(f"{len(todo) - len(pending)} of {len(todo)} already done")
    if pending:
        jobs = max(1, args.jobs)
        work_items = [(r["tex"], png_root / category(r["source"]) / (r["name"] + ".png"), r["source"])
                      for r in pending]
        t0, new = time.time(), 0
        if jobs == 1:
            _worker_init(str(model), args.device, args.scale, args.max_size)
            log(f"{model.name} x{_W['up'].scale} on {_W['up'].label}")
            results = map(_worker_run, work_items)
        else:
            import multiprocessing as mp

            log(f"{model.name} in {jobs} processes")
            pool = mp.get_context("spawn").Pool(jobs, _worker_init, (str(model), args.device, args.scale,
                                                                     args.max_size))
            results = pool.imap_unordered(_worker_run, work_items)
        for i, (source, png, cutout, error) in enumerate(results, 1):
            if error:
                log(f"FAIL {source}: {error}")
            else:
                new += 1
                if cutout:
                    cutouts.add(png.stem)
                    with open(cutout_file, "a", encoding="utf-8") as f:
                        f.write(png.stem + "\n")
            if i % 25 == 0 or i == len(pending):
                spent = (time.time() - t0) / 60
                left = spent / i * (len(pending) - i)
                log(f"{i}/{len(pending)} done, {spent:.1f} min, about {left:.1f} min left")
        if jobs > 1:
            pool.close()
            pool.join()
        log(f"finished: {new} new in {(time.time() - t0) / 60:.1f} min")

    # 2. encode
    jobs = []
    for r in todo:
        cat = category(r["source"])
        png = png_root / cat / (r["name"] + ".png")
        if png.exists() and not (pack / cat / (r["name"] + ".dds")).exists():
            jobs.append((png, pack / cat))
    if jobs:
        encode(texconv, jobs, args.encode_jobs, cutouts)

    count = sum(1 for _ in pack.rglob("tex1_*.dds"))
    size = sum(p.stat().st_size for p in pack.rglob("tex1_*.dds"))
    pack.mkdir(parents=True, exist_ok=True)
    (pack / PACK_INFO).write_text(
        f"KingLife texture pack\nmodel: {model.name}\nscale: {args.scale}x\nmax size: {args.max_size}\n"
        f"textures: {count}\nbuilt: {time.strftime('%Y-%m-%d %H:%M')}\n", encoding="utf-8")
    if args.clean:
        shutil.rmtree(png_root, ignore_errors=True)
    log(f"index: {count} textures")
    log(f"done in {(time.time() - start) / 60:.1f} min: {pack} ({size / 1048576:.0f} MB)")


def main(argv=None):
    p = argparse.ArgumentParser(description="KingLife texture pack builder")
    p.add_argument("--device", default="auto", choices=["auto", "cuda", "directml", "cpu"])
    p.add_argument("--model", help="upscale model (.safetensors/.pth), default 4x-UltraSharp in models/")
    p.add_argument("--texconv", help="texconv executable, default bin/texconv.exe")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("info")

    s = sub.add_parser("scan")
    s.add_argument("game")
    s.add_argument("out", nargs="?")
    s.add_argument("--min-size", type=int, default=1)
    s.add_argument("--all", action="store_true")

    m = sub.add_parser("make")
    m.add_argument("game", help="folder with content/ (the port's lifeking-data folder)")
    m.add_argument("pack", help="new pack folder, e.g. ...\\texture_packs\\UltraSharp 4x")
    m.add_argument("--scale", type=int, choices=[2, 4, 6, 8], default=4,
                   help="6 and 8 run the 4x model twice (slower, bigger pack)")
    m.add_argument("--max-size", type=int, choices=[2048, 4096, 8192], default=4096)
    m.add_argument("--min-size", type=int, default=1, help="leave out textures smaller than this (pixels)")
    m.add_argument("--jobs", type=int, default=1, help="upscale processes sharing the GPU (1 for CPU)")
    m.add_argument("--encode-jobs", type=int, default=6)
    m.add_argument("--all", action="store_true", help="also the smallest textures")
    m.add_argument("--only", help="only textures whose source path contains this text")
    m.add_argument("--work", help="work folder, default <pack>.work")
    m.add_argument("--clean", action="store_true", help="delete the work PNGs when done")

    args = p.parse_args(argv)
    {"info": cmd_info, "scan": cmd_scan, "make": cmd_make}[args.command](args)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("stopped: run the same command again to continue")
        sys.exit(130)
