# Danışmana not: SFT'de `lm_head.bias` hatası (rehber 11. bölüm)

Hocam, rehberdeki SFT ayarlarıyla (`trainable_token_indices=[<|im_end|> id]`) eğitim ilk adımda duruyor:

```
AttributeError: 'TrainableTokensWrapper' object has no attribute 'bias'
```

Sürümler rehberdeki gibi (trl 1.17.1, peft 0.21.2, transformers 5.22.1); değiştirmedik. Hata Colab'da ve yerelde
Qwen3-0.6B-Base ile tekrarlandı; 1.7B-Base de aynı yapıda. `trainable_token_indices` olmadan eğitim çalışıyor, ama o
zaman `<|im_end|>` satırı eğitilmiyor.

Nasıl ilerlememizi istersiniz?

Ayrıca: Projeyi tek başıma yapıyorum. Rehberdeki grup kalibrasyonu yerine ilk 20 satırı birkaç gün arayla iki kez
puanlayıp iki tur arasındaki uyumu raporlamayı öneriyorum. Uygun mudur?
