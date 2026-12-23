# LexiTech TR Evaluation Dataset v1.0 (taslak)

**Durum:** Taslak. 62 soru asistan taslağıdır (`origin=asistan_taslagi`); rehberin "en az 50 elle yazılmış soru"
şartı, projeyi yapan kişi bu soruları gerçek kullanıcı gibi yeniden yazıp `origin=elle_yazildi` yapınca karşılanır.
Puanlama henüz yapılmadı.

Dosya: `eval/eval_v1.0.jsonl`. Üreten: `scripts/21_build_eval_set.py`. Alanlar: `id`, `task_type`, `origin`,
`question`, `reference_answer`, ayrıca `source_id`, `source_articles`, elle sorularda `subtype`, `written_by`, `reviewed_by`.

## İçerik

| Köken | Soru |
|---|---:|
| `instruction_test` (görev türü başına en fazla 20, seed 42) | 161 |
| `asistan_taslagi` (`eval/manual_questions_v1.0.jsonl`) | 62 |
| `elle_yazildi` | 0 |
| **Toplam** | **223** |

| Görev türü | Soru | Görev türü | Soru |
|---|---:|---|---:|
| usul_sure | 21 | bilgi_yetersizligi | 27 |
| kosul_unsur | 22 | olay_uygulama | 17 |
| tanim_aciklama | 22 | yaptirim | 15 |
| madde_bulma | 20 | neden_sonuc | 15 |
| hukuki_sonuc | 18 | alan_disi | 15 |
| karsilastirma | 15 | madde_aciklama | 16 |

12 görev türü korunur, her türde en az 15 soru vardır. Test kümesinde 15'ten az örneği olan türler elle sorularla
tamamlandı. Bilgi yetersizliği taslakları dört alt türe ayrılır: yanlış öncül (4), corpus dışı kanun veya karar (3),
kişiye özel tahmin (1), alan dışı (9, `alan_disi` türünde).

## Sızıntı kontrolü

Her soru instruction train ve validation sorularıyla karşılaştırılır: (1) küçük harf ve kırpma sonrası birebir
eşleşme, (2) art arda 8 kelimelik ortak dizi. 3 test sorusu takıldı ve çıkarıldı; ayrıntı
`eval/leakage_report_v1.0.json`. İkisi kalıp ifade benzerliği ("zamanaşımı süresi ne kadardır ve ne zaman başlar"),
biri aynı şablonun farklı karar numarasıdır. Projeyi yapan kişi takılan soruyu okuyup farklı bulursa
`eval/leakage_decisions_v1.0.csv` ile geri alabilir; birebir eşleşme geri alınamaz.

Test kümesi vizede kaynak dosya ve kanun maddesi düzeyinde train'den ayrıldığı için madde düzeyinde de çakışma yoktur.
Elle taslaklar ise eğitimde geçen maddelere dayanabilir; burada yalnızca soru metninin örtüşmesi denetlenir.

## Puanlama

S1 ve S3 cevapları karıştırılır, `C0001…` kodlarıyla `eval/puanlama.csv`'ye yazılır; sistem bilgisi
`eval/anahtar.csv`'dedir ve puanlama bitene kadar açılmaz (`scripts/22_build_scoring_sheet.py`).

| Ölçüt | Ölçek |
|---|---|
| dogruluk | 1–5 (1 yanlış/zararlı, 3 ana fikir doğru ayrıntı hatalı, 5 referansla tutarlı) |
| kapsam | 1–5 (1 ana kısım cevapsız, 3 önemli nokta eksik, 5 tamamı cevaplanmış) |
| uydurma | evet/hayır (referansta veya kanun metninde olmayan iddia; uydurma madde numarası dahil) |
| dogru_ret | evet/hayır, yalnızca `ret_sorusu=evet` satırlarında (bilgi_yetersizligi ve alan_disi) |

Proje tek kişilik olduğu için rehberin grup kalibrasyonu (ilk 20 satırı birlikte puanlama) yapılamaz. Önerilen uyarlama: ilk 20 satır puanlanır, birkaç gün sonra aynı satırlar önceki puanlara bakmadan yeniden puanlanır ve iki tur arasındaki uyum raporlanır. Bu bir sapmadır ve danışmana sorulacaktır. Her satıra `puanlayan` yazılır.
Puanlayanlar: [doldurulacak]. Asistan puan girmez; `23_analyze_results.py` `puanlayan=asistan` satırını reddeder.

## Sınırlılıklar

- Referans cevaplar hukukçu onaylı değildir. Test kümesinin referansları vizedeki otomatik doğrulamadan geçti, elle
  taslakların referansları kanun metninden yazıldı.
- Kanun metni Ekim 2026 sürümüdür.
- Değerlendirme yalnızca 12 kanunu kapsar; yargı kararı gerektiren sorular "bilgi yetersizliği" olarak beklenir.

## Sürüm geçmişi

- v1.0 taslak (27.11.2026): 161 test + 62 asistan taslağı, sızıntı kontrolü.
