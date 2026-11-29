"""Kedinin fal kartlarına yeni kart ekler (Gemini Flash-Lite) — GitHub Actions'ta haftalık çalışır.

İlke: derece, bağlam (ctx), konu, uğurlu renk / eşya / saat KODDAN gelir; model yalnız metni
(6 dilde cümle + bugün yap + kötü derecede çare) yazar. Puan ve derece hesabı uygulamada.
Üretilen her kart denetlenir; geçmeyen atılır. Dosya en sonda tool/validate.py'den geçmezse
hiçbir şey yazılmaz.

Kullanım: GEMINI_API_KEY=... python3 tool/generate.py [adet=24] [neko_notes.json]
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from validate import CTX, DEGREES, LANGS, errors  # noqa: E402

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
MAX_CARDS = 400  # havuz üst sınırı; aşılırsa en eski ÜRETİLMİŞ kart çıkar (elle yazılanlar kalır)
LANG_NAMES = {"tr": "Turkish", "en": "English", "ja": "Japanese", "de": "German", "es": "Spanish", "fr": "French"}
TOPICS = ["luck", "love", "money", "work", "health", "friends", "home"]
CTX_TEXT = {
    "any": "no special context — a normal day",
    "rain": "it is raining where the user is",
    "snow": "it is snowing where the user is",
    "sunny": "it is sunny and clear",
    "cloudy": "it is cloudy or foggy",
    "taian": "today is 大安 (taian), the luckiest day of the Japanese six-day calendar",
    "butsumetsu": "today is 仏滅 (butsumetsu), a quiet, unlucky day in the Japanese calendar",
    "ichiryu": "today is 一粒万倍日 (ichiryu manbai bi): small starts grow ten-thousandfold",
    "early": "the user opened the app early this morning (before 8:00)",
    "late": "the user opened the app late today (after 11:00)",
    "streak": "the user has visited several days in a row; write the literal placeholder {streak} where the number of days goes",
}
DEGREE_TEXT = {
    "daikichi": "大吉 great blessing (best)", "chukichi": "中吉 middle blessing", "shokichi": "小吉 small blessing",
    "kichi": "吉 blessing", "suekichi": "末吉 future blessing (a bit weak today)", "kyo": "凶 bad luck (worst)",
}
# Derece ağırlığı: havuzda az olan (derece, bağlam) önce dolar; kötü derecelerde de yeterli kart olsun.
MAX_LEN = {"text": {"ja": 70, "_": 130}, "action": {"ja": 28, "_": 60}, "remedy": {"ja": 45, "_": 95}}
BANNED = re.compile(r"\b(lotto|lottery|loto|lotería|loterie|piyango|casino|casino|kumar|bitcoin|crypto|kripto|"
                    r"doctor|doktor|médico|médecin|arzt|medicine|ilaç|medikament|death|ölüm|tod|muerte|mort)\b"
                    r"|宝くじ|カジノ|医者|薬|死", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        f: {"type": "OBJECT", "properties": {l: {"type": "STRING"} for l in LANGS}, "required": LANGS}
        for f in ("text", "action", "remedy")
    },
    "required": ["text", "action", "remedy"],
}


def prompt(degree: str, ctx: str, topic: str, color: str, item: str, examples: list[dict], avoid: list[str]) -> str:
    ex = "\n".join(
        f"- text: {c['text']['en']} | action: {c['action']['en']}" + (f" | remedy: {c['remedy']['en']}" if c.get("remedy") else "")
        for c in examples
    )
    av = "\n".join(f"- {t}" for t in avoid) or "- (none)"
    bad = degree in ("suekichi", "kyo")
    return f"""You are Maneki, a chubby ceramic lucky cat (maneki-neko) who writes a tiny daily fortune note.
The app has FIXED these facts; never change them or talk about probability:
- fortune degree: {DEGREE_TEXT[degree]}
- topic: {topic}
- today's context: {CTX_TEXT[ctx]}
- lucky color: {color}; lucky item: {item} (you may mention them, not required)

Write the SAME card in all six languages: {", ".join(f"{l}={LANG_NAMES[l]}" for l in LANGS)}.
Each language must read as if a native speaker wrote it (not a word-for-word translation).
- text: ONE vivid, concrete sentence in the cat's warm, playful voice, specific to the topic{"" if ctx == "any" else ", naturally using today's context"}. Max ~110 characters (Japanese ~50). No vague horoscope phrasing; at most one "might/could/-ebilir/かも".
- action: one tiny, doable thing for today, imperative (max ~45 characters, Japanese ~18).
- remedy: {"a gentle reframe + a small good deed or tying the omikuji (max ~80 characters, Japanese ~35)" if bad else "empty string in every language"}.
Japanese: natural casual-polite tone, kana where natural, an occasional 「にゃ」 is welcome.
Rules: no medical, legal or investment advice, no lottery or gambling, no numbers to bet on, no fear, threats or death, no certainty claims, no religion claims, no emojis{", keep the literal {streak} placeholder in every language" if ctx == "streak" else ""}.

