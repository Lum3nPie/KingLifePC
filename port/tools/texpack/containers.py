# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds the GX textures in the KingLife game files.

Walks folders and the containers the game uses, recursively:
  U8 archives (.app contents, .arc), Nintendo LZ10/LZ11 (".press", "LZ77" archives),
  TPL, BRRES (TEX0 + PLT0), BREFT (effect textures).
Each texture comes out as a Texture with its raw GX data, the way the game gives it to GX.
Read only: the game files are never changed.
"""
import struct
from dataclasses import dataclass
from pathlib import Path

import gxtex


@dataclass
class Texture:
    source: str          # where it was found, e.g. "content/00000002.app/menu/menu_eu.arc/x.tpl#0"
    width: int
    height: int
    fmt: int
    levels: int
    data: bytes          # all levels, raw GX
    tlut: bytes = b""    # raw palette (big endian 16 bit entries)
    tlut_format: int = gxtex.TLUT_RGB5A3

    def name(self, ext=".dds"):
        return gxtex.replacement_name(self.width, self.height, self.fmt, self.data, self.tlut or None, ext)


def _u8_files(data):
    magic, root_off = struct.unpack_from(">II", data, 0)
    if magic != 0x55AA382D:
        return
    total = struct.unpack_from(">I", data, root_off + 8)[0]
    strings = root_off + total * 12
    stack = [("", total)]
    for i in range(1, total):
        while stack and i >= stack[-1][1]:
            stack.pop()
        kind_name, a, b = struct.unpack_from(">III", data, root_off + i * 12)
        end = data.index(b"\0", strings + (kind_name & 0xFFFFFF))
        name = data[strings + (kind_name & 0xFFFFFF):end].decode("latin-1")
        parent = stack[-1][0]
        path = f"{parent}/{name}" if parent else name
        if kind_name >> 24 == 1:
            stack.append((path, b))
        else:
            yield path, data[a:a + b]


def _lz_decompress(src):
    kind = src[0]
    size = int.from_bytes(src[1:4], "little")
    pos = 4
    if size == 0:
        size = int.from_bytes(src[4:8], "little")
        pos = 8
    out = bytearray()
    while len(out) < size:
        flags = src[pos]
        pos += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if not flags & (0x80 >> bit):
                out.append(src[pos])
                pos += 1
                continue
            if kind == 0x10:
                b0, b1 = src[pos], src[pos + 1]
                pos += 2
                length = (b0 >> 4) + 3
                disp = ((b0 & 15) << 8 | b1) + 1
            else:
                b0 = src[pos]
                ind = b0 >> 4
                if ind == 0:
                    length = (((b0 & 15) << 4) | (src[pos + 1] >> 4)) + 0x11
                    disp = (((src[pos + 1] & 15) << 8) | src[pos + 2]) + 1
                    pos += 3
                elif ind == 1:
                    length = (((b0 & 15) << 12) | (src[pos + 1] << 4) | (src[pos + 2] >> 4)) + 0x111
                    disp = (((src[pos + 2] & 15) << 8) | src[pos + 3]) + 1
                    pos += 4
                else:
                    length = ind + 1
                    disp = (((b0 & 15) << 8) | src[pos + 1]) + 1
                    pos += 2
            start = len(out) - disp
            for k in range(length):
                out.append(out[start + k])
    return bytes(out)


def _maybe_decompress(data):
    """LZ10/LZ11 data, with or without a "LZ77" prefix. Returns None when it is not compressed."""
    if data[:4] == b"LZ77":
        data = data[4:]
    if len(data) < 8 or data[0] not in (0x10, 0x11):
        return None
    size = int.from_bytes(data[1:4], "little") or int.from_bytes(data[4:8], "little")
    if size == 0 or size > 64 * 1024 * 1024 or size < len(data) // 2:
        return None
    try:
        out = _lz_decompress(data)
    except IndexError:
        return None
    return out if len(out) == size else None


def _tpl(source, data):
    count, table = struct.unpack_from(">II", data, 4)
    for i in range(count):
        img_off, pal_off = struct.unpack_from(">II", data, table + i * 8)
        height, width, fmt, data_off = struct.unpack_from(">HHII", data, img_off)
        min_filter, mag_filter = struct.unpack_from(">II", data, img_off + 0x14)
        min_lod, max_lod = data[img_off + 0x21], data[img_off + 0x22]
        if not gxtex.is_supported(fmt):
            continue
        levels = max(max_lod - min_lod + 1, 1) if min_filter > 1 else 1
        size = gxtex.total_size(width, height, fmt, levels)
        tlut, tlut_format = b"", gxtex.TLUT_RGB5A3
        if fmt in gxtex.PALETTE_FORMATS and pal_off:
            entries, _, _, tlut_format, pal_data = struct.unpack_from(">HBBII", data, pal_off)
            tlut = data[pal_data:pal_data + entries * 2]
        yield Texture(f"{source}#{i}", width, height, fmt, levels, data[data_off:data_off + size], tlut, tlut_format)


def _brres_group(data, group_off):
    """(name, absolute data offset) for each entry of a BRRES index group."""
    _, count = struct.unpack_from(">II", data, group_off)
    for i in range(1, count + 1):
        e = group_off + 8 + i * 16
        name_off, data_off = struct.unpack_from(">II", data, e + 8)
        name_pos = group_off + name_off
        end = data.index(b"\0", name_pos)
        yield data[name_pos:end].decode("latin-1"), group_off + data_off


def _brres(source, data):
    root = struct.unpack_from(">H", data, 0x0C)[0]
    if data[root:root + 4] != b"root":
        return
    textures, palettes = {}, {}
    for folder, sub in _brres_group(data, root + 8):
        for name, off in _brres_group(data, sub):
            magic = data[off:off + 4]
            if magic == b"TEX0":
                textures[name] = off
            elif magic == b"PLT0":
                palettes[name] = off
    for name, off in textures.items():
        data_off, = struct.unpack_from(">I", data, off + 0x10)
        width, height, fmt, levels = struct.unpack_from(">HHII", data, off + 0x1C)
        if not gxtex.is_supported(fmt):
            continue
        size = gxtex.total_size(width, height, fmt, levels)
        tlut, tlut_format = b"", gxtex.TLUT_RGB5A3
        if fmt in gxtex.PALETTE_FORMATS and name in palettes:
            p = palettes[name]
            p_data, = struct.unpack_from(">I", data, p + 0x10)
            tlut_format, entries = struct.unpack_from(">IH", data, p + 0x18)
            tlut = data[p + p_data:p + p_data + entries * 2]
        yield Texture(f"{source}/{name}", width, height, fmt, levels, data[off + data_off:off + data_off + size],
                      tlut, tlut_format)


def _breft(source, data):
    block = 0x10
    if data[block:block + 4] != b"REFT":
        return
    table = block + 8 + struct.unpack_from(">I", data, block + 8)[0]
    _, count = struct.unpack_from(">IH", data, table)
    p = table + 8
    for _ in range(count):
        n = struct.unpack_from(">H", data, p)[0]
        name = data[p + 2:p + 2 + n].split(b"\0")[0].decode("latin-1")
        off, size = struct.unpack_from(">II", data, p + 2 + n)
        p += 2 + n + 8
        h = table + off
        width, height, data_size, fmt, tlut_format, tlut_entries, tlut_size = struct.unpack_from(
            ">HHIBBHI", data, h + 4)
        if not gxtex.is_supported(fmt):
            continue
        tex = data[h + 0x20:h + 0x20 + data_size]
        tlut = data[h + 0x20 + data_size:h + 0x20 + data_size + tlut_size] if tlut_size else b""
        levels = 1
        while gxtex.total_size(width, height, fmt, levels + 1) <= data_size and levels < 11:
            levels += 1
        yield Texture(f"{source}/{name}", width, height, fmt, levels, tex, tlut, tlut_format)


def _huffman_decompress(src, pos):
    """Nintendo CX Huffman (0x24 / 0x28) at src[pos]. Returns (data, end position)."""
    bits = src[pos] & 15
    size = int.from_bytes(src[pos + 1:pos + 4], "little")
    pos += 4
    if size == 0:
        size = int.from_bytes(src[pos:pos + 4], "little")
        pos += 4
    tree = pos
    stream = tree + (src[tree] + 1) * 2
    # Code table: walk the tree once, then decode with a lookup on the next `depth` bits.
    codes = []

    def visit(node, code, length):
        value = src[node]
        child = (node & ~1) + (value & 0x3F) * 2 + 2
        for side in (0, 1):
            if value & (0x80 >> side):
                codes.append((code << 1 | side, length + 1, src[child + side]))
            else:
                visit(child + side, code << 1 | side, length + 1)

    visit(tree + 1, 0, 0)
    depth = max(c[1] for c in codes)
    if depth > 20:
        raise ValueError("Huffman tree too deep")
    table = [None] * (1 << depth)
    for code, length, value in codes:
        first = code << (depth - length)
        for i in range(1 << (depth - length)):
            table[first + i] = (value, length)
    # The bit stream is 32 bit little endian words, read from the high bit: make it big endian.
    words = (size * bits + 31) // 32 + 1
    raw = bytearray(src[stream:stream + words * 4])
    raw += b"\0" * (words * 4 - len(raw) + 4)
    for i in range(0, words * 4, 4):
        raw[i:i + 4] = raw[i:i + 4][::-1]
    out = bytearray(size)
    count = size * 8 // bits
    bitpos, mask = 0, (1 << depth) - 1
    # Read 512 bytes at a time into an integer, so each lookup is a small shift.
    base, end, chunk, chunk_bits = 0, -1, 0, 0
    nibble = 0
    for i in range(count):
        if bitpos + depth > end:
            first = bitpos >> 3
            seg = raw[first:first + 512]
            chunk, chunk_bits, base = int.from_bytes(seg, "big"), len(seg) * 8, first * 8
            end = base + chunk_bits
        value, length = table[(chunk >> (chunk_bits - (bitpos - base) - depth)) & mask]
        bitpos += length
        if bits == 8:
            out[i] = value
        elif i & 1:
            out[i >> 1] = nibble | value << 4
        else:
            nibble = value
    return bytes(out), stream + words * 4


def _rl_decompress(src):
    size = int.from_bytes(src[1:4], "little")
    pos, out = 4, bytearray()
    while len(out) < size:
        flag = src[pos]
        pos += 1
        if flag & 0x80:
            out += bytes([src[pos]]) * ((flag & 0x7F) + 3)
            pos += 1
        else:
            n = (flag & 0x7F) + 1
            out += src[pos:pos + n]
            pos += n
    return bytes(out[:size])


def _font(source, data):
    """NW4R fonts: RFNT (raw sheets) and RFNA (each sheet compressed). One texture per sheet:
    the game gives each sheet to GX on its own."""
    header_size, blocks = struct.unpack_from(">HH", data, 0x0C)
    off = header_size
    for _ in range(blocks):
        magic, size = data[off:off + 4], struct.unpack_from(">I", data, off + 4)[0]
        if magic == b"TGLP":
            sheet_size, sheet_num, sheet_fmt = struct.unpack_from(">IHH", data, off + 12)
            width, height, image = struct.unpack_from(">HHI", data, off + 24)
            fmt, compressed = sheet_fmt & 0x7FFF, bool(sheet_fmt & 0x8000)
            if not gxtex.is_supported(fmt) or sheet_size != gxtex.total_size(width, height, fmt, 1):
                return
            pos = image
            for i in range(sheet_num):
                if not compressed:
                    sheet = data[pos:pos + sheet_size]
                    pos += sheet_size
                else:
                    comp = struct.unpack_from(">I", data, pos)[0]
                    stream = data[pos + 4:pos + 4 + comp]
                    kind = stream[0] & 0xF0
                    if kind == 0x20:
                        sheet, _ = _huffman_decompress(stream, 0)
                    elif kind == 0x10:
                        sheet = _lz_decompress(stream)
                    elif kind == 0x30:
                        sheet = _rl_decompress(stream)
                    else:
                        raise ValueError(f"sheet {i}: unknown compression {stream[0]:#x}")
                    pos += 4 + comp
                if len(sheet) != sheet_size:
                    raise ValueError(f"sheet {i}: {len(sheet)} bytes, not {sheet_size}")
                yield Texture(f"{source}#sheet{i}", width, height, fmt, 1, sheet)
            return
        off += size


def walk_bytes(source, data, depth=0):
    if depth > 8 or len(data) < 16:
        return
    magic = data[:4]
    try:
        if magic == b"\x55\xAA\x38\x2D":
            for path, sub in _u8_files(data):
                yield from walk_bytes(f"{source}/{path}", sub, depth + 1)
        elif magic == b"\x00\x20\xAF\x30":
            yield from _tpl(source, data)
        elif magic == b"bres":
            yield from _brres(source, data)
        elif magic == b"REFT":
            yield from _breft(source, data)
        elif magic in (b"RFNT", b"RFNA"):
            yield from _font(source, data)
        else:
            unpacked = _maybe_decompress(data)
            if unpacked is not None:
                yield from walk_bytes(source, unpacked, depth + 1)
    except (struct.error, ValueError, IndexError) as e:
        print(f"WARN {source}: {e}", flush=True)


SKIP_SUFFIXES = {".png", ".dds", ".json", ".txt", ".nut", ".xml", ".csv", ".bwav", ".brsar", ".brstm", ".mid"}


def walk_folder(root):
    root = Path(root)
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        rel = path.relative_to(root).as_posix()
        yield from walk_bytes(rel, path.read_bytes())
