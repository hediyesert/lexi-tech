# LexiTech TR - Experiment Log

Bu dosya LexiTech TR projesinin veri hazırlama sürecinde gerçekleştirilen
deneyleri, kullanılan yöntemleri, elde edilen sonuçları ve alınan metodolojik
kararları kayıt altına almak amacıyla oluşturulmuştur.

---

## 1. Dataset Acquisition

LexiTech TR için ilk veri kaynağı olarak Hugging Face üzerinde bulunan iki
Türkçe hukuk veri seti kullanıldı:

- sinanelms/hukukisorular
- OrionCAF/turkish_law_qa_dataset

Kayıt sayıları:

- sinanelms/hukukisorular: 360,598
- OrionCAF/turkish_law_qa_dataset: 18,305
- Toplam ham kayıt: 378,903

Ham veriler `data/raw/` altında JSONL formatında saklandı.

Ham veri katmanı immutable olarak kabul edildi ve sonraki veri işleme
aşamalarında doğrudan değiştirilmedi.

Ham dosyaların bütünlük kontrolü için SHA-256 manifest oluşturuldu.

---

## 2. Schema Extraction

Script:

`02_extract.py`

Farklı şemalara sahip veri kaynakları ortak bir veri yapısına dönüştürüldü.

Ortak alanlar:

- id
- source
- source_split
- source_row
- source_document
- question
- answer
- metadata

Her kayıt için provenance bilgisinin korunmasına dikkat edildi.

Extraction sonucu:

- Input: 378,903
- Output: 378,903

Bu aşamada herhangi bir kayıt silinmedi.

---

## 3. Extracted Dataset Validation

Extraction sonrasında veri doğrulama işlemi gerçekleştirildi.

Kontrol edilen başlıca durumlar:

- Invalid JSON
- Eksik alan
- Null question
- Null answer
- Empty question
- Empty answer
- Invalid ID
- Duplicate ID

Sonuçlarda bozuk JSON veya temel şema problemi tespit edilmedi.

`sinanelms/hukukisorular` veri setinde 1 adet boş cevap bulundu.

Ayrıca veri setlerinde önemli miktarda duplicate kayıt bulunduğu gözlemlendi.

---

## 4. Data Cleaning

Script:

`03_clean.py`

Uygulanan işlemler:

- HTML entity temizleme
- HTML tag temizleme
- Unicode NFC normalization
- Whitespace normalization
- Boş soru veya cevap içeren kayıtların kaldırılması

Sonuç:

- Input: 378,903
- Kept: 378,902
- Removed: 1
- Changed: 15,091

Temizleme aşamasında yalnızca 1 geçersiz kayıt kaldırıldı.

---

## 5. Exact Duplicate Analysis

Script:

`04_analyze_duplicates.py`

Exact duplicate tespiti için temizlenmiş:

`question + answer`

içeriği üzerinden SHA-256 hesaplandı.

Kaynak adı hash hesabına dahil edilmedi. Böylece farklı veri kaynaklarında
bulunabilecek aynı içeriklerin de tespit edilmesi amaçlandı.

Sonuç:

- Toplam temiz kayıt: 378,902
- Unique content: 308,009
- Exact duplicate: 70,893
- Cross-source exact duplicate: 0

---

## 6. Exact Deduplication

Script:

`05_exact_deduplicate.py`

Aynı SHA-256 içerik hash değerine sahip kayıtlardan ilk karşılaşılan kayıt
korundu.

Sonuç:

- Input: 378,902
- Removed: 70,893
- Exact-unique output: 308,009

Bağımsız doğrulama sonucunda:

- Total records: 308,009
- Unique SHA-256: 308,009
- Duplicate SHA-256: 0
- Missing content hash: 0

elde edildi.

---

## 7. MinHash / LSH Pilot Experiment

Script:

`06_minhash_analyze.py`

Exact duplicate olmayan fakat yüksek derecede benzer kayıtların bulunması için
MinHash ve Locality Sensitive Hashing (LSH) yöntemi test edildi.

Parametreler:

- Tokenization: lowercase Unicode word tokens
- Shingle size: 3 words
- MinHash permutations: 128
- LSH threshold: 0.85

İlk 5,000 kayıt üzerinde pilot çalışma gerçekleştirildi.

Sonuç:

- Analiz edilen kayıt: 5,000
- LSH candidate pair: 4
- Gerçek Jaccard >= 0.85: 3

LSH tarafından bulunan bir adayın gerçek Jaccard değeri yaklaşık 0.8214
olduğu için near-duplicate olarak kabul edilmedi.

Bu deney sonucunda LSH çıktılarının doğrudan duplicate kabul edilmemesine,
adayların gerçek shingle Jaccard similarity ile doğrulanmasına karar verildi.

---

## 8. Full Corpus MinHash / LSH Analysis

Script:

`07_minhash_full.py`

Pilot deney başarılı olduktan sonra yöntem 308,009 exact-unique kaydın
tamamına uygulandı.

Bellek kullanımını azaltmak için işlem çok geçişli ve streaming ağırlıklı
olarak tasarlandı.

### Pass 1

Dataset streaming olarak okunarak MinHash imzaları üretildi ve LSH ile aday
çiftler bulundu.

### Pass 2

Yalnızca LSH adaylarında yer alan kayıtlar toplandı.

### Pass 3

LSH adaylarının gerçek 3-word-shingle Jaccard similarity değerleri
hesaplandı.

Sonuç:

- Input records: 308,009
- LSH candidate pairs: 3,091
- Verified Jaccard >= 0.85 pairs: 2,688
- LSH candidate olup doğrulamayı geçemeyen: 403
- Cross-source verified near-duplicate pairs: 0

Bu aşamada hiçbir kayıt silinmedi.

---

## 9. Near-Duplicate Similarity Analysis

Script:

`08_analyze_near_duplicates.py`

