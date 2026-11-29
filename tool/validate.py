"""neko_notes.json denetimi — uygulamadaki NekoNotesRepository.isValid ile AYNI kurallar.

Uygulama bu kurallardan birini tutmayan dosyanın TAMAMINI reddeder (eski sağlam havuz kalır).
Yayına girmeden önce burada yakalansın diye gece işi ve elle düzenleme bu betikten geçer.

Kullanım: python3 tool/validate.py [neko_notes.json]
"""
from __future__ import annotations

import json
import sys

SUPPORTED_SCHEMA = 1
LANGS = ["tr", "en", "ja", "de", "es", "fr"]
DEGREES = ["daikichi", "chukichi", "shokichi", "kichi", "suekichi", "kyo"]
CTX = {"any", "rain", "snow", "sunny", "cloudy", "taian", "butsumetsu", "ichiryu", "early", "late", "streak"}


def full(m) -> bool:
    return isinstance(m, dict) and all(isinstance(m.get(l), str) and m[l].strip() for l in LANGS)


def errors(root: dict) -> list[str]:
    e: list[str] = []
    if not isinstance(root.get("version"), int):
        e.append("version yok / sayı değil")
    if root.get("schema", 1) > SUPPORTED_SCHEMA:
        e.append("schema uygulamanın desteğinden yeni")
    for d in DEGREES + ["daikyo"]:
        if not full(root.get("degreeNames", {}).get(d)):
            e.append(f"degreeNames.{d} eksik dil")
    for k in ("todo", "lucky", "remedy"):
        if not full(root.get("labels", {}).get(k)):
            e.append(f"labels.{k} eksik dil")
    colors, items = root.get("colors", {}), root.get("items", {})
    e += [f"colors.{k} eksik dil" for k, v in colors.items() if not full(v)]
    e += [f"items.{k} eksik dil" for k, v in items.items() if not full(v)]
    cards = root.get("cards")
    if not isinstance(cards, list):
        return e + ["cards liste değil"]
    ids: set[str] = set()
    for c in cards:
        cid = c.get("id")
        if not isinstance(cid, str) or not cid or cid in ids:
            e.append(f"kimlik boş / tekrar: {cid}")
        ids.add(cid)
        if c.get("degree") not in DEGREES:
            e.append(f"{cid}: bilinmeyen derece {c.get('degree')}")
        if c.get("ctx") not in CTX:
            e.append(f"{cid}: bilinmeyen bağlam {c.get('ctx')}")
        if c.get("color") not in colors or c.get("item") not in items:
            e.append(f"{cid}: bilinmeyen renk/eşya")
        if not isinstance(c.get("time"), str):
            e.append(f"{cid}: saat yok")
        for f in ("text", "action"):
            if not full(c.get(f)):
                e.append(f"{cid}: {f} eksik dil")
        bad = c.get("degree") in ("suekichi", "kyo")
        if bad and not full(c.get("remedy")):
            e.append(f"{cid}: kötü derecede çare yok")
        if not bad and c.get("remedy") is not None and not full(c.get("remedy")):
            e.append(f"{cid}: çare eksik dil")
    for d in DEGREES:
        if not any(c.get("degree") == d and c.get("ctx") == "any" for c in cards):
            e.append(f"{d}: genel ('any') kart yok")
    return e


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "neko_notes.json"
    root = json.load(open(path, encoding="utf-8"))
    errs = errors(root)
    if errs:
        print("GEÇERSİZ — uygulama bu dosyayı reddeder:")
        for x in errs[:50]:
            print(" -", x)
        sys.exit(1)
    print(f"geçerli: sürüm {root['version']}, {len(root['cards'])} kart")


if __name__ == "__main__":
    main()
