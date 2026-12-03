# SPDX-License-Identifier: GPL-3.0-or-later
"""GX texture formats for the KingLife texture pack builder.

- buffer sizes as GXGetTexBufferSize computes them (tiled, padded),
- the replacement name the port computes at run time
  (aurora-main/lib/gfx/texture_replacement.cpp build_source_key / compute_referenced_tlut_hash),
- decoders from raw GX data (big endian, tiled) to RGBA8 bytes, in pure Python (no numpy needed).
"""
import struct

I4, I8, IA4, IA8, RGB565, RGB5A3, RGBA8, C4, C8, C14X2, CMPR = 0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 14
PALETTE_FORMATS = (C4, C8, C14X2)
TLUT_IA8, TLUT_RGB565, TLUT_RGB5A3 = 0, 1, 2

# format: (tile width, tile height, bytes per tile)
_TILES = {
    I4: (8, 8, 32), C4: (8, 8, 32), CMPR: (8, 8, 32),
    I8: (8, 4, 32), IA4: (8, 4, 32), C8: (8, 4, 32),
    IA8: (4, 4, 32), RGB565: (4, 4, 32), RGB5A3: (4, 4, 32), C14X2: (4, 4, 32),
    RGBA8: (4, 4, 64),
}
FORMAT_NAMES = {I4: "I4", I8: "I8", IA4: "IA4", IA8: "IA8", RGB565: "RGB565", RGB5A3: "RGB5A3",
                RGBA8: "RGBA8", C4: "C4", C8: "C8", C14X2: "C14X2", CMPR: "CMPR"}


def is_supported(fmt):
    return fmt in _TILES


