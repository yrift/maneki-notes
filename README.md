# maneki-notes

Maneki Neko: Fortune Cat uygulamasının fal kartı metinleri.
Uygulama `https://yrift.github.io/maneki-notes/neko_notes.json` adresini 12 saatte bir çeker.

- **Yalnız metin buradan gelir.** Puan ve derece (大吉…凶) uygulamada hesaplanır.
- Uygulama, `tool/validate.py`'deki kurallardan birini tutmayan dosyanın **tamamını** reddeder:
  eksik dil, bilinmeyen derece/renk/eşya, tekrar eden kimlik, kötü derecede çaresiz kart,
  derecede genel (`any`) kart olmaması, `schema` > 1. O durumda eldeki son sağlam havuz kalır.
- Bilinmeyen **bağlam** dosyayı bozmaz (1.0.22+): eski sürüm o kartı seçmez. Yeni bir bağlam eklemeden önce
  `tool/validate.py`'deki `CTX`'e ekle ve o bağlamı tanıyan sürümün yaygınlaşmasını bekle.
- `version` her değişiklikte BÜYÜMELİ (gece işi `YYYYMMDDHH` yazar). Uygulama daha eski sürümü almaz.

## Haftalık kart üretimi
**Şu an otomatik çalışma kapalı** (Gemini kredisi bitti, 29 Kas 2026) — yalnız elle çalışır.
`.github/workflows/generate.yml` (açıkken) her pazartesi Gemini Flash-Lite ile 24 kart yazar, denetler
ve bir **PR** açar. PR açıklamasında Türkçe ve Japonca metin var; okuyup **Merge** edince yayına girer.
Elle de çalıştırılabilir: Actions → "Yeni fal kartları" → Run workflow.

Gereken ayarlar (bir kez):
1. Settings → Secrets and variables → Actions → `GEMINI_API_KEY`
2. Settings → Actions → General → "Allow GitHub Actions to create and approve pull requests" ✔
3. Settings → Pages → Deploy from branch → `main` / root

## Elle düzenleme
`neko_notes.json`'u düzenle, `version`'ı büyüt, `python3 tool/validate.py` → commit.
Kart alanları: `id`, `degree`, `ctx` (any, rain, snow, sunny, cloudy, taian, butsumetsu, ichiryu,
early, late, streak), `topic`, `color`, `item`, `time`, `text`/`action`/`remedy` (tr, en, ja, de, es, fr).
`streak` kartlarında `{streak}` gün sayısıyla değiştirilir.
