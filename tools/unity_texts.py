#!/usr/bin/env python3
"""SB6 Unity's texts (GameTextDatabase.cs, 4 languages) -> assets/texts.json: {class: {language: {name: text or list}}}.

    python tools/unity_texts.py [Unity project]
The ROM reads the JSON (tools/sb6/texts.py): this runs again only when Unity's texts change."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITY = sys.argv[1] if len(sys.argv) > 1 else "C:/Users/mauri/source/repos/Super-Bomberman-6-Unity"
LANGS = {"English": "en", "Japanese": "ja", "Spanish": "es", "PortugueseBr": "pt"}


def main():
    src = open(os.path.join(UNITY, "Assets/Scripts/Localization/GameTextDatabase.cs"), encoding="utf-8-sig").read()
    out = {}
    for m in re.finditer(r"private static readonly (\w+) (\w+) = new\(\)\s*\{(.*?)\n?\s*\};", src, re.S):
        lang = next(k for k in LANGS if m[2].startswith(k))
        d = out.setdefault(m[2][len(lang):], {}).setdefault(LANGS[lang], {})
        string = r'"(?:[^"\\]|\\.)*"'
        for f in re.finditer(r"(\w+) = (new\[\] \{[^}]*\}|(?:" + string + r"\s*\+?\s*)+)", m[3]):
            parts = [json.loads(s) for s in re.findall(string, f[2])]
            d[f[1]] = parts if f[2].startswith("new") else "".join(parts)
    with open(os.path.join(ROOT, "assets", "texts.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print({k: {l: len(v) for l, v in d.items()} for k, d in out.items()})


main()