Doğrulanmış 2,688 near-duplicate çift üzerinde ek analiz gerçekleştirildi.

Sonuç:

- Verified pair: 2,688
- Etkilenen benzersiz kayıt: 5,097
- Minimum Jaccard: 0.850000
- Maximum Jaccard: 1.000000
- Average Jaccard: 0.937218

Jaccard dağılımı:

- 0.85 - <0.90: 530
- 0.90 - <0.95: 1,012
- 0.95 - <1.00: 915
- 1.00: 231

Ek olarak:

- Aynı soruya sahip çift: 1,458
- Aynı cevaba sahip çift: 1,055

Jaccard = 1.0 olması, kayıtların string/byte seviyesinde exact duplicate
olduğu anlamına gelmemektedir. Jaccard karşılaştırması normalize edilmiş
3-word-shingle kümeleri üzerinde gerçekleştirilmektedir.

---

## 10. Near-Duplicate Cluster Analysis

Script:

`09_analyze_duplicate_clusters.py`

Near-duplicate çiftlerin birbirleriyle ilişkisini incelemek için connected
component mantığında cluster analizi gerçekleştirildi.

Sonuç:

- Verified near-duplicate pairs: 2,688
- Cluster içindeki unique records: 5,097
- Total clusters: 2,494
- Largest cluster: 6 records

Cluster size distribution:

- 2 kayıtlı cluster: 2,410
- 3 kayıtlı cluster: 64
- 4 kayıtlı cluster: 16
- 5 kayıtlı cluster: 3
- 6 kayıtlı cluster: 1

Eğer her cluster'dan yalnızca bir kayıt korunsaydı teorik olarak 2,603 kayıt
çıkarılabilirdi.

Ancak bu değer otomatik olarak silinecek kayıt sayısı olarak kabul edilmedi.

---

## 11. Near-Duplicate Deduplication Decision

Near-duplicate kayıtların bu aşamada otomatik olarak silinmemesine karar
verildi.

Gerekçe:

Hukuki metinlerde küçük metinsel farklılıklar önemli semantik ve hukuki
farklılıklara neden olabilir.

Örneğin:

- süre farklılıkları,
- parasal miktarlar,
- kanun/madde numaraları,
- olumlu/olumsuz ifadeler,
- "yapabilir" / "yapamaz" gibi modal farklılıklar

metinlerin lexical olarak yüksek benzerlik göstermesine rağmen farklı hukuki
sonuçlara sahip olmasına neden olabilir.

Bu nedenle MinHash + LSH aşaması otomatik silme mekanizması olarak değil,
near-duplicate detection ve quality-control mekanizması olarak kullanılacaktır.

Mevcut karar:

- Exact duplicates: kaldırıldı.
- Near duplicates: tespit edildi ve raporlandı.
- Near duplicates: otomatik olarak kaldırılmadı.
- Sonraki veri hazırlama aşamalarında gerekli durumlarda manuel veya
  semantik kontrollü değerlendirme yapılacaktır.

---

## 12. Current Pipeline Status

Mevcut veri pipeline'ı:

378,903 RAW

→ 378,903 EXTRACTED

→ 378,902 CLEANED

→ 308,009 EXACT UNIQUE

→ 3,091 LSH CANDIDATE PAIRS

→ 2,688 VERIFIED NEAR-DUPLICATE PAIRS

→ 2,494 NEAR-DUPLICATE CLUSTERS

Exact-unique corpus mevcut durumda 308,009 kayıttan oluşmaktadır.

Near-duplicate analizi corpus üzerinde herhangi bir otomatik kayıt silme
işlemi gerçekleştirmemiştir.

---

## 13. Vize Rehberi Karşılaştırması (31.10.2026)

Vize Rehberi ile v0.9 karşılaştırıldı. Ana bulgular:

- Instruction seti 124.510 kayıt, rehber kontrollü 3-5 bin örnek istiyor. Görev türlerinin %49'u `other`,
  sınır davranışı örneği yok, `source_document` bir kanun belgesine değil batch dosyasına bağlı.
- PDF çıkarma script'i yok, 8 temizleme script'i kaydı tutulmamış argümanlarla çalışmış.
- Domain kayıtlarında URL boş, `publication_year` ve `subtopic` yok, 3 chunk sürümü yan yana duruyor.
- Manuel incelemede 200 kayıttan 2'si bakılmış.

Karar: v0.9 havuzunu düzeltmek yerine, birebir tekrardan arındırılmış havuzdan yeniden seçim yapılacak.

## 14. Extraction Aracı Tespiti (31.10.2026)

PyMuPDF, pdfplumber ve pypdf, mevcut `data/extracted/legislation` dosyalarıyla karşılaştırıldı.

- pypdf, sayfalar `\n\n` ile birleştirildiğinde 12 dosyanın 12'sini bayt düzeyinde üretti.
- PyMuPDF her dosyada farklı sonuç verdi.

Karar: pypdf `02b_extract_legislation.py` içinde kullanılacak. 1.540 sayfanın hepsinde metin katmanı var, OCR gerekmedi.

## 15. Tek Temizleme Script'i (31.10.2026)

Sayfa başlığı silme, NFC ve `ğ` boşluğu düzeltmesi tek fonksiyonda birleştirildi.

- 12 kanunun 11'i v0.9 temiz metniyle bayt düzeyinde aynı çıktı.
- 5510 farklı: yalnızca o kanunda `ş` önündeki boşluk düzeltilmişti.
- Aynı hata diğer 11 kanunda duruyordu (`Ba şbakan`, `ki şilik`).

Karar: Sözlük tabanlı onarım tüm kanunlara uygulanacak. Boşluk dışı karakterin değişmediği hash ile doğrulanacak.

## 16. Kanıt Filtresi (31.10.2026)

