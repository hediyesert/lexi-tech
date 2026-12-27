---
license: other
base_model: Qwen/Qwen3-1.7B-Base
language: [tr]
tags: [legal, turkish, lexitech-tr]
---

# LexiTech TR Domain Assistant v1.0

## Özet

LexiTech TR Domain Base v1.0 (Qwen3-1.7B-Base + CPT) üzerine Türk mevzuatı soru-cevap örnekleriyle SFT yapılmış
asistan modeli. LoRA (r=16) adapter'ı ve eğitilen `<|im_end|>` gömme satırı modele merge edildi.

## Kullanım amacı

Stajyer avukatlar, hukuk öğrencileri ve vatandaşlar için Türk mevzuatı sorularına genel bilgi düzeyinde cevap.
Hukuki danışmanlık değildir.
Kapsam: Anayasa, TMK, TBK, TCK, CMK, İş Kanunu, TTK, 6502, İYUK, VUK, İİK, 5510.
Kapsam dışı: yargı kararları, dilekçe yazımı, güncel mevzuat değişiklikleri, kişiye özel hukuki görüş; kapsam
dışı ve bilgi yetersizliği sorularında cevap vermemesi beklenir.

## Eğitim

- Veri: Instruction Dataset v1.0, 3.568 eğitim / 216 doğrulama örneği (12 görev türü, bilgi yetersizliği örnekleri dahil).
- Yöntem: LoRA r=16, alpha=32, tüm doğrusal katmanlar; ayrıca yalnızca `<|im_end|>` gömme satırı
  (`trainable_token_indices=[151645]`); eğitilen parametre 17.434.624. `assistant_only_loss`: kayıp yalnızca
  cevap token'larında.
- Ayarlar: max_length 1024, batch 4 × grad. acc. 4, lr 1e-4 cosine, warmup 0.03, 2 epoch (446 adım), fp16,
  gradient checkpointing, seed 42. En iyi checkpoint doğrulama kaybıyla seçildi: **checkpoint-446, 1,5715**.
- Donanım ve süre: Google Colab T4, yaklaşık 38 dakika (bir bağlantı kopması; eğitim arka planda tamamlandı).
- Loss: doğrulama 1,829 → 1,5715, 200. adımdan sonra düz; yükselme yok (`reports/final/grafikler/sft_loss.png`).
- Rehberden sapmalar: (1) Qwen3 Base tokenizer'ındaki eski şablon, verideki 4.000 örnekte karakter karakter aynı
  metni ürettiği doğrulanarak instruct sürümüyle değiştirildi; (2) TRL'nin birleşik kayıp yolundaki
  `lm_head.bias` hatası, kütüphane sürümleri değiştirilmeden tek satırlık düzeltmeyle aşıldı (danışmana bildirildi).
  Ayrıntı: GitHub `experiments.md` 26–27.

## Kullanım biçimi

Qwen3 chat template, sabit sistem mesajı, **düşünme modu kapalı** (`enable_thinking=False`), `do_sample=False`,
`max_new_tokens=512`; üretim `<|im_end|>`'de durur (`generation_config.eos_token_id=151645`).

Sistem mesajı: "Sen Türk mevzuatı konusunda stajyer avukatlara, hukuk öğrencilerine ve vatandaşlara Türkçe yardımcı
olan bir asistansın."

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
tok = AutoTokenizer.from_pretrained("<depo>")
model = AutoModelForCausalLM.from_pretrained("<depo>", dtype="float16", device_map="auto")
msgs = [{"role": "system", "content": "<sistem mesajı>"}, {"role": "user", "content": "Soru"}]
ids = tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False, return_tensors="pt").to(model.device)
out = model.generate(ids, max_new_tokens=512, do_sample=False)
print(tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True))
```

## Değerlendirme

229 soruluk değerlendirme seti (68'i elle yazıldı, eğitim verisiyle sızıntı kontrolü yapıldı; GitHub `EVAL_CARD.md`).
S1 (Qwen3-1.7B, hazır instruct) ve S3 cevapları aynı sistem mesajı ve aynı üretim ayarlarıyla alındı, sistem adları
gizlenerek puanlandı: ilk 20 satır proje sahibi, kalan 438 satır danışman onayıyla model tabanlı (insan–model uyumu
doğrulukta %90 birebir). Doğruluk ve kapsam ret soruları dışındaki 195 soru, doğru ret 34 ret sorusu üzerindendir.

| Sistem | TurkishMMLU | `<|im_end|>` ile duran cevap | Doğruluk (1–5) | Kapsam (1–5) | Uydurma | Doğru ret |
|---|---|---|---|---|---|---|
| S1 Qwen3-1.7B | 44,7 | 36 / 229 | 1,16 | 1,09 | %78 | %0 |
| S3 Domain Assistant v1.0 | 46,1 | 171 / 229 | 1,22 | 1,15 | %92 | %62 |

Ayrıca 100 doğrulama sorusunun 79'unda S3 cevabı kendiliğinden durdu. S3−S1 doğruluk farkı anlamlı değil (bootstrap,
1000 tekrar: +0,06, %95 aralık [−0,02, +0,14]). S3 ret sorularında belirgin iyi (bilgi yetersizliği 4,0, alan dışı 3,7;
S1 1,0 ve 1,1), diğer 10 görev türünde iki model de 1,0–1,6 arasında. Görev türü tablosu: GitHub
`reports/final/sonuc_tablolari.md`.

## Bilinen problemler ve sınırlılıklar

- Cevapların yaklaşık dörtte biri 512 token'da kesiliyor; bazı cevaplarda aynı cümle tekrar ediyor.
- Madde numaralarını yanlış verebilir veya uydurabilir; her cevap kanun metniyle kontrol edilmelidir.
- Hata analizi (40 cevap): yanlış bilgi veya ters sonuç 17, uydurma madde atfı 10, tekrar/yarım cevap 7, eksik cevap 4,
  alan dışı soruyu cevaplama 2. Muhtemel nedenler: sorulan maddelerin eğitimde geçmemesi, SFT'deki Evet/Hayır
  cevaplarında "Evet" ağırlığı (%65), az sayıda alan dışı örnek (%0,8). Ayrıntı: GitHub `reports/final/hata_analizi.md`.
- Cevapladığı sorularda uydurma oranı yüksek (%92); hukuki sonuç için kullanılmamalıdır.
- Uzman yerine geçmez; hukukçu tarafından doğrulanmamıştır. Bilgi eğitim anında donmuştur (kanun metni Ekim 2026),
  kaynak gösteremez.

## Lisans

Base model Qwen3-1.7B-Base, Apache 2.0. Eğitim verisinin kullanım hakları onaylanmadı (`rights_status=pending_review`;
kaynaklı instruction örneklerinin %98'i lisansı belirsiz bir veri setinden gelir). Bu nedenle depo gizlidir; herkese
açık paylaşım hak incelemesine bağlıdır.

## Sürüm geçmişi ve hazırlayanlar

- v1.0 (25.12.2026): ilk sürüm.
- Hazırlayan: Hediye Sert (tek kişilik proje). Danışman: Asım Sinan Yüksel.
- Kod ve belgeler: GitHub `hediyesert/lexi-tech` (gizli depo).
