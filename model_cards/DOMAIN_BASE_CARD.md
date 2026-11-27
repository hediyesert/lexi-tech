---
license: other
base_model: Qwen/Qwen3-1.7B-Base
language: [tr]
tags: [legal, turkish, lexitech-tr]
---

# LexiTech TR Domain Base v1.0

> Taslak. Köşeli parantezli alanlar eğitim ve puanlama bitince doldurulur.

## Özet

Qwen/Qwen3-1.7B-Base modelinden türetildi. CPT (LoRA r=32, alpha=32, all-linear), merge edildi.

## Kullanım amacı

Base modeldir, soru cevaplamaz; metni devam ettirir. Domain Assistant'ın başlangıç noktasıdır. Kapsam: Anayasa, TMK, TBK, TCK, CMK, İş Kanunu, TTK, 6502, İYUK, VUK, İİK, 5510.
Kapsam dışı: yargı kararları, dilekçe yazımı, güncel mevzuat değişiklikleri, kişiye özel hukuki görüş.

## Eğitim

- Veri: Domain Corpus v1.0 train (12 kanun) + Türkçe Vikipedi (%10 replay). Token sayıları: [eval/cpt_veri_ozeti.json]
- Ayarlar: max_length 1024, batch 4 × grad. acc. 4, lr 1e-4 cosine, warmup 0.03, fp16, gradient checkpointing, seed 42
- Rehberden sapmalar: [experiments.md]
- Donanım ve süre: Google Colab T4, [süre]

## Kullanım biçimi

Düz metin devamı. Chat template ve sistem mesajı kullanılmaz.

## Değerlendirme

S0 ve S2 satırları: alan PPL, genel PPL, TurkishMMLU (5-shot). Ayrıntı: GitHub `reports/final/sonuc_tablolari.md`, `EVAL_CARD.md`.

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
