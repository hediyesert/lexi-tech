---
license: other
base_model: Qwen/Qwen3-1.7B-Base
language: [tr]
tags: [legal, turkish, lexitech-tr]
---

# LexiTech TR Domain Assistant v1.0

> Taslak. Köşeli parantezli alanlar eğitim ve puanlama bitince doldurulur.

## Özet

LexiTech TR Domain Base v1.0 (Qwen3-1.7B-Base türevi) modelinden türetildi. SFT (LoRA r=16, alpha=32, all-linear, ayrıca yalnızca `<|im_end|>` gömme satırı eğitildi (`trainable_token_indices`), assistant_only_loss, 2 epoch, en iyi checkpoint), merge edildi.

## Kullanım amacı

Türk mevzuatı sorularına genel bilgi düzeyinde cevap. Hukuki danışmanlık değildir. Kapsam: Anayasa, TMK, TBK, TCK, CMK, İş Kanunu, TTK, 6502, İYUK, VUK, İİK, 5510.
Kapsam dışı: yargı kararları, dilekçe yazımı, güncel mevzuat değişiklikleri, kişiye özel hukuki görüş.

## Eğitim

- Veri: Instruction Dataset v1.0 train (3.568) / validation (216)
- Ayarlar: max_length 1024, batch 4 × grad. acc. 4, lr 1e-4 cosine, warmup 0.03, fp16, gradient checkpointing, seed 42
- Rehberden sapmalar: [experiments.md]
- Donanım ve süre: Google Colab T4, [süre]

## Kullanım biçimi

Qwen3 chat template, sabit sistem mesajı (config.yaml final.system_prompt), enable_thinking=False, do_sample=False, max_new_tokens=512, <|im_end|>'de durur.

## Değerlendirme

S1 ve S3 satırları: TurkishMMLU, doğruluk, kapsam, uydurma, doğru ret; bootstrap sonucu ve görev türü tablosu. Ayrıntı: GitHub `reports/final/sonuc_tablolari.md`, `EVAL_CARD.md`.

[tablo]

## Bilinen problemler ve sınırlılıklar

- [hata analizinden başlıca sorunlar]
- Uzman yerine geçmez; cevaplar kanun metnine dayalı genel bilgidir ve hukukçu tarafından doğrulanmamıştır.
- Bilgi eğitim anında donmuştur (kanun metni Ekim 2026), kaynak gösteremez.

## Lisans

Base model Apache 2.0. Eğitim verisinin kullanım hakları onaylanmadı (`rights_status=pending_review`; kaynaklı
instruction örneklerinin %98'i lisansı belirsiz bir veri setinden gelir). Bu nedenle depo gizlidir, herkese açık
paylaşım hak incelemesine bağlıdır.

## Sürüm geçmişi ve hazırlayanlar

- v1.0 ([tarih]): ilk sürüm.
- Hazırlayanlar: [grup üyeleri]. Danışman: [ad].
