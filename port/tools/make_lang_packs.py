#!/usr/bin/env python3
"""Build the text language packs of the My Life as a King port.

The game shows English text only. Its text tables (.tbin, "LORD/TEXT") are inside the data archive
(content 2) and three add-on contents. The game keeps its locale EN_US (its scripts adjust the layout
for EN_US), so a language pack replaces the text of the *_en_us.tbin tables and keeps their names.

Source of a language: port/lifeking-lang/<language>/<table>.json, a list of {"id": int, "text": str}
(the format of trad/work/tables). <language> is a name of [console] language in Config.toml:
german, french, spanish or italian. An id or a table that is missing keeps the English text, so a
partial translation works.

Output: port/lifeking-mod60/lang/<language>/content/00000002.app and .../dlc/<pack>.app, made from
the 60 FPS archives (run after make_fps60_scripts.py) and from lifeking-data for the rest. When
[console] language names a language that has a pack, the runtime opens these archives in place of
the English ones (hle/storage/nand_isfs.cpp). The game reads its archives when it starts, so a
change of language applies after a restart. A report (report.txt) is written next to each pack:
characters that the game font does not have, {tags} that differ from English, lines much longer
than English.

Usage:
  python make_lang_packs.py                      build every language in port/lifeking-lang
  python make_lang_packs.py --make-test french   write a test language (pseudo-French: English
                                                 with French accents, between « »), then build
"""
import argparse
import json
import re
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import u8pack  # noqa: E402

LANGUAGES = ("german", "french", "spanish", "italian")

# table -> (folder, archives that hold it, file name in the archive)
TABLES = {
    "text0": ("content", ["00000002.app"], "text0_en_us.tbin"),
    "text1": ("content", ["00000002.app"], "text1_en_us.tbin"),
    "text2": ("content", ["00000002.app"], "text2_en_us.tbin"),
    "text3": ("content", ["00000002.app"], "text3_en_us.tbin"),
    "text4": ("content", ["00000002.app"], "text4_en_us.tbin"),
    "texte": ("content", ["00000002.app"], "texte_en_us.tbin"),
    "textVer2": ("dlc", ["00000008.app", "00000009.app", "0000000a.app"], "textVer2_en_us.tbin"),
    "textPack14": ("dlc", ["0000000e.app"], "textPack14_en_us.tbin"),
    "textPack15": ("dlc", ["0000000f.app"], "textPack15_en_us.tbin"),
}

# Technical entries that the test language keeps in English: the font test lines and the
# character tables of the name keyboard (text0), and keys such as "Monster_Attack".
TECHNICAL_IDS = set(range(1536, 1546)) | set(range(4850, 4864))
TECHNICAL_TEXT = re.compile(r"^(C\d+_MARKER|[A-Za-z]+(_[A-Za-z]+)+)$")
TAG = re.compile(r"\{[^{}]*\}")
LINE_BREAK = re.compile(r"\{ln\}|\n")


# ---------------------------------------------------------------- .tbin
def tbin_parse(data: bytes):
    """-> (header 0x30 bytes, [(id, text bytes, reserved)], tail after the last text)."""
    if data[:4] != b"LORD" or data[8:12] != b"TEXT":
        raise ValueError("not a LORD/TEXT table")
    first, end = struct.unpack_from(">II", data, 0x28)
    pool = 0x30 + 16 * (end - first)
    entries = []
    last_end = 0
    for i in range(end - first):
        eid, off, length = struct.unpack_from(">III", data, 0x30 + 16 * i)
        entries.append((eid, data[pool + off:pool + off + length], data[0x30 + 16 * i + 12:0x30 + 16 * i + 16]))
        last_end = max(last_end, off + length + 1)
    return data[:0x30], entries, data[pool + last_end:]


def tbin_build(header: bytes, entries, tail: bytes) -> bytes:
    table = bytearray(header)
    pool = bytearray()
    for eid, text, reserved in entries:
        table += struct.pack(">III", eid, len(pool), len(text)) + reserved
        pool += text + b"\0"
    return bytes(table + pool + tail)


