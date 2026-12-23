# Danışmana bilgi notu: SFT'de `lm_head.bias` hatası (rehber 11. bölüm)

Hocam, rehberde anılan hatayı SFT'nin ilk adımında gördüm:

```
AttributeError: 'TrainableTokensWrapper' object has no attribute 'bias'
```

Rehberin dediği gibi kütüphane sürümlerini değiştirmedim (trl 1.17.1, peft 0.21.2, transformers 5.22.1).
Hata, TRL'nin loss hesabında `lm_head.bias` okumasından geliyor. PEFT'in `<|im_end|>` satırı için eklediği
katmanda bu özellik yok. Qwen3'ün `lm_head` katmanında bias zaten olmadığı için not defterinde bu katmana
`bias = None` verdim. Ağırlık tarafı eğitilen satırı içeriyor, yani hesap değişmiyor. Yerelde iki hesap yolunun
loss'u aynı çıktı ve eğitim hatasız çalıştı. Ayrıntılar `experiments.md` 26 ve 27. bölümlerde.

Bu çözümle devam ediyorum; uygun görmezseniz değiştiririm.

Ayrıca: Projeyi tek başıma yapıyorum. Rehberdeki grup kalibrasyonu yerine ilk 20 satırı birkaç gün arayla iki kez
puanlayıp iki tur arasındaki uyumu raporlamayı öneriyorum. Uygun mudur?