Her soru-cevabın atıf yaptığı madde metni bulundu, cevap kelimelerinin maddede geçme oranı ölçüldü.

- Girdi 308.009, aday 31.962.
- En büyük eleme nedeni doğrulanamayan içtihat atfı (78.837), sonra cevaptaki site adresi (62.102).

Karar: Corpus'ta karar metni olmadığı için içtihat atıfları dışarıda kalacak. Hedefteki yargı kararı desteği
için ayrı karar kaynağı gerekiyor.

## 17. Görev Türleri ve Sınır Örnekleri (31.10.2026)

Kaynak veri setinde bulunmayan üç örnek türü eklendi:

- `madde_bulma`: 351 örnek, kanun başlıklarından kuralla üretildi, doğruluğu metinden garantili.
- `bilgi_yetersizligi`: 229 örnek. Olmayan madde, doğrulanamayan karar, kapsam dışı kanun, kişiye özel tahmin.
- `alan_disi`: 42 örnek, elle yazıldı.

Karar: Görev türü başına tavan %20, kanun başına tavan %20. Sonuç 4.000 örnek.

## 18. İlk Kalite Turu (31.10.2026)

Asistan ön incelemesi yapıldı, insan onayı değildir.

- Domain: 150 chunk'ın başı ve sonu okundu. Harf aralıklı metin ve kopuk baş harf bulundu, temizleme düzeltildi.
- Instruction: 60 kaynaklı kayıt maddesiyle karşılaştırıldı. 3 kayıt reddedildi (site adresi, karar numarası,
  LLM notu), 1 kayıt hukukçuya bırakıldı.

Karar: Tekil silme yerine aynı türü yakalayan kurallar eklendi. `source_artifact` kuralı 62.102 kayıt eledi.
`neden_sonuc` kuralı daraltıldı, çünkü `nedeni` ve `sebebi` kelimeleri 60 kayıtta 4 yanlış etikete yol açtı.

## 19. Pipeline Sadeleştirme (31.10.2026)

95 script 13 adımlı pipeline ve yardımcı dosyalarla toplam 15 dosyaya indi, eskiler `archive/` altına taşındı. `run_pipeline.py` ve 14 otomatik test eklendi.
Domain v1.0 `reports/sources/domain_sections_v1.0.csv` dosyasıyla v0.9 ara dosyalarından bağımsız hale getirildi.

## 20. İnsan İncelemesi Hazırlığı (31.10.2026)

Domain örneklemi son temizlik turundan önce çekildiği için chunk kimlikleri kaymıştı: 150 kimlikten 1'i bulunamadı,
kalanların metni değişmiş olabilirdi.

Karar: İlk asistan turu `qc_domain_assistant_round1_v1.0.csv` olarak ayrıldı, insan incelemesi için güncel veriden yeni
150 chunk çekildi. Excel dosyası cevabı kaynak maddeyle yan yana gösterir, `qc_review_sheet.py import` sonuçları geri alır.

## 21. Asistan Ön İncelemesi, İkinci Tur (31.10.2026)

200 instruction örneği kaynak maddeyle karşılaştırıldı, 150 domain chunk'ı tam metin deseniyle tarandı. Bu insan onayı değildir.

- Ekli süreler sayı kontrolünden kaçıyordu: TCK m. 106/2 için `beş yıla` diyen eski cevap geçmişti.
- 166 cevapta `(Kaynak: gaiplik-nedir.html)` izi vardı.
- `TMK` kısaltması Terörle Mücadele Kanunu'nu Medeni Kanun'a bağlıyordu.
- Domain chunk'larının yaklaşık onda birinde kısmi harf aralığı kalmıştı.

Karar: Hepsi kurala çevrildi, 7 kayıt elle reddedildi, 10 kayıt hukukçu görüşüne bırakıldı. Son yapımda filtreden 28.866 aday kaldı.

## 22. İnsan İncelemesi Kararı (31.10.2026)

Karar: Vize teslimi insan incelemesi olmadan yapılacak. Rehberin manuel kontrol şartı tam karşılanmıyor; bu durum raporlarda
ve sunumda açıkça yazılı, danışmana bildirilecek. `kalite_inceleme_v1.0.xlsx` final döneminde tamamlanmak üzere hazır tutuluyor.

## 23. Final Dönemi Hazırlığı (27.11.2026)

Final Rehberi'ne göre veri düzeni, değerlendirme seti ve Colab not defterleri hazırlandı. Model eğitimi yapılmadı.

- Rehberin istediği `instruction_{train,validation,test}.jsonl` dosyaları vizedeki ayrım korunarak yazıldı.
- Evaluation Dataset v1.0 taslağı: 223 soru (161 instruction test, 62 asistan taslağı). 12 görev türü korundu,
  her türde en az 15 soru. Sızıntı kontrolünde 3 test sorusu takıldı ve çıkarıldı.
- Corpus'un validation (Anayasa) ve test (TCK) kümeleri tek kanundan oluşuyor; alan PPL yalnızca TCK ile ölçülecek.
- CPT verisi ~1,6M token olacağı için rehberdeki `eval_steps=200` hiç doğrulama üretmez; aralık toplam adımın
  onda biri olarak belirlendi.

Karar: Asistan taslağı sorular `origin=asistan_taslagi` olarak tutulur. Bir grup üyesi yeniden yazmadan
`elle_yazildi` sayılmaz, puanlamayı yalnızca grup yapar. Sapmalar `reports/final/FINAL_DURUM.md` içinde.

## 24. Yerel Kod Denemesi (28.11.2026)

Not defterleri 01–05, 20 MB'lık rastgele ağırlıklı `trl-internal-testing/tiny-Qwen3ForCausalLM` ile CPU'da hücre
hücre çalıştırıldı (`scripts/smoke_local.py`). Amaç kodun çalıştığını görmekti; sayılar anlamsızdır. Diskte ~5 GB
yer olduğu için Qwen3-0.6B ile deneme Colab'a bırakıldı.