# ---------------------------------------------------------------- font
def font_codes(brfna: bytes) -> set:
    """Character codes of a .brfna font (CMAP blocks)."""
    codes = set()
    pos = struct.unpack_from(">H", brfna, 0xC)[0]
    while pos + 8 <= len(brfna):
        magic = brfna[pos:pos + 4]
        size = struct.unpack_from(">I", brfna, pos + 4)[0]
        if size == 0:
            break
        block = brfna[pos + 8:pos + size]
        if magic == b"CMAP":
            lo, hi, method = struct.unpack_from(">HHH", block, 0)
            if method == 0:
                codes.update(range(lo, hi + 1))
            elif method == 1:
                for i in range(hi - lo + 1):
                    if struct.unpack_from(">H", block, 12 + 2 * i)[0] != 0xFFFF:
                        codes.add(lo + i)
            elif method == 2:
                count = struct.unpack_from(">H", block, 12)[0]
                for i in range(count):
                    codes.add(struct.unpack_from(">H", block, 14 + 4 * i)[0])
        pos += size
    return codes


# ---------------------------------------------------------------- test language
ACCENTS = str.maketrans("aeiouycAEIOUYC", "àéîôùÿçÀÉÎÔÙŸÇ")


def pseudo(text: str) -> str:
    """English with French accents outside the {tags}, between « » (shows text that does not come
    from the pack, and tests the accents and the guillemets)."""
    parts = []
    last = 0
    for m in TAG.finditer(text):
        parts.append(text[last:m.start()].translate(ACCENTS))
        parts.append(m.group(0))
        last = m.end()
    parts.append(text[last:].translate(ACCENTS))
    return "«" + "".join(parts) + "»"


def is_technical(eid: int, text: str) -> bool:
    return eid in TECHNICAL_IDS or not text.strip() or TECHNICAL_TEXT.match(text) is not None


# ---------------------------------------------------------------- build
def archive_path(folder: str, name: str, data_root: Path, mod_root: Path) -> Path:
    """The archive a pack is made from: the 60 FPS copy when there is one, else the original."""
    patched = mod_root / folder / name
    return patched if patched.is_file() else data_root / folder / name


def english_tables(data_root: Path, mod_root: Path) -> dict:
    """table -> parsed English .tbin (from its first archive)."""
    tables = {}
    for table, (folder, archives, file_name) in TABLES.items():
        path = archive_path(folder, archives[0], data_root, mod_root)
        if not path.is_file():
            continue
        files = u8pack.files(path.read_bytes())
        key = next((k for k in files if k.endswith("/" + file_name)), None)
        if key is not None:
            tables[table] = tbin_parse(files[key])
    return tables


def make_test(language: str, english: dict, lang_root: Path, force: bool) -> None:
    out = lang_root / language
    if out.is_dir() and any(out.glob("*.json")) and not force:
        sys.exit(f"{out} already has tables (a translation?). Use --force to replace them.")
    out.mkdir(parents=True, exist_ok=True)
    for table, (_header, entries, _tail) in english.items():
        items = []
        for eid, raw, _reserved in entries:
            text = raw.decode("utf-8")
            items.append({"id": eid, "text": text if is_technical(eid, text) else pseudo(text)})
        (out / f"{table}.json").write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "README.txt").write_text(
        "Test language made by make_lang_packs.py --make-test: English with French accents, between « ».\n"
        "Replace these files with the real translation (same names, same format).\n", encoding="utf-8")
    print(f"test language written to {out}")


def check(language: str, table: str, eid: int, english: str, text: str, glyphs: set, report: list) -> None:
    missing = sorted({c for c in TAG.sub("", text) if ord(c) >= 0x20 and glyphs is not None and ord(c) not in glyphs})
    if missing:
        report.append(f"[font] {table} {eid}: no glyph for {''.join(missing)!r}")
    if sorted(TAG.findall(text)) != sorted(TAG.findall(english)):
        report.append(f"[tags] {table} {eid}: {sorted(set(TAG.findall(english)) ^ set(TAG.findall(text)))}")
    if "\n" in english or "{ln}" in english:
        longest_en = max(len(TAG.sub("", line)) for line in LINE_BREAK.split(english))
        longest = max(len(TAG.sub("", line)) for line in LINE_BREAK.split(text))
        if longest_en >= 8 and longest > longest_en * 1.25 + 2:
            report.append(f"[width] {table} {eid}: a line has {longest} characters, English {longest_en}")