def level_size(width, height, fmt):
    tw, th, tb = _TILES[fmt]
    return ((width + tw - 1) // tw) * ((height + th - 1) // th) * tb


def total_size(width, height, fmt, levels):
    size = 0
    for _ in range(max(levels, 1)):
        size += level_size(width, height, fmt)
        width, height = max(width // 2, 1), max(height // 2, 1)
    return size


# ---------------------------------------------------------------------------------------------
# XXH64 (seed 0). Uses the xxhash module when present (the kit has it), else pure Python.
try:
    import xxhash as _xxhash

    def xxh64(data):
        return _xxhash.xxh64_intdigest(data, 0)
except ImportError:  # pragma: no cover - pure Python fallback for machines without the kit
    _P1, _P2, _P3, _P4, _P5 = (0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9,
                               0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5)
    _M = (1 << 64) - 1

    def _rotl(x, r):
        return ((x << r) | (x >> (64 - r))) & _M

    def _round(acc, lane):
        acc = (acc + lane * _P2) & _M
        return (_rotl(acc, 31) * _P1) & _M

    def _merge(acc, val):
        acc ^= _round(0, val)
        return (acc * _P1 + _P4) & _M

    def xxh64(data, seed=0):
        data = bytes(data)
        n = len(data)
        p = 0
        if n >= 32:
            v1 = (seed + _P1 + _P2) & _M
            v2 = (seed + _P2) & _M
            v3 = seed
            v4 = (seed - _P1) & _M
            limit = n - 32
            unpack = struct.unpack_from
            while p <= limit:
                a, b, c, d = unpack("<QQQQ", data, p)
                v1 = _round(v1, a)
                v2 = _round(v2, b)
                v3 = _round(v3, c)
                v4 = _round(v4, d)
                p += 32
            h = (_rotl(v1, 1) + _rotl(v2, 7) + _rotl(v3, 12) + _rotl(v4, 18)) & _M
            h = _merge(h, v1)
            h = _merge(h, v2)
            h = _merge(h, v3)
            h = _merge(h, v4)
        else:
            h = (seed + _P5) & _M
        h = (h + n) & _M
        while p + 8 <= n:
            (k,) = struct.unpack_from("<Q", data, p)
            h ^= _round(0, k)
            h = (_rotl(h, 27) * _P1 + _P4) & _M
            p += 8
        if p + 4 <= n:
            (k,) = struct.unpack_from("<I", data, p)
            h ^= (k * _P1) & _M
            h = (_rotl(h, 23) * _P2 + _P3) & _M
            p += 4
        while p < n:
            h ^= (data[p] * _P5) & _M
            h = (_rotl(h, 11) * _P1) & _M
            p += 1
        h ^= h >> 33
        h = (h * _P2) & _M
        h ^= h >> 29
        h = (h * _P3) & _M
        h ^= h >> 32
        return h


def referenced_index_range(base, fmt):
    """Lowest and highest palette index used by the base level (padding included, as the port does)."""
    if fmt == C4:
        lo = min(min(b & 15, b >> 4) for b in base) if base else 0
        hi = max(max(b & 15, b >> 4) for b in base) if base else 0
        return lo, hi
    if fmt == C8:
        return (min(base), max(base)) if base else (0, 0)
    if fmt == C14X2:
        values = [v & 0x3FFF for v in struct.unpack(">%dH" % (len(base) // 2), base[: len(base) // 2 * 2])]
        return (min(values), max(values)) if values else (0, 0)
    raise ValueError("not a palette format")


def replacement_name(width, height, fmt, data, tlut=None, ext=".dds"):
    """The file name the port looks for: tex1_<w>x<h>_<hash>[_<tlut hash>]_<fmt><ext>."""
    base = bytes(data[: level_size(width, height, fmt)])
    tex_hash = xxh64(base)
    if fmt in PALETTE_FORMATS:
        tlut_hash = 0
        if tlut:
            lo, hi = referenced_index_range(base, fmt)
            start, end = 2 * lo, 2 * (hi + 1)
            if end <= len(tlut):
                tlut_hash = xxh64(bytes(tlut[start:end]))
        return "tex1_%dx%d_%016x_%016x_%d%s" % (width, height, tex_hash, tlut_hash, fmt, ext)
    return "tex1_%dx%d_%016x_%d%s" % (width, height, tex_hash, fmt, ext)


# ---------------------------------------------------------------------------------------------
# Decoders: return bytearray of width*height*4 RGBA8.

def _c3(v):  # 3 bits -> 8
    return (v << 5) | (v << 2) | (v >> 1)


def _c4(v):
    return v * 17


def _c5(v):
    return (v << 3) | (v >> 2)


def _c6(v):
    return (v << 2) | (v >> 4)


def _rgb565(v):
    return (_c5(v >> 11), _c6((v >> 5) & 63), _c5(v & 31), 255)


def _rgb5a3(v):
    if v & 0x8000:
        return (_c5((v >> 10) & 31), _c5((v >> 5) & 31), _c5(v & 31), 255)
    return (_c4((v >> 8) & 15), _c4((v >> 4) & 15), _c4(v & 15), _c3((v >> 12) & 7))


def _ia8(v):
    i = v & 255
    return (i, i, i, v >> 8)


def palette_colors(tlut, tlut_format):
    count = len(tlut) // 2
    values = struct.unpack(">%dH" % count, bytes(tlut[: count * 2]))
    conv = {TLUT_IA8: _ia8, TLUT_RGB565: _rgb565, TLUT_RGB5A3: _rgb5a3}.get(tlut_format, _rgb5a3)
    return [conv(v) for v in values]


def _tiles(width, height, fmt):
    tw, th, _ = _TILES[fmt]
    for ty in range(0, height, th):
        for tx in range(0, width, tw):
            yield tx, ty


def decode(width, height, fmt, data, tlut=None, tlut_format=TLUT_RGB5A3):
    out = bytearray(width * height * 4)
    data = memoryview(bytes(data))
    tw, th, tb = _TILES[fmt]
    pos = 0

    def put(x, y, rgba):
        if x < width and y < height:
            o = (y * width + x) * 4
            out[o:o + 4] = bytes(rgba)

    if fmt == CMPR:
        for tx, ty in _tiles(width, height, fmt):
            for sub in range(4):
                sx, sy = tx + (sub & 1) * 4, ty + (sub >> 1) * 4
                c0, c1, bits = struct.unpack_from(">HHI", data, pos)
                pos += 8
                p0, p1 = _rgb565(c0), _rgb565(c1)
                if c0 > c1:
                    p2 = tuple((2 * a + b) // 3 for a, b in zip(p0[:3], p1[:3])) + (255,)
                    p3 = tuple((a + 2 * b) // 3 for a, b in zip(p0[:3], p1[:3])) + (255,)
                else:
                    p2 = tuple((a + b) // 2 for a, b in zip(p0[:3], p1[:3])) + (255,)
                    p3 = (0, 0, 0, 0)
                pal = (p0, p1, p2, p3)
                for i in range(16):
                    put(sx + (i & 3), sy + (i >> 2), pal[(bits >> (30 - 2 * i)) & 3])
        return out

    colors = palette_colors(tlut, tlut_format) if fmt in PALETTE_FORMATS and tlut else None
    for tx, ty in _tiles(width, height, fmt):
        tile = data[pos:pos + tb]
        pos += tb
        if fmt == RGBA8:
            for i in range(16):
                a, r = tile[2 * i], tile[2 * i + 1]
                g, b = tile[32 + 2 * i], tile[32 + 2 * i + 1]
                put(tx + (i & 3), ty + (i >> 2), (r, g, b, a))
            continue
        n = tw * th
        for i in range(n):
            x, y = tx + i % tw, ty + i // tw
            if fmt in (I4, C4):
                byte = tile[i >> 1]
                v = (byte >> 4) if (i & 1) == 0 else (byte & 15)
                if fmt == I4:
                    c = _c4(v)
                    put(x, y, (c, c, c, c))
                else:
                    put(x, y, colors[v] if colors and v < len(colors) else (0, 0, 0, 0))
            elif fmt in (I8, C8):
                v = tile[i]
                if fmt == I8:
                    put(x, y, (v, v, v, v))
                else:
                    put(x, y, colors[v] if colors and v < len(colors) else (0, 0, 0, 0))
            elif fmt == IA4:
                v = tile[i]
                c = _c4(v & 15)
                put(x, y, (c, c, c, _c4(v >> 4)))
            else:
                v = (tile[2 * i] << 8) | tile[2 * i + 1]
                if fmt == IA8:
                    put(x, y, (tile[2 * i + 1],) * 3 + (tile[2 * i],))
                elif fmt == RGB565:
                    put(x, y, _rgb565(v))
                elif fmt == RGB5A3:
                    put(x, y, _rgb5a3(v))
                else:  # C14X2
                    v &= 0x3FFF
                    put(x, y, colors[v] if colors and v < len(colors) else (0, 0, 0, 0))
    return out


def write_png(path, width, height, rgba):
    """Minimal RGBA8 PNG writer (zlib only)."""
    import zlib

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(kind, body):
        c = struct.pack(">I", len(body)) + kind + body
        return c + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