- `lm_eval` PATH'te yoksa sınav sessizce atlanıyordu. Artık aktif Python'dan çağrılıyor, hata verirse hücre duruyor.
- TRL 1.17 `assistant_masks` sütununu `labels` içine katıp siliyor; SFT maske kontrolü `labels` üzerinden yapıldı.
  Kontrol, `<|im_end|>`'in loss'a girdiğini de doğruluyor.
- Küçük denemede SFT 14 adım sürüyor; doğrulama aralığı denemede 5 adıma indirildi, asıl eğitimde 50 kalıyor.
- Rehberin özet tablosunda S1 TurkishMMLU var; not defteri 01'e eklendi.
- Puanlama tablosu, analiz ve bootstrap deneme cevaplarıyla uçtan uca çalıştı.

Karar: Asıl eğitimden önce Colab'da Qwen3-0.6B ile küçük deneme ve checkpoint'ten devam denemesi yapılacak.

## 25. Rehberin Güncel Sürümü: <|im_end|> Satırı (23.12.2026)

Final Rehberi'nin yeni sürümü SFT'ye kural ekledi: LoRA'ya ek olarak `<|im_end|>` gömme satırı eğitilecek
(`trainable_token_indices`), parametre sayısı 17.434.624 olmalı, merge sonrası yalnızca bu satır değişmiş ve
`lm_head` bağlı kalmış olmalı, 50–100 validation sorusunda durma sayılmalı.

Not defterleri 04 ve 05 buna göre değiştirildi ve küçük test modeliyle yerelde baştan sona çalıştırıldı:
eğitilen parametre 11.008 → 11.016 (modelin gizli boyutu 8, yani tek satır); merge sonrası yalnızca 151645 numaralı
satır değişti; durma sayımı çalıştı (rastgele ağırlıklı modelde 0/10, beklenen). Rehberin uyardığı `lm_head.bias`
hatası görülmedi; ancak test modelinde giriş ve çıkış gömmesi bağlı değil, Qwen3-1.7B'de bağlı. Hata gerçek modelde
çıkabilir; not defteri bu durumda sürüm değiştirmeden durup danışmana bildirmeyi söyler.

Karar: Teslim öncesi 14 soru `reports/final/TESLIM_KONTROL.md` içinde, kaynak ve durumla izleniyor.

## 26. Colab Küçük Deneme (23.12.2026)

Qwen3-0.6B ile `SMOKE = True`, T4 GPU. Sayılar yalnızca kodu sınar, raporda kullanılmaz.

- Not defteri 01 hatasız: S0 perplexity ve TurkishMMLU (20 soru/ders, 36,1), S1 10/10 cevap, 8'i `<|im_end|>` ile durdu.
- Not defteri 02: Colab'da hazır kurulu `torchao` 0.10, PEFT 0.21.2'nin içe aktarılmasını bozdu
  (`ImportError: ... only versions above 0.16.0`). Paket projede kullanılmadığı için kurulum hücresinde kaldırıldı;
  rehberdeki kütüphane sürümleri değişmedi.
- Not defteri 03 hatasız: S2 alan PPL 9,78 → 9,58, genel PPL 13,95 → 13,97, TurkishMMLU 35,6 (deneme ölçeği).
- Not defteri 04: `SFTTrainer` "chat template is not training-compatible" hatası verdi. Sebep: Qwen3 **Base**
  tokenizer'ları (0.6B ve 1.7B) Qwen3 şablonunun eski bir sürümünü taşıyor; TRL 1.17.1 `assistant_only_loss` için
  yalnızca tanıdığı şablonları eğitim sürümüne çevirebiliyor. Instruct modelin şablonu TRL'nin bildiği sürümle aynı.
  İki şablon proje verisindeki 4000 örnekte (sistem + soru + cevap, `enable_thinking` açık ve kapalı) karakter
  karakter aynı metni üretti. Not defteri 04 bu aynılığı kendi verisinde yeniden doğrulayıp şablonu instruct
  sürümüyle değiştiriyor; 05 birleştirmede S3 tokenizer'ına aynı şablonu yazıyor. Kütüphane sürümleri değişmedi.
  Gerçek eğitim de aynı hatayla duracaktı; yerel deneme bunu göremedi çünkü küçük test modelinin şablonu zaten
  eğitim işaretleri içeriyordu.
- `drive.mount` varsayılan 2 dakikalık bekleme izin penceresinde doldu; 10 dakikaya çıkarıldı.
- Not defteri 04, şablon düzeltmesinden sonra: veri, maske kontrolü ve `trainable_token_indices` hazırlığı geçti;
  `trainer.train()` ilk adımda rehberin 11. bölümünde anılan hatayla durdu:
  `AttributeError: 'TrainableTokensWrapper' object has no attribute 'bias'`.
  Yerelde Qwen3-0.6B-Base ile yeniden üretildi (trl 1.17.1, peft 0.21.2, transformers 5.22.1, CPU, 1 adım).
  Hata `trl/trainer/utils.py` içindeki `_fused_forward`'dan geliyor: SFTTrainer her adımda kaybı birleşik LM head
  yoluyla hesaplıyor ve `lm_head.bias` okuyor. Model `tie_word_embeddings=True` olduğu için `lm_head`, PEFT'in
  `<|im_end|>` satırını eğitmek için sardığı gömme katmanı; sarmalayıcıda `bias` yok. Bu yol bir ayarla kapatılamıyor.
  Rehbere uyarak kütüphane sürümleri değiştirilmedi ve kod etrafından dolaşılmadı; danışmana soruldu.

## 27. SFT `lm_head.bias` Hatasının Çözümü (23.12.2026)

