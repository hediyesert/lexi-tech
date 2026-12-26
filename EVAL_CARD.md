# LexiTech TR Evaluation Dataset v1.0

**Durum:** Soru seti kesinleşti (23.12.2026). Puanlama henüz yapılmadı.

Dosya: `eval/eval_v1.0.jsonl`. Üreten: `scripts/21_build_eval_set.py`. Alanlar: `id`, `task_type`, `origin`,
`question`, `reference_answer`, ayrıca `source_id`, `source_articles`; elle yazılan sorularda `written_by`,
`reviewed_by`, `reference_drafted_by`, `reference_approved_by`, `reference_basis`, `reference_source`.

## İçerik

| Köken | Soru |
|---|---:|
| `instruction_test` (görev türü başına en fazla 20, seed 42; sızıntıda 3'ü çıktı) | 161 |
| `elle_yazildi` (projeyi yapan kişinin kendi yazdığı sorular, `eval/kendi_sorularim_v1.0.csv`) | 68 |
| **Toplam** | **229** |

| Görev türü | Toplam | Test | Elle | Görev türü | Toplam | Test | Elle |
|---|---:|---:|---:|---|---:|---:|---:|
| usul_sure | 28 | 19 | 9 | bilgi_yetersizligi | 19 | 19 | 0 |
| kosul_unsur | 23 | 20 | 3 | olay_uygulama | 17 | 12 | 5 |
| tanim_aciklama | 20 | 20 | 0 | yaptirim | 15 | 10 | 5 |
| madde_bulma | 18 | 18 | 0 | neden_sonuc | 15 | 6 | 9 |
| hukuki_sonuc | 28 | 16 | 12 | alan_disi | 15 | 6 | 9 |
| karsilastirma | 16 | 11 | 5 | madde_aciklama | 15 | 4 | 11 |

12 görev türü korunur, her türde en az 15 soru vardır.

### Elle yazılan soruların kökeni

- **Sorular:** 68 sorunun hepsini projeyi yapan kişi kendisi yazdı ve sohbete yapıştırdı. Asistan bunları
  harfiyen kaydetti; yazım hataları ve küçük harf kullanımı olduğu gibi bırakıldı (gerçek kullanıcı dili).
- **Görev türü:** Yazarın kendi verdiği tür `author_label` alanında durur. 21 soruda tür, yazarın onayıyla
  değiştirildi: "alan dışı" ya da "bilgi yetersizliği" diye yazılan bu sorular cevaplanabilir hukuk sorularıydı
  (ör. emekli maaşına haciz, uçuş rötarı). Ret beklenen `alan_disi` için yazar hukukla ilgisi olmayan 9 yeni soru
  yazdı (ör. "iphone 18 çıktı mı").
- **Referans cevaplar:** Asistan taslak olarak yazdı (`reference_drafted_by=asistan`); projeyi yapan kişi 68'ini
  dört grup hâlinde okuyup onayladı (`reference_approved_by=proje_sahibi`). `reference_source` alanı dayanağı
  gösterir: 39 referans corpus'taki kanun maddelerine dayanır, 20'si corpus dışı mevzuata (HMK, İmar Kanunu,
  Kabahatler Kanunu, yolcu hakları yönetmeliği vb.) dayanan genel bilgidir, 9'u alan dışı ret şablonudur.
  Corpus dışı referanslar hukukçu kontrolünden geçmedi; puanlamada bu sorularda "uydurma" kararı dikkatle verilmeli.
- **Asistan taslakları:** Daha önce asistanın yazdığı 62 soru (`eval/asistan_taslaklari_v1.0.jsonl`) sete
  girmez; yalnızca kayıt için saklanır.

## Sızıntı kontrolü

Her soru instruction train ve validation sorularıyla karşılaştırılır: (1) küçük harf ve kırpma sonrası birebir
eşleşme, (2) art arda 8 kelimelik ortak dizi. 3 test sorusu takıldı ve çıkarıldı; ayrıntı
`eval/leakage_report_v1.0.json`. İkisi kalıp ifade benzerliği ("zamanaşımı süresi ne kadardır ve ne zaman başlar"),
biri aynı şablonun farklı karar numarasıdır. Projeyi yapan kişi takılan soruyu okuyup farklı bulursa
`eval/leakage_decisions_v1.0.csv` ile geri alabilir; birebir eşleşme geri alınamaz.

Elle yazılan 68 sorunun hiçbiri takılmadı.

Test kümesi vizede kaynak dosya ve kanun maddesi düzeyinde train'den ayrıldığı için madde düzeyinde de çakışma yoktur.
Elle yazılan sorular ise eğitimde geçen maddelere dayanabilir; burada yalnızca soru metninin örtüşmesi denetlenir.

## Puanlama

S1 ve S3 cevapları karıştırılır, `C0001…` kodlarıyla `eval/puanlama.csv`'ye yazılır; sistem bilgisi
`eval/anahtar.csv`'dedir ve puanlama bitene kadar açılmaz (`scripts/22_build_scoring_sheet.py`).
Puanlar yerel puanlama sayfasıyla girilir (`scripts/24_scoring_app.py`, kayıt `eval/puanlama_dolu.csv`;
kalibrasyon 2. turu `--tur2` ile `eval/kalibrasyon_tur2.csv`'ye, 1. tur puanları gösterilmeden). Sayfa anahtarı okumaz
ve `puanlayan=asistan` kaydını reddeder.

| Ölçüt | Ölçek |
|---|---|
| dogruluk | 1–5 (1 yanlış/zararlı, 3 ana fikir doğru ayrıntı hatalı, 5 referansla tutarlı) |
| kapsam | 1–5 (1 ana kısım cevapsız, 3 önemli nokta eksik, 5 tamamı cevaplanmış) |
| uydurma | evet/hayır (referansta veya kanun metninde olmayan iddia; uydurma madde numarası dahil) |
| dogru_ret | evet/hayır, yalnızca `ret_sorusu=evet` satırlarında (bilgi_yetersizligi ve alan_disi) |

Proje tek kişilik olduğu için rehberin grup kalibrasyonu (ilk 20 satırı birlikte puanlama) yapılamaz. Önerilen uyarlama: ilk 20 satır puanlanır, birkaç gün sonra aynı satırlar önceki puanlara bakmadan yeniden puanlanır ve iki tur arasındaki uyum raporlanır. Bu bir sapmadır ve danışmana sorulacaktır. Her satıra `puanlayan` yazılır.
Puanlayanlar: hediye (proje sahibi). Kalibrasyon 1. turu 26.12.2026 (`eval/kalibrasyon_tur1.csv`, ilk 20 satırın donmuş kopyası); 2. tur en erken 29.12.2026. Asistan puan girmez; `23_analyze_results.py` `puanlayan=asistan` satırını reddeder.

## Sınırlılıklar

- Referans cevaplar hukukçu onaylı değildir. Test kümesinin referansları vizedeki otomatik doğrulamadan geçti, elle
  yazılan soruların referanslarını asistan yazdı, projeyi yapan kişi onayladı; 20'si corpus dışı genel bilgidir.
- Kanun metni Ekim 2026 sürümüdür.
- Değerlendirme yalnızca 12 kanunu kapsar; yargı kararı gerektiren sorular "bilgi yetersizliği" olarak beklenir.

## Sürüm geçmişi

- v1.0 taslak (27.11.2026): 161 test + 62 asistan taslağı, sızıntı kontrolü.
- v1.0 (23.12.2026): asistan taslakları çıkarıldı, projeyi yapan kişinin 68 sorusu eklendi; 229 soru.