def build(language: str, english: dict, lang_root: Path, data_root: Path, mod_root: Path, glyphs: set) -> None:
    source = lang_root / language
    out = mod_root / "lang" / language
    report = []
    new_tables = {}
    for table, (header, entries, tail) in english.items():
        path = source / f"{table}.json"
        if not path.is_file():
            continue
        texts = {int(item["id"]): item["text"] for item in json.loads(path.read_text(encoding="utf-8"))}
        unknown = set(texts) - {eid for eid, _raw, _res in entries}
        if unknown:
            report.append(f"[ids] {table}: ids not in the English table: {sorted(unknown)[:10]}")
        rows = []
        kept = 0
        for eid, raw, reserved in entries:
            if eid in texts and texts[eid] != "":
                check(language, table, eid, raw.decode("utf-8"), texts[eid], glyphs, report)
                rows.append((eid, texts[eid].encode("utf-8"), reserved))
            else:
                kept += 1
                rows.append((eid, raw, reserved))
        new_tables[table] = tbin_build(header, rows, tail)
        print(f"{language}: {table} {len(entries) - kept} translated, {kept} English")
    if not new_tables:
        print(f"{language}: no tables in {source}, skipped")
        return
    by_archive = {}
    for table, blob in new_tables.items():
        folder, archives, file_name = TABLES[table]
        for name in archives:
            by_archive.setdefault((folder, name), {})[file_name] = blob
    for (folder, name), replace in sorted(by_archive.items()):
        path = archive_path(folder, name, data_root, mod_root)
        if not path.is_file():
            continue
        data = path.read_bytes()
        keys = {k: replace[k.rsplit("/", 1)[-1]] for k in u8pack.files(data) if k.rsplit("/", 1)[-1] in replace}
        (out / folder).mkdir(parents=True, exist_ok=True)
        (out / folder / name).write_bytes(u8pack.rebuild(data, keys))
        print(f"{language}: {folder}/{name} from {path}")
    (out / "report.txt").write_text(
        f"{language}: {len(report)} remarks\n" + "\n".join(report) + "\n", encoding="utf-8")
    print(f"{language}: {len(report)} remarks in {out / 'report.txt'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=HERE.parent / "lifeking-data")
    ap.add_argument("--mod", type=Path, default=HERE.parent / "lifeking-mod60")
    ap.add_argument("--lang", type=Path, default=HERE.parent / "lifeking-lang")
    ap.add_argument("--make-test", choices=LANGUAGES)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    english = english_tables(args.data, args.mod)
    if "text0" not in english:
        sys.exit("text0_en_us.tbin not found (port/lifeking-data/content/00000002.app)")
    if args.make_test:
        make_test(args.make_test, english, args.lang, args.force)
    # The game fonts (wbf1/wbf2.brfna) are in content 3. A character must be in both.
    glyphs = None
    fonts = archive_path("content", "00000003.app", args.data, args.mod)
    if fonts.is_file():
        for key, blob in u8pack.files(fonts.read_bytes()).items():
            if key.endswith(".brfna"):
                glyphs = font_codes(blob) if glyphs is None else glyphs & font_codes(blob)
    if glyphs is None:
        print("game fonts not found (content 3): no font check")
    for language in LANGUAGES:
        if (args.lang / language).is_dir():
            build(language, english, args.lang, args.data, args.mod, glyphs)
        elif (args.mod / "lang" / language).is_dir():
            shutil.rmtree(args.mod / "lang" / language)
            print(f"{language}: no source, old pack removed")


if __name__ == "__main__":
    main()
