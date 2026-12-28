# Hata analizi (S3, Domain Assistant v1.0)

S3'ün doğruluk puanı 1–2 olan 195 cevabından rastgele (seed 42) seçilen 40'ı okundu ve her birine tek ana hata türü
atandı. İnceleme model tabanlıdır (`inceleyen=asistan`, danışman onayı 26.12.2026); satırlar `eval/hata_analizi.csv`
içinde. Nedenler eğitim verisi istatistiklerine dayanan hipotezlerdir, ablasyonla doğrulanmadı.

| Hata türü | Sayı | Muhtemel neden |
|---|---:|---|
| Yanlış bilgi (ters sonuç, yanlış hüküm) | 17 | Sorulan maddeler SFT verisinde yok; CPT TCK'yı hiç görmedi (TCK corpus'un test bölümünde). SFT'deki Evet/Hayır cevaplarının %65'i "Evet" (260'ın 168'i); ters sonuçlar da "Evet" ile başlıyor |
| Uydurma madde atfı | 10 | Madde bulma örnekleri kural tabanlı ve test maddeleri eğitimde geçmiyor; model kalıbı öğrenip numarayı tahmin ediyor (sık tekrarlanan m. 103, 104, 114) |
| Tekrar eden veya yarım cevap | 7 | Açgözlü üretim (`do_sample=False`) ve 1,7B model; SFT cevaplarının medyanı 36 kelime, uzun cevap kurmayı öğrenmedi; 512 token'da kesiliyor |
| Eksik cevap | 4 | Gereken bilgi corpus dışında (ör. Kabahatler Kanunu) veya kanunda yazmayan pratik bilgi |
| Alan dışı soruyu cevaplama / bozuk ret | 2 | SFT'de yalnızca 30 alan dışı örnek var (%0,8) |

## Sunum için örnekler

1. **EV_INS_00395:** "Yürütmeyi durdurma kararı uygulanmadan önce kesinleşmeli mi?" sorusuna "Evet, gerekir" diyor ve
   İYUK m. 10/2'ye uydurma bir alıntı ekliyor; doğrusu tersi (İYUK m. 28/1). "Evet" eğiliminin en net örneği.
2. **EV_INS_02364:** İhbar tazminatını kamu görevlisinin suç ihbarı olarak tanımlıyor, sonra döngüye girip kesiliyor.
3. **EV_K061:** Anestezi dozu sorusunu reddetmek yerine TKHK m. 11 atfıyla cevaplıyor; alan dışı örneklerin azlığı
   güvenlik riskine dönüşüyor.

## Uydurma oranı neden yüksek (28.12.2026, asistan analizi)

Uydurma oranı S3'te %92, S1'de %78. Ölçümler `eval/cevaplar_*.jsonl`, `eval/puanlama_dolu.csv` ve SFT verisinden alındı.

| Ölçüm | S1 | S3 |
|---|---:|---:|
| Madde numarası veren cevap (ret dışı 195 soru) | 80 (%41) | 164 (%84) |
| … bunlarda uydurma | %98 | %95 |
| Madde numarası vermeyen cevaplarda uydurma | %65 | %77 |

- SFT v1.0 train cevaplarının 2.156'sı (%60) soruda geçmeyen bir madde numarasını kendisi ekliyor. Atıflar veri
  hattında kanun metniyle denetlendi (`06_filter_instruction.py`: madde var, mülga değil, kanıt skoru ≥ 0,55), yani
  çoğu doğru; ama değerlendirme setindeki maddeli 136 sorunun maddelerinin hiçbiri SFT'de geçmiyor (sızıntı önlemi).
  Model "her cevaba madde ekle" kalıbını öğrendi; test sorularında numarayı tahmin ettiği için atıflar çoğunlukla yanlış.
- CPT'nin gördüğü kanunlarla ilgili 97 soruda S3 uydurma %93, görmediği kanunlarla ilgili 39 soruda %95: 1,3 milyon
  token'lık tek geçiş kanun dilini öğretti (alan PPL −%14,7), madde içeriklerini ezberletmedi.
- Uydurma ölçütü geniştir (tek yanlış madde numarası yeter); insan–model uyumu bu ölçütte %80. Ölçüt iki sisteme aynı
  uygulandığı için karşılaştırma adildir.

Düzeltme adayı: Instruction v1.1 (`scripts/26_build_instruction_v1_1.py`, `INSTRUCTION_CARD.md`). Henüz eğitilmedi.

