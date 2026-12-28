# LexiTech TR

Türk hukuku için yapay zekâ destekli hukuk asistanı projesi. Hedef kullanıcılar stajyer avukatlar, hukuk
öğrencileri, avukatlar ve hukuki bilgiye erişmek isteyen vatandaşlardır.

**Durum: final, v1.0.** Qwen3-1.7B-Base üzerine CPT ile Domain Base v1.0 ve SFT ile Domain Assistant v1.0
eğitildi, ölçüldü, puanlandı ve hata analizi yapıldı.
Kullanım hakkı onayı tamamlanmadı, modeller gizli depolarda tutulur. Bu proje hukuki danışmanlık sunmaz.

## Hedef ve mevcut durum

| Hedef | Mevcut durum |
|---|---|
| Türk hukuku sorularını cevaplamak | Domain Assistant v1.0 (S3) eğitildi; doğruluk düşük (1,2 / 5), hazır modelden anlamlı farkı yok |
| Kanun ve madde bulmak | 12 kanun, 351 madde bulma örneği |
| Yargı kararıyla desteklenen analiz | Yok. Corpus'ta karar metni bulunmuyor, karar atıflı kayıtlar elendi |
| Dilekçe taslağı | Yok |
| Doğrulanabilir kaynağa dayanmak | Her kaynaklı örnek kanun maddesine bağlı; hukuki doğruluk insanla doğrulanmadı |
| Uydurma madde ve karar riskini azaltmak | Ret davranışı öğrenildi (doğru ret %62, S1 %0), ama cevaplanan sorularda uydurma oranı %92 |
| Türk hukukunun geniş alanı | 12 temel kanun. Geniş kapsam uzun vadeli hedef |

## Veri setleri

| | Domain Corpus | Instruction Dataset |
|---|---|---|
| Kullanım | CPT | SFT |
| Boyut | 12 kanun, 820 chunk, 1,44M eğitim tokenı | 4.000 örnek |
| Split | 738 / 33 / 49 chunk | 3.568 / 216 / 216 örnek |
| Kart | [DATASET_CARD.md](DATASET_CARD.md) | [INSTRUCTION_CARD.md](INSTRUCTION_CARD.md) |

## Final dönemi

Qwen3-1.7B-Base üzerine CPT ile **Domain Base v1.0** (S2), ardından SFT ile **Domain Assistant v1.0** (S3) üretildi
ve hazır modellerle (S0 base, S1 instruct) aynı koşullarda karşılaştırıldı. Adım adım durum:
[reports/final/FINAL_DURUM.md](reports/final/FINAL_DURUM.md); teslim soruları:
[reports/final/TESLIM_KONTROL.md](reports/final/TESLIM_KONTROL.md).

### Modeller (Hugging Face, gizli)

