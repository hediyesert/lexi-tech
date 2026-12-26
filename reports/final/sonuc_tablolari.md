# Sonuç tabloları

| Sistem | Alan PPL | Genel PPL | TurkishMMLU | Doğruluk (1–5) | Kapsam (1–5) | Uydurma | Doğru ret |
|---|---:|---:|---:|---:|---:|---:|---:|
| S0 Hazır base | 6.55 | 8.88 | 47.2 | – | – | – | – |
| S1 Hazır instruct | – | – | 44.7 | 1.16 | 1.09 | %78 | %0 |
| S2 Domain Base | 5.58 | 9.00 | 46.9 | – | – | – | – |
| S3 Domain Assistant | – | – | 46.1 | 1.22 | 1.15 | %92 | %62 |

| Görev türü | S1 doğruluk | S3 doğruluk | Soru |
|---|---:|---:|---:|
| alan_disi | 1.07 | 3.67 | 15 |
| bilgi_yetersizligi | 1.00 | 4.00 | 19 |
| hukuki_sonuc | 1.29 | 1.36 | 28 |
| karsilastirma | 1.06 | 1.00 | 16 |
| kosul_unsur | 1.09 | 1.17 | 23 |
| madde_aciklama | 1.07 | 1.13 | 15 |
| madde_bulma | 1.00 | 1.22 | 18 |
| neden_sonuc | 1.33 | 1.13 | 15 |
| olay_uygulama | 1.29 | 1.59 | 17 |
| tanim_aciklama | 1.10 | 1.20 | 20 |
| usul_sure | 1.21 | 1.25 | 28 |
| yaptirim | 1.07 | 1.00 | 15 |

Bootstrap (S3 − S1 doğruluk, 195 soru, 1000 tekrar): ortalama fark +0.06, %95 aralık [-0.02, +0.14] → anlamlı fark bulunamadı.

Puanlayan dağılımı (S1: 11 insan + 218 model tabanlı, S3: 9 insan + 220 model tabanlı). Model tabanlı puanlar danışman onayıyla `puanlayan=asistan` etiketiyle girildi; ayrıntı EVAL_CARD.md.