Style examples (English only, for tone):
{ex}
Do NOT repeat or closely paraphrase these existing cards:
{av}"""


def call(text: str) -> dict:
    body = {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": SCHEMA, "temperature": 1.0},
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(body).encode(),
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"},
    )
    for attempt in range(3):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=90))
            return json.loads(d["candidates"][0]["content"]["parts"][0]["text"])
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 2:
                time.sleep(20 * (attempt + 1))
                continue
            raise SystemExit(f"Gemini HTTP {e.code}: {e.read()[:300]!r}")
    raise SystemExit("Gemini: yanıt yok")


def problems(card: dict) -> list[str]:
    p = []
    bad = card["degree"] in ("suekichi", "kyo")
    for f in ("text", "action", "remedy"):
        if f == "remedy" and not bad:
            continue
        for l in LANGS:
            s = (card[f] or {}).get(l, "").strip()
            if not s:
                p.append(f"{f}.{l} boş")
                continue
            lim = MAX_LEN[f].get(l, MAX_LEN[f]["_"])
            if len(s) > lim:
                p.append(f"{f}.{l} uzun ({len(s)}>{lim})")
            if BANNED.search(s):
                p.append(f"{f}.{l} yasak konu")
            if EMOJI.search(s):
                p.append(f"{f}.{l} emoji")
            if "{" in s.replace("{streak}", ""):
                p.append(f"{f}.{l} süslü parantez")
            if card["ctx"] != "streak" and "{streak}" in s:
                p.append(f"{f}.{l} gereksiz {{streak}}")
    if card["ctx"] == "streak" and not all("{streak}" in card["text"][l] for l in LANGS):
        p.append("text {streak} eksik")
    return p


def slots(cards: list[dict], n: int, rng: random.Random) -> list[tuple[str, str]]:
    """En az kartı olan (derece, bağlam) çiftleri önce; aynı turda bir çift en fazla iki kez."""
    count = collections.Counter((c["degree"], c["ctx"]) for c in cards)
    # Çelişen çiftler yok: en şanslı günde kötü fal, 仏滅'de büyük şans.
    clash = {("kyo", "taian"), ("suekichi", "taian"), ("daikichi", "butsumetsu")}
    pairs = [(d, x) for d in DEGREES for x in sorted(CTX) if (d, x) not in clash]
    out: list[tuple[str, str]] = []
    while len(out) < n:
        rng.shuffle(pairs)
        pairs.sort(key=lambda p: count[p] + out.count(p) * 2)
        p = pairs[0]
        out.append(p)
    return out


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 24
    path = sys.argv[2] if len(sys.argv) > 2 else "neko_notes.json"
    root = json.load(open(path, encoding="utf-8"))
    cards: list[dict] = root["cards"]
    today = dt.datetime.now(dt.timezone.utc)
    rng = random.Random(today.strftime("%Y%m%d"))
    stamp = today.strftime("%Y%m%d")
    added, rejected = [], []
    for i, (degree, ctx) in enumerate(slots(cards, n, rng)):
        topic = rng.choice(TOPICS)
        color, item = rng.choice(list(root["colors"])), rng.choice(list(root["items"]))
        h = rng.randint(7, 22)
        same = [c for c in cards if c["degree"] == degree]
        examples = rng.sample(same, min(3, len(same)))
        avoid = [c["text"]["en"] for c in cards if c["degree"] == degree and c["ctx"] == ctx][-12:]
        out = call(prompt(degree, ctx, topic, root["colors"][color]["en"], root["items"][item]["en"], examples, avoid))
        card = {
            "id": f"g{stamp}_{i:02d}", "degree": degree, "topic": topic, "ctx": ctx,
            "color": color, "item": item, "time": f"{h:02d}:00–{h + 1:02d}:00",
            "text": {l: out["text"][l].strip() for l in LANGS},
            "action": {l: out["action"][l].strip() for l in LANGS},
            "remedy": {l: out["remedy"][l].strip() for l in LANGS} if degree in ("suekichi", "kyo") else None,
            "added": stamp,
        }
        p = problems(card)
        if p:
            rejected.append((card["id"], p))
            continue
        added.append(card)
        cards.append(card)
    # Üst sınır: en eski ÜRETİLMİŞ kartlar çıkar (elle yazılan tohum kartlar hiç çıkmaz).
    while len(cards) > MAX_CARDS:
        gen = [c for c in cards if c.get("added")]
        if not gen:
            break
        cards.remove(min(gen, key=lambda c: c["added"]))
    root["version"] = int(today.strftime("%Y%m%d%H"))
    errs = errors(root)
    if errs:
        raise SystemExit("Dosya denetimden geçmedi, yazılmadı:\n" + "\n".join(errs[:20]))
    if not added:
        raise SystemExit("Hiç kart eklenmedi: " + json.dumps(rejected, ensure_ascii=False)[:800])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(root, f, ensure_ascii=False, indent=1)
    # PR açıklaması için özet (Türkçe + İngilizce cümleler).
    lines = [f"**{len(added)} yeni kart** (reddedilen {len(rejected)}), havuz {len(cards)} kart, sürüm {root['version']}", ""]
    for c in added:
        lines.append(f"- `{c['id']}` {c['degree']} · {c['ctx']} · {c['topic']} — {c['text']['tr']}")
        lines.append(f"  - ✅ {c['action']['tr']}" + (f" · 🎋 {c['remedy']['tr']}" if c["remedy"] else ""))
        lines.append(f"  - JA: {c['text']['ja']}")
    if rejected:
        lines += ["", "Reddedilenler:"] + [f"- `{i}`: {', '.join(p)}" for i, p in rejected]
    with open(os.environ.get("SUMMARY_FILE", "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