Rehber 11. bölüm bu hatada sürüm değiştirilmemesini ve danışmana haber verilmesini istiyor; kod düzeltmesini
yasaklamıyor. Sürümler aynı kalarak çözüldü:

- PEFT'in sarmalayıcısı `weight` isteğini, eğitilen `<|im_end|>` satırını içeren birleşik matrisle (türevlenebilir)
  cevaplıyor; yalnızca `bias` adını tanımıyor. Qwen3'ün `lm_head` katmanında bias yok (`None`).
- Not defteri 04, trainer kurulduktan sonra sarmalayıcıya `bias = None` veriyor; önce asıl katmanın bias'ının
  gerçekten `None` olduğunu `assert` ile denetliyor.
- Yerel sağlama (Qwen3-0.6B-Base, CPU, 16 örnek): TRL'nin birleşik yolundaki loss 3,47303, modelin normal
  yolundaki loss 3,47297 (fark parçalı hesaptan gelen yuvarlama). 3 adım eğitim hatasız tamamlandı, loss
  3,68 → 2,82; `<|im_end|>` satırının eğitilen kopyası değişti.
- Danışmana bilgi notu: `reports/final/danisman_notu_sft_bias.md`.

## 28. Colab Küçük Deneme: Not Defteri 04 ve 05 (24.12.2026)

Qwen3-0.6B ile `SMOKE = True`, T4 GPU. Sayılar yalnızca kodu sınar, raporda kullanılmaz.

- Not defteri 04: `lm_head.bias = None` düzeltmesi Colab'da da çalıştı; SFT 14 adım / 2 epoch hatasız bitti.
  Doğrulama loss'u 2,684 → 2,571 → 2,553. Cevap maskesi 132 token'ın 66'sını loss'a alıyor.
- Checkpoint'ten devam testi (rehber Hafta 1): çalışma zamanı silindi, `checkpoint-10` ve `checkpoint-14` elle
  silindi, `RESUME = True` ile yeniden çalıştırıldı. Eğitim `checkpoint-5`'ten devam edip 14. adımda bitti;
  doğrulama loss'u ilk çalıştırmayla aynı (10. adım 2,5705 / 2,5706; 14. adım 2,5525 / 2,5525).
- Not defteri 05 hatasız: birleştirmeden sonra gömme matrisinde yalnızca 151645 (`<|im_end|>`) satırı değişti.
  S3 TurkishMMLU 36,1 (deneme ölçeği).
- **Durma:** duman testinde 0/5, validation durma sayımında 0/10, değerlendirme cevaplarında 0/10 cevap
  `<|im_end|>` ile durdu. Teşhis için geçici bir hücrede (depoya girmedi) 30 train örneğinde, cevabın hemen
  sonunda `<|im_end|>` olasılığı ölçüldü: S2 medyan 5,1×10⁻⁹, S3 medyan 4,3×10⁻⁵ (yaklaşık 8.500 kat artış),
  0,5'i geçen örnek 0/30. Yani satır öğreniliyor, ama 100 örnek ve 14 adım durmayı öğretmeye yetmiyor.
  Gerçek eğitimde (1.7B, bütün veri, 2 epoch) not defteri 05'teki 100 soruluk durma sayımı belirleyici olacak;
  orada da düşük çıkarsa rehberin 15. bölümündeki tabloya bakılacak.

## 29. Gerçek Çalıştırma: Not Defteri 01 (24.12.2026)

`SMOKE = False`, T4 GPU; S0 Qwen/Qwen3-1.7B-Base, S1 Qwen/Qwen3-1.7B, değerlendirme seti v1.0 (229 soru).
Sonuçlar Drive'da `bitirme/eval/sonuclar.json` ve `cevaplar_S1.jsonl`; not defteri 05'ten sonra depoya kopyalanacak.

| Ölçüm | S0 | S1 |
|---|---|---|
| Alan perplexity | 6,55 (mean_loss 1,8788) | – |
| Genel perplexity | 8,88 (mean_loss 2,18369, 1.058 blok) | – |
| TurkishMMLU (5-shot) | 47,2 | 44,7 |

- TurkishMMLU dersleri, S0 / S1: biyoloji 42 / 40, kimya 44 / 39, coğrafya 59 / 48, tarih 48 / 40,
  matematik 31 / 35, felsefe 69 / 60, fizik 38 / 35, din kültürü 56 / 64, Türk dili ve edebiyatı 38 / 41.
- S1, 229 sorunun hepsini cevapladı; **yalnızca 36'sı (%15,7) `<|im_end|>` ile durdu**, kalanı 512 token'da kesildi.
  Örneklere bakıldı: kesilen cevaplar ilk cümlelerde soruyu cevaplıyor, sonra greedy çözümlemede aynı ifadeyi
  tekrar eden bir döngüye giriyor (ör. "hakimin onayını alması için" tekrar tekrar). Bu, rehberin sabitlediği
  ayarlarda (`do_sample=False`, 512 token) hazır modelin davranışı; ayar S1 ve S3 için aynı kalacak, değiştirilmedi.
  Puanlamada kesilen cevaplar olduğu gibi değerlendirilecek; S3'ün durma oranı aynı ölçüyle karşılaştırılacak.

## 30. Gerçek Çalıştırma: Not Defteri 02, CPT (24.12.2026)

`SMOKE = False`, T4 GPU, S0 Qwen/Qwen3-1.7B-Base üzerine LoRA r=32 (`all-linear`), 1 epoch, lr 1e-4 cosine,
1.024 token'lık paketler, etkin batch 16. Adaptör Drive'da `bitirme/models/cpt_adapter`, eğri `models/cpt_loss.png`.

- Veri: 738 alan belgesi, **1.294.534 alan token'ı + 145.070 genel token** (genel payı %10,08); doğrulama 33 belge.
  Önceki tahmin (~1,44M + ~0,16M) bundan biraz yüksekti; gerçek sayı not defterinin kendi sayımıdır.
