# Final dönemi durum tablosu

Final Rehberi'nin adımları, bu depodaki karşılıkları ve kimin yapacağı. "Siz" yazan işler insan işidir (proje tek kişilik);
asistan bu adımları doldurmaz.

| Rehber adımı | Dosya | Durum | Kim |
|---|---|---|---|
| Hazırlık: altı veri dosyası | `scripts/20_prepare_final_files.py` → `data/final/instruction_{train,validation,test}.jsonl` | Hazır | – |
| Hazırlık: Drive, HF hesabı, token | Drive'da `bitirme/data/final/` içine altı dosyanın kopyası | Bekliyor | Siz |
| Hazırlık: yerel kod denemesi (20 MB test modeli, CPU) | `scripts/smoke_local.py` | 01–05 hatasız; 2 hata bulundu ve düzeltildi | – |
| Hazırlık: küçük deneme (0.6B, 50 doküman, 100 örnek) | Not defterlerinde `SMOKE = True` | Bekliyor (Colab oturumu) | Siz + asistan |
| Adım 1: değerlendirme seti | `scripts/21_build_eval_set.py`, `eval/eval_v1.0.jsonl`, `EVAL_CARD.md` | 229 soru (161 test + 68 elle), sızıntı temiz, kesinleşti | – |
| Adım 1: elle yazılmış ≥50 soru | `eval/kendi_sorularim_v1.0.csv` → `scripts/qc_manual_questions.py import-own` | Tamam: 68 soru sizin, referanslar onaylı | – |
| Adım 2: S0 PPL, TurkishMMLU, S1 cevapları | `notebooks/01_hazir_modeller.ipynb` | Tamam (24.12): alan PPL 6,55, genel PPL 8,88, TurkishMMLU S0 47,2 / S1 44,7; S1 229 cevap, 36 durdu (experiments.md 29) | Colab |
| Adım 3–4: CPT verisi ve eğitimi | `notebooks/02_cpt.ipynb` | Tamam (24.12): 1,29M alan + 0,15M genel token, 88 adım, 31 dk; doğrulama loss 1,946 → 1,839 (experiments.md 30) | Colab |
| Adım 5: Domain Base, S2 ölçümü | `notebooks/03_domain_base.ipynb` | Tamam (24.12): alan PPL 6,55 → 5,58, genel PPL 8,88 → 9,00, TurkishMMLU 47,2 → 46,9 (experiments.md 31) | Colab |
| Adım 6: SFT (+ `<|im_end|>` satırı, rehberin 23.12 sürümü) | `notebooks/04_sft.ipynb` | Tamam (25.12): 446 adım, seçilen checkpoint-446, doğrulama loss 1,829 → 1,5715, 17.434.624 parametre (experiments.md 32) | Colab |
| Adım 7: Domain Assistant, merge kontrolü, durma sayımı, S3 cevapları | `notebooks/05_domain_assistant.ipynb` | Tamam (25.12): merge kontrolü geçti, durma 79/100, S3 229 cevap (171 durdu), TurkishMMLU 46,1 (experiments.md 33) | Colab |
| Teslim öncesi 14 soru | `reports/final/TESLIM_KONTROL.md` | Soru başına durum | – |
| Adım 8: kör puanlama tablosu | `scripts/22_build_scoring_sheet.py` | Tamam (25.12): `eval/puanlama.csv` 458 satır, `eval/anahtar.csv` | – |
| Adım 8: kalibrasyon ve puanlama (tek kişi: iki turlu kendi kendine kalibrasyon, sapma) | `eval/puanlama_dolu.csv` | Tamam (26.12): 20 satır proje sahibi, 438 satır danışman onayıyla model tabanlı; insan–model uyumu `eval/insan_model_uyumu.json` | Siz + asistan (etiketli) |
| Adım 9: tablolar, bootstrap | `scripts/23_analyze_results.py` → `reports/final/sonuc_tablolari.md` | Tamam (26.12): fark anlamlı değil (+0,06, [−0,02, +0,14]) | – |
| Adım 9: hata analizi (≥30 cevap) | `eval/hata_analizi.csv`, `reports/final/hata_analizi.md` | Tamam (26.12): 40 cevap, model tabanlı (`inceleyen=asistan`) | Asistan (etiketli) |
| Model Card'lar | `model_cards/DOMAIN_BASE_CARD.md`, `model_cards/DOMAIN_ASSISTANT_CARD.md` | Taslak | Siz |
| HF yükleme (gizli) | `notebooks/06_hf_yukleme.ipynb` | Tamam (27.12): `lexitech-tr` organizasyonunda iki gizli depo. Danışman erişimi bekliyor | Siz |

## Rehberden bilinçli sapmalar

| Konu | Rehber | Bizde | Neden |
|---|---|---|---|
| CPT `eval_steps`/`save_steps` | 200 | toplam adımın onda biri (yaklaşık 10) | Corpus yaklaşık 1,44M alan token'ı; %10 replay ile ~100 adım. 200'de hiç doğrulama olmaz. |
| Alan PPL metni | test kümesinin ilk 300 dokümanı | 49 chunk (tamamı) | Corpus test kümesi tek kanundur (TCK, 49 chunk). |
| CPT doğrulama | 300 doküman | 33 chunk (tamamı) | Corpus validation kümesi tek kanundur (Anayasa). |
| Değerlendirme kökeni | `instruction_test`, `elle_yazildi` | ek olarak `asistan_taslagi` | Asistanın yazdığı 62 soru sete girmedi; elle yazılmış 68 sorunun hepsi sizin. |
| Puanlama | grup puanlar, ilk 20 satırda grup kalibrasyonu | 20 satır proje sahibi, 438 satır model tabanlı (`puanlayan=asistan`) | Tek kişilik proje; danışman 26.12.2026'da yüz yüze onay verdi. Uyum ilk 20 satırda ölçüldü. |
| Hata analizi | grup okur ve sınıflar | 40 cevap model tabanlı (`inceleyen=asistan`) | Aynı onay. |
| SFT `lm_head.bias` hatası | sürüm değiştirme, danışmana bildir | sürüm aynı, tek satırlık kod düzeltmesi | experiments.md 27; danışman notu `danisman_notu_sft_bias.md`. |

Alan PPL'nin tek kanunla (TCK) ölçülmesi sonuçların TCK'ya özgü olabileceği anlamına gelir; raporda yazılmalı.

## Bilinen risk

CPT verisi küçüktür (~1,6M token, 1 epoch). Alan PPL düşüşü sınırlı kalabilir. Rehberin ilkesi gereği bu
olumsuz sonuç da raporlanır; epoch artırmak gibi bir değişiklik ayrı deney olarak, tek değişkenle denenmelidir.