| Model | Depo | Kart |
|---|---|---|
| Domain Base v1.0 (S2) | [lexitech-tr/lexitech-tr-domain-base-v1.0](https://huggingface.co/lexitech-tr/lexitech-tr-domain-base-v1.0) | [model_cards/DOMAIN_BASE_CARD.md](model_cards/DOMAIN_BASE_CARD.md) |
| Domain Assistant v1.0 (S3) | [lexitech-tr/lexitech-tr-domain-assistant-v1.0](https://huggingface.co/lexitech-tr/lexitech-tr-domain-assistant-v1.0) | [model_cards/DOMAIN_ASSISTANT_CARD.md](model_cards/DOMAIN_ASSISTANT_CARD.md) |

Depolar gizlidir (`lexitech-tr` organizasyonu, 27.12.2026'da not defteri 06 ile yüklendi); erişim için organizasyon üyeliği gerekir.
Model dosyaları GitHub'a konmaz; eğitim sırasında Google Drive `bitirme/models/` altındadır.

### Sonuç tablosu

| Sistem | Alan PPL | Genel PPL | TurkishMMLU | Doğruluk (1–5) | Kapsam (1–5) | Uydurma | Doğru ret |
|---|---|---|---|---|---|---|---|
| S0 Qwen3-1.7B-Base | 6,546 | 8,879 | 47,2 | – | – | – | – |
| S1 Qwen3-1.7B | – | – | 44,7 | 1,16 | 1,09 | %78 | %0 |
| S2 Domain Base v1.0 | 5,584 | 9,001 | 46,9 | – | – | – | – |
| S3 Domain Assistant v1.0 | – | – | 46,1 | 1,22 | 1,15 | %92 | %62 |

CPT alan perplexity'sini %14,7 düşürdü, genel perplexity %1,4 arttı. S3 cevaplarının 171/229'u `<|im_end|>` ile
kendiliğinden durdu (S1: 36/229).

**Ana bulgu:** İki asistan da hukuki sorularda çok zayıf (doğruluk 1,2 / 5 civarı). S3−S1 doğruluk farkı anlamlı değil
(bootstrap, 195 soru: +0,06, %95 aralık [−0,02, +0,14]). S3'ün tek açık kazancı **ret davranışı**: bilgi yetersizliği
ve alan dışı sorularda doğru ret %62 (S1 %0). Buna karşılık S3'ün uydurma oranı daha yüksek (%92, S1 %78). Görev türü
tablosu, bootstrap ve hata analizi: [reports/final/sonuc_tablolari.md](reports/final/sonuc_tablolari.md),
[reports/final/hata_analizi.md](reports/final/hata_analizi.md).

**Puanlama:** ilk 20 satır proje sahibi, kalan 438 satır danışman onayıyla model tabanlı (`puanlayan=asistan`).
İlk 20 satırda insan–model uyumu: doğrulukta %90 birebir, %100 ≤1 fark. Ayrıntı [EVAL_CARD.md](EVAL_CARD.md).
Ayrıntılı kayıtlar: [experiments.md](experiments.md) 29–34.

Loss eğrileri: [CPT](reports/final/grafikler/cpt_loss.png), [SFT](reports/final/grafikler/sft_loss.png).

### Dosyalar

| | Yer |
|---|---|
| Değerlendirme seti | `eval/eval_v1.0.jsonl`, [EVAL_CARD.md](EVAL_CARD.md) |
| İki sistemin cevapları | `eval/cevaplar_S1.jsonl`, `eval/cevaplar_S3.jsonl` |
| Ölçümler | `eval/sonuclar.json`, `eval/turkishmmlu_S0…S3/`, `eval/*_ozeti.json` |
| Kör puanlama | `eval/puanlama.csv`, `eval/puanlama_dolu.csv`, `eval/anahtar.csv`, kalibrasyon `eval/kalibrasyon_tur*.csv` |
| Colab not defterleri | `notebooks/01_hazir_modeller` (S0, S1) · `02_cpt` · `03_domain_base` (S2) · `04_sft` · `05_domain_assistant` (S3 ve canlı gösterim) · `06_hf_yukleme` |
| Kütüphane sürümleri | `requirements-train.txt` (transformers 5.22.1, trl 1.17.1, peft 0.21.2, datasets 5.1.0, accelerate 1.15.0, lm_eval 0.4.13) |
| Ortak kod | `scripts/final_lib.py`; not defterleri `scripts/build_notebooks.py` ile tek kaynaktan üretilir |

### Sonuçları yeniden üretmek

1. `scripts/20_prepare_final_files.py` → `scripts/21_build_eval_set.py` (veri ve değerlendirme seti).
2. `bitirme_drive_paketi.zip` Drive'da `bitirme/` altına; Colab'da (T4) not defterleri 01 → 05 sırayla.
   Seed 42, üretim `do_sample=False`; çıktılar Drive `bitirme/eval` ve `bitirme/models` altına yazılır.
3. `eval/` çıktıları depoya kopyalanır; `scripts/22_build_scoring_sheet.py` kör tabloyu üretir.
4. Puanlama `scripts/24_scoring_app.py` ile (kalibrasyon 2. turu `--tur2`, uyum `scripts/25_calibration_agreement.py`).
5. `scripts/23_analyze_results.py`: özet, görev türü, bootstrap ve hata analizi tablosu.
6. `notebooks/06_hf_yukleme`: modeller gizli Hugging Face depolarına.

### Instruction v1.1 ile yeniden SFT (aday, henüz çalıştırılmadı)

1. `python scripts/26_build_instruction_v1_1.py` → `python scripts/27_package_sft_data.py`.
2. `data/final/bitirme_sft_paketi_v1.1.zip` Drive'da `bitirme/` altına.
3. `config.yaml` → `final.sft_data_version: "1.1"`, GitHub'a gönder; Colab'da (T4) not defteri 04, sonra 05
   (canlı gösterim bölümleri hariç). Çıktılar `sft_adapter_v1.1`, `domain_assistant_v1.1`, `cevaplar_S3_v1.1.jsonl`;
   v1.0 dosyalarına dokunulmaz.
4. Aynı 229 soru için yeni kör puanlama ve v1.0 ile karşılaştırma (puanlama scriptleri henüz yalnızca S1/S3 bekliyor).

## Kurulum ve çalıştırma

```bash
python3.11 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python scripts/run_pipeline.py
```

İlk adımı atlamak için:

```bash
.venv/bin/python scripts/run_pipeline.py --from-step 02_extract.py
```

Otomatik kalite testleri:

```bash
.venv/bin/python -m pytest tests -q
```

Kanun PDF'leri otomatik indirilmez, tarayıcıyla kaydedildi. Pipeline'ı sıfırdan çalıştırmak için `data/raw/legislation/`
gerekir. Tüm yollar ve eşikler `config.yaml` içindedir, rastgelelik `random_seed: 42` ile sabitlenmiştir.

## Pipeline

| Adım | Script | Çıktı |
|---|---|---|
| İndirme | `01_download.py` | `data/raw/` |
| Extraction | `02_extract.py`, `02b_extract_legislation.py` | `data/extracted/` |
| Temizleme | `03_clean.py`, `03b_clean_legislation.py` | `data/cleaned/` |
| Birebir tekrar | `04_deduplicate_exact.py` | `data/deduplicated/` |
| Domain Corpus | `05_build_domain_corpus.py` | `data/final/` |
| Filtre ve yakın tekrar | `06_filter_instruction.py` | `data/interim/` |
| Instruction seti | `07_build_instruction_set.py` | `data/final/instruction_v1.0/` |
| Token sayımı | `08_token_count.py` | `reports/statistics/` |
| İstatistik | `09_statistics.py` | `reports/statistics/` |
| Kalite örneklemi | `10_sample_quality_review.py` | `reports/quality/` |
| Kalite raporu | `11_quality_report.py` | `reports/quality/` |

## Veri nerede

`data/` Git'e girmez, boyutu 1,6 GB'tır. Kaynak dosyalar Hugging Face'ten ve mevzuat.gov.tr'den alınır; bütünlük
değerleri `reports/manifests/` ve `reports/sources/legislation_documents.csv` içindedir. Üretilen dosyalar yerel
ortamda tutulur. Paylaşım yeri: [belirlenecek].

## Belgeler

- [Vize uyum raporu](reports/VIZE_UYUM_RAPORU.md): rehberle karşılaştırma ve 19 sorunun cevabı
- [Problem tanımı](reports/problem_definition.md)
- [Kaynak listesi](reports/sources/data_sources.csv)
- [Temizleme kuralları](reports/cleaning_rules.md) ve [öncesi-sonrası örnekleri](reports/cleaning_examples_v1.0.md)
- [İstatistik raporu](reports/statistics/statistics_report_v1.0.md)
- [Kalite kontrol raporu](reports/quality/quality_control_report_v1.0.md)
- [Değerlendirme planı](reports/evaluation_plan.md)
- [Literatür taraması (taslak)](reports/literature_review.md)
- [Danışman soruları (taslak)](reports/advisor_questions.md)
- [İnsan kalite kontrolü dosyası](reports/quality/kalite_inceleme_v1.0.xlsx): doldurduktan sonra `python scripts/qc_review_sheet.py import`
- [Deney günlüğü](experiments.md)
- [Değerlendirme kartı](EVAL_CARD.md)
- [Danışmana bilgi notu: SFT bias düzeltmesi](reports/final/danisman_notu_sft_bias.md)
- [v0.9 arşivi](archive/README.md)

## Bilinen sınırlılıklar

- Kullanım hakları onaylanmadı. Instruction kaynaklarının büyük kısmının lisansı belirsizdir.
- Örnekler otomatik doğrulandı, hukukçu onayı yoktur.
- Domain Corpus küçüktür (1,3 milyon token) ve yalnızca kanun metni içerir.
- S3 cevaplarının yaklaşık dörtte biri 512 token'da kesilir. Cevap uzunluğu kör puanlamada sistemi ele verebilir.
- S3 cevaplarının %84'ü madde numarası veriyor ve bunların %95'i uydurma; neden SFT verisinin atıf kalıbı. Düzeltme
  adayı Instruction v1.1 hazır ama eğitilmedi ([INSTRUCTION_CARD.md](INSTRUCTION_CARD.md), [hata analizi](reports/final/hata_analizi.md)).
- Proje tek kişiliktir. Puanların %96'sı danışman onayıyla model tabanlıdır; insan puanlaması yalnızca 20 satırdır.
