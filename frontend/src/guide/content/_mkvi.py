# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from deep_translator import MyMemoryTranslator

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / '_vi_cache.json'
EN = (ROOT / 'manual.en.ts').read_text(encoding='utf-8')
translator = MyMemoryTranslator(source='en-GB', target='vi-VN')
cache: dict[str, str] = {}
if CACHE.exists():
    cache = json.loads(CACHE.read_text(encoding='utf-8'))


def collect_strings(src: str) -> list[str]:
    out: list[str] = []
    for pat in (
        re.compile(r"(?:title|summary|question):\s+'((?:\\'|[^'])*)'"),
        re.compile(r"(?:detail|answer|description):\s*\n\s+'((?:\\'|[^'])*)'", re.M),
    ):
        out.extend(m.group(1).replace("\\'", "'") for m in pat.finditer(src))
    return list(dict.fromkeys(out))


def tr_one(text: str) -> str:
    if text in cache:
        return cache[text]
    for attempt in range(5):
        try:
            cache[text] = translator.translate(text[:4500])
            CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
            time.sleep(0.35)
            return cache[text]
        except Exception as e:
            print(f'retry {attempt} {e!s:.80}', file=sys.stderr, flush=True)
            time.sleep(1.5 * (attempt + 1))
    cache[text] = text
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding='utf-8')
    return text


def esc(s: str) -> str:
    return s.replace("'", "\\'")


def apply(src: str) -> str:
    def inline(m: re.Match[str]) -> str:
        key, raw = m.group(1), m.group(2)
        plain = raw.replace("\\'", "'")
        return f"{key}: '{esc(cache.get(plain, plain))}'"

    def multi(m: re.Match[str]) -> str:
        key, indent, raw = m.group(1), m.group(2), m.group(3)
        plain = raw.replace("\\'", "'")
        return f"{key}:\n{indent}'{esc(cache.get(plain, plain))}'"

    out = re.compile(r"(title|summary|question):\s+'((?:\\'|[^'])*)'").sub(inline, src)
    return re.compile(r"(detail|answer|description):\s*\n(\s+)'((?:\\'|[^'])*)'", re.M).sub(multi, out)


strings = collect_strings(EN)
for i, s in enumerate(strings, 1):
    tr_one(s)
    if i % 20 == 0 or i == len(strings):
        print(f'{i}/{len(strings)}', flush=True)

(ROOT / 'manual.vi.ts').write_text(apply(EN), encoding='utf-8')
print('done', file=sys.stderr)