- 88 adım, **31,2 dakika**, tek oturumda bitti (checkpoint'ten devam gerekmedi).

| Adım | 8 | 16 | 24 | 32 | 40 | 48 | 56 | 64 | 72 | 80 | 88 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Eğitim loss | 2,079 | 2,015 | 2,047 | 1,920 | 1,946 | 1,912 | 1,899 | 1,867 | 1,914 | 1,840 | 1,860 |
| Doğrulama loss | 1,946 | 1,918 | 1,889 | 1,872 | 1,862 | 1,855 | 1,848 | 1,843 | 1,840 | 1,839 | 1,839 |

- Doğrulama loss'u her ölçümde düştü ve sonda düzleşti; eğitim loss'u doğrulamanın altına inmedi.
  Ezberleme işareti yok. Düşüş küçük (1,946 → 1,839) çünkü veri tek epoch ve ~1,4M token.
- Alan perplexity'si üzerindeki etki not defteri 03'te merge edilmiş S2 ile ölçülecek.

## 31. Gerçek Çalıştırma: Not Defteri 03, S2 Ölçümü (24.12.2026)

CPT adaptörü S0 ile birleştirildi, `bitirme/models/domain_base_v1.0` olarak kaydedildi; ölçümler bu birleşik
modelle yapıldı (adaptörlü model değil).

| Ölçüm | S0 | S2 | Değişim |
|---|---|---|---|
| Alan perplexity (TCK) | 6,546 | **5,584** | %14,7 düştü |
| Genel perplexity | 8,879 | 9,001 | %1,4 arttı |
| TurkishMMLU (5-shot) | 47,2 | 46,9 | −0,3 puan |

- TurkishMMLU dersleri, S0 / S2: biyoloji 42 / 44, kimya 44 / 43, coğrafya 59 / 54, tarih 48 / 47,
  matematik 31 / 33, felsefe 69 / 65, fizik 38 / 42, din kültürü 56 / 56, Türk dili ve edebiyatı 38 / 38.
- CPT alan metninde modeli belirgin biçimde iyileştirdi; genel Türkçede kayıp küçük. %10 genel veri karışımı
  (replay) unutmayı sınırlamış görünüyor. TurkishMMLU'daki 0,3 puanlık fark gürültü
  düzeyinde; bu tek ölçümle kayıp ya da kazanç denemez.
- Sınır: alan perplexity'si yalnızca TCK test metniyle ölçülüyor (rehberdeki tanım).

## 32. Gerçek Çalıştırma: Not Defteri 04, SFT (24–25.12.2026)

`SMOKE = False`, T4 GPU, başlangıç S2. Veri 3.568 train / 216 validation. Kontroller geçti: eğitilen parametre
17.434.624 (rehberle aynı), `lm_head.bias = None` verildi, cevap maskesi 132 token'ın 66'sı. 446 adım (2 epoch).

| Adım | 50 | 100 | 150 | 200 | 250 | 300 | 350 | 400 | 446 |
|---|---|---|---|---|---|---|---|---|---|
| Eğitim loss | 1,802 | 1,623 | 1,580 | 1,531 | 1,422 | 1,400 | 1,372 | – | – |
| Doğrulama loss | 1,829 | 1,672 | 1,605 | 1,581 | 1,585 | 1,580 | 1,574 | 1,572 | 1,5715 |

- Seçilen checkpoint `checkpoint-446` (en düşük doğrulama loss'u 1,5715). Doğrulama loss'u ilk epoch'ta belirgin
  düştü, ikinci epoch'ta çok az düşerek düzleşti; yükselmedi. Eğitim loss'u ikinci epoch'ta doğrulamanın altına
  indi (1,37'ye karşı 1,57): model eğitim örneklerine daha iyi uyuyor ama doğrulamada kötüleşme yok, yani
  belirgin ezberleme yok. 400 ve 446. adımların eğitim loss'ları tarayıcıda görülemedi (eğri `models/sft_loss.png`).
- Oturum olayı: 24.12 22:42'de tarayıcının Colab bağlantısı 356. adımda koptu. Yeniden bağlanırken Colab ücretsiz GPU
  kotasının dolduğunu söyledi. Eski çalışma zamanı ise arka planda eğitimi bitirmiş ve `checkpoint-400`,
  `checkpoint-446` ve `sft_adapter`'ı Drive'a kaydetmiş. 25.12'de `RESUME = True` ile yeniden çalıştırılınca
  Trainer en son checkpoint'i (446) buldu, adım atmadan bitirdi ve en iyi checkpoint'i yükleyip `sft_adapter`'a
  yeniden yazdı. `sft_egitim_ozeti.json`'daki `sure_dakika_bu_oturum: 0.2` bu ikinci oturumdur; asıl eğitim
  süresi yaklaşık 38 dakika (356 adım 30,5 dk'da).
- Drive'da yer açmak için `bitirme/deneme` (küçük deneme çıktıları, raporda kullanılmıyor) kullanıcının onayıyla
  kalıcı olarak silindi.

## 33. Gerçek Çalıştırma: Not Defteri 05, S3 (25.12.2026)

S2 + `sft_adapter` birleştirildi, `bitirme/models/domain_assistant_v1.0` olarak kaydedildi; `generation_config.eos_token_id`
`<|im_end|>` (151645).

- Merge kontrolü geçti: gömme matrisinde yalnızca 151645 satırı değişti, `lm_head` giriş gömmesiyle aynı matris.
- Duman testi (5 değerlendirme sorusu): 5/5 cevap `<|im_end|>` ile durdu, 43–89 token. (Küçük denemede 0/5.)
- **Durma sayımı (100 validation sorusu): 79/100 kendiliğinden durdu.** Rehber 15. bölümdeki "bütün cevaplar 512'de
  kesiliyor" sorunu yok; `<|im_end|>` satırının eğitimi işe yaradı. Kalan 21 cevap 512 token'da kesildi.
- Değerlendirme cevapları (229 soru, S1 ile aynı ayarlar): **171/229 (%74,7) durdu**; S1'de 36/229 (%15,7).
- TurkishMMLU (5-shot): **S3 46,1** (S0 47,2, S1 44,7, S2 46,9). Dersler: biyoloji 39, kimya 41, coğrafya 51, tarih 45,
  matematik 35, felsefe 67, fizik 44, din kültürü 54, Türk dili ve edebiyatı 39.
- Oturum olayı: ilk çalıştırmada Drive izni 10 dk'yı geçince bağlama hata verdi, yeniden çalıştırıldı. Cevaplar
  yazıldıktan sonra (20:53) uygulama yeniden başladı ve çalışma zamanı kapandı; yeniden çalıştırmada birleştirme ve
  bütün cevaplar atlandı (`0 yeni; 229 / 229`), yalnızca TurkishMMLU baştan ölçüldü.
- Cevapların içeriği puanlanmadı; puanlama kör tabloda proje sahibi tarafından yapılacak.

## 34. Puanlama, Analiz ve Hata Analizi (26.12.2026)

- Kör puanlama tablosu 458 satır (229 soru × S1, S3). İlk 20 satırı proje sahibi puanladı (kalibrasyon 1. turu,
  `eval/kalibrasyon_tur1.csv`). Proje tek kişilik olduğu için danışman 26.12.2026'da yüz yüze model tabanlı puanlamayı
  onayladı (proje sahibinin bildirimi); kalan 438 satır `puanlayan=asistan` etiketiyle, aynı ölçütler ve ilk 20 satır
  ölçek örneği olarak puanlandı. Puanlayıcı `anahtar.csv`'yi görmedi.
- İnsan–model uyumu (ilk 20 satır, model insan puanlarını görmeden): doğruluk %90 birebir / %100 ≤1 fark, kapsam %85 /
  %100, uydurma %80, doğru ret 3/4. Farkların çoğu uydurma kararında (model yan hataları da uydurma saydı).
- Sonuç (ret soruları hariç 195 soru; doğru ret 34 ret sorusu):

| Sistem | Doğruluk | Kapsam | Uydurma | Doğru ret |
|---|---|---|---|---|
| S1 Qwen3-1.7B | 1,16 | 1,09 | %78 | %0 |
| S3 Domain Assistant v1.0 | 1,22 | 1,15 | %92 | %62 |

- Bootstrap (S3 − S1 doğruluk, 1000 tekrar): +0,06, %95 aralık [−0,02, +0,14] → anlamlı fark bulunamadı.
- Görev türü: S3 yalnızca ret türlerinde açıkça iyi (bilgi yetersizliği 4,0, alan dışı 3,7; S1 1,0 / 1,1). Diğer 10
  türde iki model 1,0–1,6.
- Hata analizi: 195 düşük puanlı S3 cevabından 40'ı (seed 42) model tabanlı incelendi: yanlış bilgi 17, uydurma atıf 10,
  tekrar/yarım 7, eksik 4, alan dışı cevaplama 2. Doğrulanan veri bulgusu: SFT eğitimindeki Evet/Hayır ile başlayan
  cevapların 260'ın 168'i (%65) "Evet". TCK corpus'un test bölümünde, yani CPT bu kanunu görmedi.

Karar: Olumsuz sonuç raporlanır. Asistan hukuki doğrulukta hazır modelden iyi değil; kazanç ret davranışında. Olası
iyileştirmeler: daha büyük ve kanun kapsamı dengeli CPT, SFT'de dengeli Evet/Hayır ve daha çok alan dışı örnek, RAG.

## 35. Hugging Face Yüklemesi (27.12.2026)

- Ücretsiz `lexitech-tr` organizasyonu açıldı. Kişisel hesapta gizli bir depo tek bir kişiyle paylaşılamadığı için danışman erişimi organizasyon üyeliğiyle verilecek.
- Write yetkili token Colab Secrets'a `HF_TOKEN` olarak eklendi; hiçbir hücrede yazdırılmadı.
- Not defteri 06 çalıştırıldı: `lexitech-tr/lexitech-tr-domain-base-v1.0` ve `lexitech-tr/lexitech-tr-domain-assistant-v1.0` gizli olarak açıldı; model kartları depo README'si olarak yüklendi.
- Dışarıdan kontrol: iki depo da oturum açmadan 401 veriyor, yani herkese açık değil.
- Danışman adı (Asım Sinan Yüksel) kartlara yazıldı; HF'teki README'ler GitHub'daki kartlardan yenilendi (yalnızca `README.md`, model dosyaları değişmedi).
- Kalan: danışmanı organizasyona `read` rolüyle eklemek.

## 36. Instruction v1.1 Adayı: Uydurma Atıf Düzeltmesi (28.12.2026)

- Soru: S3'ün uydurma oranı neden yüksek (%92)? Ölçüm: S3 cevaplarının %84'ü madde numarası veriyor (S1 %41),
  bunların %95'i uydurma. SFT v1.0 train cevaplarının %60'ı soruda olmayan madde numarası ekliyor; değerlendirme
  maddelerinin hiçbiri SFT'de yok. CPT'nin gördüğü kanunlarda uydurma %93, görmediklerinde %95.
- İlk yorumum (atıflar doğrulanmamış) yanlıştı: `06_filter_instruction.py` atıfları kanun metniyle zaten denetliyor.
  Sorun atıfların doğruluğu değil, modelin test sorularında numara üretme alışkanlığı.
- `scripts/26_build_instruction_v1_1.py`: soruda olmayan atıfları cevaptan çıkarır (1.254 cevap), temizlenemeyenleri
  atar (497), Evet/Hayır'ı eşitler (47 çıktı). Train 3.568 → 3.024, validation 216 → 188, test aynı.
- İlk sürümde iki kusur bulundu ve düzeltildi: sıra sayısından sonra büyük harf ("63. Maddesi") ve kanun adı yazılmamış
  atıfların ("Kanun'un 63. maddesi") kaçması. Denetim artık kanun adına bakmadan bütün madde numaralarını sayıyor.
- `06_filter_instruction.py`: `datasketch` importu yalnızca yakın tekrar adımına taşındı (atıf çözücü başka scriptten
  çağrılabilsin diye); davranış aynı.
- Testler: `tests/test_instruction_v1_1.py` (6 kural), toplam 35 test geçti.
- Eğitilmedi. Rehber 7. hafta yeni eğitim istemiyor ve GPU kotası dolu. Sonraki adım: v1.1 dosyalarını Drive'a
  yükleyip SFT'yi ayrı klasörlerle (v1.0 modellerinin üzerine yazmadan) yeniden çalıştırmak, aynı 229 soruyla ölçmek.
- Not defterleri v1.1 için hazırlandı: `config.yaml` → `final.sft_data_version` ("1.0" varsayılan). "1.1" iken 04
  `instruction_*_v1.1.jsonl` okur ve `sft_run_v1.1`, `sft_adapter_v1.1`, `sft_loss_v1.1.png` yazar; 05
  `domain_assistant_v1.1` kurar, `cevaplar_S3_v1.1.jsonl` ve `S3_v1.1_*` sonuç anahtarlarını yazar. Canlı gösterim
  hücreleri v1.0'da kaldı. `scripts/27_package_sft_data.py` Drive paketi üretir (`bitirme_sft_paketi_v1.1.zip`,
  0,6 MB); not defteri paketi kendisi açar. Hücreler sözdizimi denetiminden geçti; Colab'da çalıştırılmadı.

## 37. Domain Corpus v1.1 Adayı: Ek Mevzuat (31.12.2026)

- **Amaç:** CPT corpus'unu rehberin üst sınırına (20M token) yaklaştırmak. Kullanıcının kararı: yalnızca mevzuat
  (mahkeme kararı yok, çünkü ret soruları AYM ve KTK'ya dayanıyor); sunum yapıldığı için v1.1 olarak ayrı klasörde.
- **Kaynak:** mevzuat.gov.tr `MevzuatDatatable` listesi. Kanun: 918 yürürlükteki kanundan 12 mevcut, 6 ret kanunu
  ve 146 değişiklik/onay kanunu çıkarıldı, 741 aday (`reports/sources/legislation_candidates_v1.1.csv`). Kanunlar
  8,10M token verince kullanıcı ikinci izni verdi: tüzük, içtüzük, CB/BK yönetmelikleri, KHK, CB kararnameleri;
  ret kanunlarına bağlı 3 belge çıkarıldı, 505 aday (`legislation_candidates_v1.1_ek.csv`). 31.12.2026'da saniyede
  bir istekle indirildi: 1.246 dosya, 461 MB, hata 0. SHA-256 envanteri `reports/sources/legislation_inventory_v1.1.csv`.
  Aynı kanun numarası farklı tertiplerde 13 kez tekrar ettiği için kimlik `tertip_no` (diğer türlerde `tur_tertip_no`).
- **İşleme (`scripts/29`):** v1.0'ın 03b temizlik ve 05 chunk fonksiyonları aynen kullanıldı. Doğrudan indirilen
  PDF'lerde tarayıcı sayfa başlığı yok. Boşluk onarım sözlüğü v1.0 kanunları + yeni belgelerden kuruldu; her belgede
  boşluk dışı karakterlerin değişmediği doğrulandı. Değişiklik tabloları (kanun, KHK, yönetmelik, tüzük) ve Türkçe
  olmayan chunk'lar dışlandı; harf içermeyen chunk'ın dili `bilinmiyor` yapılıp dışlanıyor.
- **Sonuç:** 8.772 yeni chunk, 14,18M yeni token; train 15,47M token. Validation/test v1.0 kopyası (perplexity
  karşılaştırması bozulmaz). İlk tahmin (7,7 bayt/token, v1.0 tarayıcı PDF'lerinden) tutmadı; gerçek ~29 bayt/token.
- **Sızıntı (`scripts/30`):** 229 sorudan 15'inin referans cevabı yeni chunk'larla 8 kelime paylaşıyor; hepsi
  kalıp ifade (ceza aralıkları, "tarihten itibaren", kira süresi), soru metninde ve ret sorularında çakışma yok.
  Değerlendirme (inceleyen=asistan): sızıntı değil. Ret kanunlarına 167 atıf geçiyor, metinleri yok.
- **Testler:** `tests/test_domain_v1_1.py` (8 kural) dahil 43 test geçti.
- **Ayar:** `final.cpt.max_domain_tokens` 20M → 18M (genel veri alanın 1/9'u, toplam 20M). v1.0 bundan etkilenmez
  (1,29M). Yeni `final.cpt_data_version`; not defterleri 02–05 `cpt_v1.1`, `cpt_adapter_v1.1`, `domain_base_v1.1`,
  `S2_v1.1_*` yazar; SFT çıktıları iki sürüme bağlı ad alır (`sft_adapter_cpt1.1`, `S3_cpt1.1`). Ayar hücresinde
  SFT v1.1'de `SUF`'un tanımından önce kullanılması hatası da düzeltildi. Colab'da çalıştırılmadı (GPU kotası dolu).
  Drive paketi `bitirme_cpt_paketi_v1.1.zip` 12,5 MB.
- **Tahmini eğitim:** 15,47M alan + 1,72M genel ≈ 17,2M token ≈ 1.050 adım; v1.0 hızıyla (88 adım 31 dk) ~6,2 saat
  T4 (rehber sınırı 10 saat).
