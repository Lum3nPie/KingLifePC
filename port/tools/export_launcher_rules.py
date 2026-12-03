#!/usr/bin/env python3
"""Write the patch rules of make_fps60_scripts.py as JSON for the KingLife launcher (launcher/Core/ScriptPatcher.cs).

The launcher makes the patched archives (60 FPS, Options menu, mouse...) on the player's PC from their
own dump, so it needs the rules, not the patched archives. This export keeps make_fps60_scripts.py the
one source of the rules. Byte strings are base64; class replacements hold the .nut files of this folder.

Usage: python export_launcher_rules.py <out.json>
"""
import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_fps60_scripts as m  # noqa: E402


def b(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def main():
    out = {
        "rules": [{"pattern": b(p), "replacement": b(r), "count": c, "what": w} for p, r, c, w in m.RULES],
        "sized_rules": [{"pattern": b(p), "replacement": b(r), "count": c, "what": w, "script": s}
                        for p, r, c, w, s in m.SIZED_RULES],
        "class_rules": [{"start": b(st), "end": b(e), "replacement": b(m.crlf(name)), "count": c, "what": w, "script": s}
                        for st, e, name, c, w, s in m.CLASS_RULES],
    }
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{len(out['rules'])} + {len(out['sized_rules'])} + {len(out['class_rules'])} rules written to {sys.argv[1]}")


if __name__ == "__main__":
    main()
