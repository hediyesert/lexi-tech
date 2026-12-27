---
license: other
base_model: Qwen/Qwen3-1.7B-Base
language: [tr]
tags: [legal, turkish, lexitech-tr]
---

# LexiTech TR Domain Base v1.0

## Özet

Qwen/Qwen3-1.7B-Base üzerine Türk mevzuatı metinleriyle sürekli ön eğitim (CPT) yapılmış base model. LoRA (r=32)
adapter'ı modele merge edildi. Domain Assistant v1.0'ın başlangıç noktasıdır.

## Kullanım amacı

Base modeldir, soru cevaplamaz; metni devam ettirir. Araştırma ve sonraki ince ayarlar için.
Kapsam: Anayasa, TMK, TBK, TCK, CMK, İş Kanunu, TTK, 6502, İYUK, VUK, İİK, 5510 madde metinleri.
Kapsam dışı: yargı kararları, dilekçe yazımı, güncel mevzuat değişiklikleri, kişiye özel hukuki görüş.

## Eğitim

- Veri: Domain Corpus v1.0 train, 738 belge, **1.294.534 alan token'ı**; Türkçe Vikipedi'den 51 belge,
  **145.070 genel token** (%10,1 replay). Doğrulama: 33 belge.
- Yöntem: LoRA r=32, alpha=32, tüm doğrusal katmanlar; 1 epoch, 88 adım.
- Ayarlar: max_length 1024, batch 4 × grad. acc. 4, lr 1e-4 cosine, warmup 0.03, fp16, gradient checkpointing, seed 42.
- Kütüphaneler: transformers 5.22.1, trl 1.17.1, peft 0.21.2, datasets 5.1.0, accelerate 1.15.0.
- Donanım ve süre: Google Colab T4, 31,2 dakika.
- Loss: doğrulama 1,946 → 1,839, sürekli düştü; ezberleme belirtisi yok (`reports/final/grafikler/cpt_loss.png`).
- Rehberden sapma yok. Colab'daki eski `torchao` paketi PEFT'i bozduğu için kaldırıldı (kullanılmıyor).

## Kullanım biçimi

Düz metin devamı. Chat template ve sistem mesajı kullanılmaz.

```python
from transformers import AutoModelForCausalLM, AutoTokenizer
tok = AutoTokenizer.from_pretrained("<depo>")
model = AutoModelForCausalLM.from_pretrained("<depo>", dtype="float16", device_map="auto")
```

## Değerlendirme

Perplexity aynı metinlerle (alan: Domain Corpus test, 95 blok; genel: Vikipedi örneği, 1058 blok, 1024 token'lık
bloklar), TurkishMMLU lm-eval 0.4.13 ile 5-shot.

| Sistem | Alan PPL | Genel PPL | TurkishMMLU |
|---|---|---|---|
| S0 Qwen3-1.7B-Base | 6,546 | 8,879 | 47,2 |
| S2 Domain Base v1.0 | **5,584** (−%14,7) | 9,001 (+%1,4) | 46,9 |

CPT alan metnindeki perplexity'yi belirgin düşürdü; genel Türkçede ve TurkishMMLU'da kayıp küçük (0,3 puanlık
TurkishMMLU farkı gürültü düzeyinde).

## Bilinen problemler ve sınırlılıklar

- CPT verisi küçük (1,3 milyon token); rehberdeki örnek ölçeğin çok altında.
- Corpus kanun düzeyinde bölündü: TCK yalnızca test bölümünde, Anayasa doğrulamada; alan perplexity'si TCK ile ölçüldü
  ve CPT TCK metnini görmedi.
- Uzman yerine geçmez; hukukçu tarafından doğrulanmamıştır. Bilgi eğitim anında donmuştur (kanun metni Ekim 2026).

## Lisans

Base model Qwen3-1.7B-Base, Apache 2.0. Eğitim verisinin kullanım hakları onaylanmadı (`rights_status=pending_review`;
kaynaklı instruction örneklerinin %98'i lisansı belirsiz bir veri setinden gelir). Bu nedenle depo gizlidir; herkese
açık paylaşım hak incelemesine bağlıdır.

## Sürüm geçmişi ve hazırlayanlar

- v1.0 (24.12.2026): ilk sürüm.
- Hazırlayan: Hediye Sert (tek kişilik proje). Danışman: Asım Sinan Yüksel.
- Kod ve belgeler: GitHub `hediyesert/lexi-tech` (gizli depo).
