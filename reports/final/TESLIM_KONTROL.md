# Teslimden önce kendimize soruyoruz (Final Rehberi, 22. bölüm)

Her soru için cevabın nereden geldiği ve şu anki durumu. "Bekliyor" satırları Colab eğitimi veya sizin işiniz
bitince doldurulur; değerler uydurulmaz. Son güncelleme: 27.12.2026 (Hugging Face yüklemesi sonrası).

| # | Soru | Cevabın kaynağı | Durum |
|---|---|---|---|
| 1 | Değerlendirme setimiz kaç sorudan oluşuyor, kaçı elle yazıldı, eğitim verisiyle örtüşmediğini nasıl kontrol ettik? | `EVAL_CARD.md`, `eval/leakage_report_v1.0.json` | **Cevaplanabilir.** 229 soru: 161 test kümesinden, 68'i sizin elle yazdığınız (≥50). Sızıntı kontrolü (birebir + 8 kelime) yapıldı; 3 test sorusu çıkarıldı, elle sorulardan hiçbiri takılmadı. |
| 2 | Eğitimden önce S0 ve S1'in sonuçları neydi? | `eval/sonuclar.json` (S0_alan_ppl, S0_genel_ppl, S0_turkishmmlu, S1_turkishmmlu), `eval/cevaplar_S1.jsonl` | **Cevaplanabilir.** S0 alan PPL 6,55, genel PPL 8,88, TurkishMMLU 47,2; S1 TurkishMMLU 44,7, 229 cevap (experiments.md 29). Dosyalar depoda (`eval/`) |
| 3 | CPT'de kaç token alan, kaç token genel veri kullandık? Eğitim ne kadar sürdü? | `eval/cpt_veri_ozeti.json`, `eval/cpt_egitim_ozeti.json`, `experiments.md` | **Cevaplanabilir.** 1.294.534 alan + 145.070 genel token (%10,08), 88 adım, 31,2 dk (experiments.md 30) |
| 4 | CPT ve SFT loss eğrilerimiz neye benziyor? Ezberleme veya öğrenmeme var mı? | `reports/final/grafikler/cpt_loss.png`, `reports/final/grafikler/sft_loss.png` | **Cevaplanabilir.** İki eğri depoda; tablolar experiments.md 30 ve 32. Belirgin ezberleme yok (doğrulama loss yükselmedi). |
| 5 | CPT alan perplexity'sini ne kadar düşürdü? Genel Türkçede ne kaybettik? | `eval/sonuclar.json` S0/S2 PPL ve TurkishMMLU | **Cevaplanabilir.** Alan PPL 6,546 → 5,584 (%14,7 düşüş), genel PPL 8,879 → 9,001 (%1,4 artış), TurkishMMLU 47,2 → 46,9 (experiments.md 31). Sınır: alan PPL yalnızca TCK ile ölçülür |
| 6 | SFT'de chat template'i nasıl kontrol ettik? Hangi checkpoint seçildi? | Not defteri 04 template çıktısı ve maske kontrolü, `eval/sft_egitim_ozeti.json` | **Cevaplanabilir.** Not defteri 04 bir örneği şablondan geçirip yazdırıyor, S1 şablonuyla aynı olduğunu assert ediyor, cevap maskesini sayıyor (132 token'ın 66'sı) ve cevabın <|im_end|> ile bittiğini denetliyor. Seçilen checkpoint-446, doğrulama loss 1,5715 (experiments.md 32) |
| 7 | S1 ve S3'ün cevapları aynı ayarlarla mı üretildi? | `final_lib.generate_answers` (ikisi de aynı fonksiyon), `config.yaml` `final.system_prompt` ve `final.generation` | Evet, kodla garanti: aynı sistem mesajı, `enable_thinking=False`, `do_sample=False`, 512 token, `<|im_end|>`'de durma. İki cevap dosyası `eval/` altında (229 + 229) |
| 8 | Puanlamayı nasıl yaptık, sistem adlarını nasıl gizledik? | `scripts/22_build_scoring_sheet.py`, `EVAL_CARD.md` | **Cevaplanabilir.** `eval/puanlama.csv` 458 satır, karışık sıra ve C0001 kodları; anahtar ayrı `eval/anahtar.csv`, puanlayıcılara gösterilmedi. İlk 20 satır proje sahibi, kalan 438 satır danışman onayıyla (26.12, yüz yüze) model tabanlı, `puanlayan=asistan` etiketli. İnsan–model uyumu ilk 20 satırda: doğruluk %90 birebir / %100 ≤1 fark, uydurma %80 (`eval/insan_model_uyumu.json`). Sınırlılık: cevap uzunluğu sistemi ele verebilir; grup kalibrasyonu yapılamadı (tek kişi) |
| 9 | S3 ile S1 arasındaki fark anlamlı mı? | `scripts/23_analyze_results.py` (bootstrap, 1000 tekrar, %95 aralık) | **Cevaplanabilir.** Hayır: S3−S1 doğruluk farkı +0,06, %95 aralık [−0,02, +0,14], 195 soru, 1000 tekrar → anlamlı fark bulunamadı (`reports/final/sonuc_tablolari.md`) |
| 10 | Modelimiz hangi görev türlerinde iyi, hangilerinde zayıf? | `reports/final/sonuc_tablolari.md` görev türü tablosu | **Cevaplanabilir.** S3 ret sorularında iyi (bilgi yetersizliği 4,0, alan dışı 3,7; S1 1,0 ve 1,1; doğru ret %62, S1 %0). Diğer 10 türde iki model de zayıf (1,0–1,6); S3'ün en iyi olduğu olay_uygulama 1,59, en zayıfları karsilastirma ve yaptirim 1,00 |
| 11 | En sık hatalar neler, verimizdeki hangi probleme bağlanıyor? | `eval/hata_analizi.csv` (≥30 cevap, hata türü elle) | **Cevaplanabilir.** 40 S3 cevabı (model tabanlı inceleme): yanlış bilgi 17, uydurma madde atfı 10, tekrar/yarım 7, eksik 4, alan dışı cevaplama 2. Nedenler: sorulan maddeler eğitimde yok ve TCK CPT'de görülmedi; SFT Evet/Hayır cevaplarının %65'i "Evet"; madde bulma örnekleri kalıplı; alan dışı örnek %0,8 (`reports/final/hata_analizi.md`) |
| 12 | S1–S3 farkının ne kadarı CPT'den, ne kadarı SFT verimizden geliyor, neden ayıramıyoruz? | Aşağıdaki açıklama | Cevaplandı |
| 13 | Modeller HF'te, belgeler GitHub'da eksiksiz mi? | `notebooks/06_hf_yukleme.ipynb`, `README.md` | **Cevaplanabilir.** İki model gizli depolarda: `lexitech-tr/lexitech-tr-domain-base-v1.0` ve `lexitech-tr/lexitech-tr-domain-assistant-v1.0` (27.12, not defteri 06; kartlar depo README'si olarak yüklendi). Belgeler GitHub'da: README sonuç tablosu, iki model kartı, loss eğrileri, cevaplar, `sonuclar.json`. Danışman adı kartlarda (Asım Sinan Yüksel); HF'teki kart README'leri 27.12'de yenilendi. Kalan: danışmanı `lexitech-tr` organizasyonuna eklemek |
| 14 | Başka biri belgelerimizle aynı sonuçları üretebilir mi? | `README.md` sırası, sabit seed 42, `requirements-train.txt` (rehber sürümleri), not defterleri tek kaynaktan (`scripts/build_notebooks.py`) | Büyük ölçüde evet: README'de yeniden üretim sırası, seed 42, sabit sürümler, açgözlü üretim; bütün ölçümler `eval/` altında. Puanlama insan işi olduğu için birebir tekrarlanamaz, yöntem `EVAL_CARD.md`'de |

## 12. sorunun cevabı

S1 (hazır instruct) ile S3 (bizim asistanımız) arasında iki fark birden var: S3 hem CPT'den (kanun metinleri)
hem de bizim instruction verimizle SFT'den geçti; S1 ise üreticinin kendi (bilinmeyen) instruct verisiyle
eğitildi. İki değişken aynı anda değiştiği için cevap kalitesindeki farkı birine bağlayamayız. Bunu ayırmak için
S0 üzerine doğrudan SFT yapılmış bir model (CPT'siz) gerekirdi; rehber bunu istemiyor. CPT'nin kendi etkisini
yalnızca S0–S2 karşılaştırmasında (perplexity ve TurkishMMLU) görürüz.

## Rehberin son sürümüyle gelen SFT kuralları (23.12.2026)

| Kural | Karşılığı |
|---|---|
| `trainable_token_indices=[<|im_end|>]`, yalnızca SFT | Not defteri 04, `LoraConfig` |
| Eğitilecek parametre 17.434.624 | Not defteri 04'te `assert` |
| trl/peft `lm_head.bias` hatasında sürüm değiştirmeme | Sürümler aynı; not defteri 04 `lm_head.bias = None` veriyor (experiments.md 27), danışmana bilgi notu |
| Merge sonrası yalnızca `<|im_end|>` satırı değişmiş, `lm_head` bağlı | Not defteri 05, merge kontrolü |
| 50–100 validation sorusunda durma sayımı | Not defteri 05, `eval/durma_sayimi_validation_S3.jsonl` |
