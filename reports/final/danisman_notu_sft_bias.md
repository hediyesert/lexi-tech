# Danışmana not: SFT'de `lm_head.bias` hatası (rehber 11. bölüm)

Rehberdeki SFT ayarlarıyla (`LoraConfig(..., trainable_token_indices=[<|im_end|> id])`, `assistant_only_loss=True`)
eğitim ilk adımda duruyor:

```
AttributeError: 'TrainableTokensWrapper' object has no attribute 'bias'
  trl/trainer/utils.py, _fused_forward:  weight, bias = lm_head.weight, lm_head.bias
```

- Sürümler: trl 1.17.1, peft 0.21.2, transformers 5.22.1, accelerate 1.15.0 (rehberdeki gibi, değiştirilmedi).
- Görüldüğü yer: Colab T4, Qwen3-0.6B-Base küçük denemesi. Yerelde de Qwen3-0.6B-Base ile 1 adımda yeniden üretildi.
  Asıl model Qwen3-1.7B-Base de `tie_word_embeddings=True`, aynı hatayı vermesi beklenir.
- Sebep: SFTTrainer kaybı her zaman birleşik LM head yoluyla hesaplıyor ve `lm_head.bias` okuyor. Gömmeler bağlı
  olduğu için `lm_head`, PEFT'in `<|im_end|>` satırını eğitmek için sardığı katman; sarmalayıcıda `bias` yok.
  Bu yolu kapatan bir `SFTConfig` ayarı bulamadık.
- `trainable_token_indices` olmadan eğitim çalışıyor, ama rehbere göre o zaman `<|im_end|>` satırı eğitilmiyor ve
  cevaplar 512 token'da kesilebilir.

Sorumuz: Bu durumda nasıl ilerlememizi istersiniz?

Not: Ayrıca Qwen3 **Base** tokenizer'ının sohbet şablonunu TRL 1.17.1 `assistant_only_loss` için tanımıyor. Instruct
modelin şablonunu kullanıyoruz; iki şablon proje verisindeki 4000 örnekte karakter karakter aynı metni üretiyor
(not defteri 04 bunu her çalışmada yeniden doğruluyor). Bu da `experiments.md` 26. bölümde yazılı.
