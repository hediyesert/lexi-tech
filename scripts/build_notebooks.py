"""notebooks/*.ipynb dosyalarını üretir: python scripts/build_notebooks.py notebooks
Not defterlerini elle değil bu dosyadan değiştirin.
"""
import json, sys
from pathlib import Path
OUT = Path(sys.argv[1])

def nb(cells):
    return {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4"},
            "kernelspec": {"name": "python3", "display_name": "Python 3"}, "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}
def md(t): return {"cell_type": "markdown", "metadata": {}, "source": t.strip("\n").splitlines(True)}
def code(t): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n").splitlines(True)}

SETUP = [
md("""
## 0. Her oturumda önce bu hücreler
Çalışma zamanı türü **T4 GPU** olmalı. Her ana adımdan önce *Çalışma zamanı → Oturumu yeniden başlat*.
Depo özelse Colab *Secrets* bölümüne `GITHUB_TOKEN` ekleyin. Token'ları hiçbir hücrede yazdırmayın.
"""),
code("""
from google.colab import drive, userdata
drive.mount('/content/drive', timeout_ms=600_000)   # izin penceresi için 10 dk bekler

import os, sys
REPO = '/content/lexi-tech'
if not os.path.exists(REPO):
    try:
        gh = userdata.get('GITHUB_TOKEN')
        url = f'https://{gh}@github.com/hediyesert/lexi-tech.git'
    except Exception:
        url = 'https://github.com/hediyesert/lexi-tech.git'
    os.system(f'git clone -q {url} {REPO}')
else:
    os.system(f'git -C {REPO} pull -q')
!pip install -q -r {REPO}/requirements-train.txt
# Colab'da hazır kurulu eski torchao (0.10) PEFT'in içe aktarılmasını bozar; projede kullanılmıyor.
!pip uninstall -y -q torchao
sys.path.insert(0, f'{REPO}/scripts')
"""),
code("""
# Ayar hücresi. Hafta 1 küçük denemesi için SMOKE = True.
SMOKE = False

import gc, json, math
from pathlib import Path
import torch
from final_lib import *
from common import read_jsonl, write_jsonl

cfg = final_config()
DRIVE = Path('/content/drive/MyDrive/bitirme')
DATA = DRIVE / 'data/final'                      # vizeden gelen altı dosya
ROOT = DRIVE / ('deneme' if SMOKE else '')        # deneme çıktıları asıl çıktılara karışmaz
EVAL, MODELS = ROOT / 'eval', ROOT / 'models'
# Veri sürümleri (config.yaml → final.cpt_data_version, final.sft_data_version). 1.0 sunulan modeldir;
# 1.1 adayları ayrı dosya ve klasörlere yazar, v1.0 çıktılarının üzerine yazmaz.
CPT_V, SFT_V = cfg['cpt_data_version'], cfg['sft_data_version']
CSUF = '' if CPT_V == '1.0' else f'_v{CPT_V}'      # CPT çıktıları ve S2
SUF = '' if SFT_V == '1.0' else f'_v{SFT_V}'       # SFT veri dosyaları
RSUF = (f'_cpt{CPT_V}' if CSUF else '') + SUF      # SFT çıktıları ve S3 (iki sürüme de bağlı)
S2_NAME, S3_NAME = 'S2' + CSUF, 'S3' + RSUF
S2_DIR = MODELS / f'domain_base_v{CPT_V}'
S3_DIR = MODELS / (f'domain_assistant{RSUF}' if RSUF else 'domain_assistant_v1.0')
DOMAIN_DIR = DATA / f'domain_v{CPT_V}' if CSUF else DATA            # alan corpus'u (train/validation/test)
CPT_DIR = (ROOT / 'data/final' if SMOKE else DATA) / (f'cpt_v{CPT_V}' if CSUF else '')
for p in (DATA, EVAL, MODELS, CPT_DIR):
    p.mkdir(parents=True, exist_ok=True)

# Drive'a yalnızca bitirme_drive_paketi.zip yüklendiyse altı dosyayı açar.
PAKET = DRIVE / 'bitirme_drive_paketi.zip'
if not (DATA / 'instruction_train.jsonl').exists() and PAKET.exists():
    import zipfile
    zipfile.ZipFile(PAKET).extractall(DATA)
missing = [f for f in ('train', 'validation', 'test', 'instruction_train', 'instruction_validation',
                       'instruction_test') if not (DATA / f'{f}.jsonl').exists()]
PAKET_SFT = DRIVE / f'bitirme_sft_paketi{SUF}.zip'      # v1.1 için: scripts/27_package_sft_data.py
if SUF and not (DATA / f'instruction_train{SUF}.jsonl').exists() and PAKET_SFT.exists():
    import zipfile
    zipfile.ZipFile(PAKET_SFT).extractall(DATA)
missing += [f'instruction_{k}{SUF}' for k in ('train', 'validation') if SUF
            and not (DATA / f'instruction_{k}{SUF}.jsonl').exists()]
PAKET_CPT = DRIVE / f'bitirme_cpt_paketi{CSUF}.zip'      # v1.1 için: scripts/31_package_cpt_data.py
if CSUF and not (DOMAIN_DIR / 'train.jsonl').exists() and PAKET_CPT.exists():
    import zipfile
    zipfile.ZipFile(PAKET_CPT).extractall(DATA)
missing += [f'domain_v{CPT_V}/{k}' for k in ('train', 'validation', 'test') if CSUF
            and not (DOMAIN_DIR / f'{k}.jsonl').exists()]
assert not missing, f'Drive bitirme/data/final/ içinde eksik: {missing}'

BASE = cfg['smoke_model'] if SMOKE else cfg['base_model']          # S0
INSTRUCT = 'Qwen/Qwen3-0.6B' if SMOKE else cfg['instruct_model']   # S1
SYSTEM_PROMPT = cfg['system_prompt']                               # dönem boyunca değişmez
RESULTS = EVAL / 'sonuclar.json'
N_DOCS, N_EXAMPLES, N_EVAL, MMLU_LIMIT = (50, 100, 10, 20) if SMOKE else (None, None, None, None)
BLOCK = cfg['perplexity']['block_tokens']

eval_rows = list(read_jsonl(f'{REPO}/eval/eval_v1.0.jsonl'))[:N_EVAL]
print('S0:', BASE, '| S1:', INSTRUCT, '| çıktı:', ROOT, '| soru:', len(eval_rows), '| CPT v' + CPT_V, '| SFT v' + SFT_V)
assert torch.cuda.is_available(), ('GPU yok: Çalışma zamanı → Çalışma zamanı türünü değiştir → T4 GPU, sonra Çalışma zamanı → Bağlantıyı kes ve çalışma zamanını sil, yeniden bağlanıp hücreleri baştan çalıştırın. T4 seçiliyken de görüyorsanız GPU kotası dolmuştur.'); print('GPU:', torch.cuda.get_device_name(0))
"""),
code("""
from transformers import AutoModelForCausalLM, AutoTokenizer

def load(path):
    tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForCausalLM.from_pretrained(path, dtype=torch.float16, device_map='cuda')
    return model, tok

def ppl_texts():
    domain = [r['text'] for r in read_jsonl(DATA / 'test.jsonl')][:cfg['perplexity']['max_docs']][:N_DOCS]
    general = [r['text'] for r in read_jsonl(EVAL / 'genel_test.jsonl')][:N_DOCS]
    return domain, general

def run_turkishmmlu(model_path, name):
    out = EVAL / f'turkishmmlu_{name}'
    rc = os.system(turkishmmlu_command(model_path, out, batch_size=4, limit=MMLU_LIMIT))
    assert rc == 0, f'lm_eval hata verdi (kod {rc}); çıktıyı okuyun'
    score = turkishmmlu_score(latest_lm_eval_results(out))
    update_results(RESULTS, **{f'{name}_turkishmmlu': round(score['score'], 2),
                               f'{name}_turkishmmlu_dersler': score['subjects']})
    return score
"""),
]

def write(name, title, cells):
    (OUT / name).write_text(json.dumps(nb([md(title)] + SETUP + cells), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

# ---------------- 01: Adım 2
write("01_hazir_modeller.ipynb", """
# Adım 2 – Hazır modelleri ölçün (S0 ve S1)
Eğitimden önce referans noktası: S0 için alan/genel perplexity ve TurkishMMLU, S1 için değerlendirme cevapları.
Değerlendirme seti (`eval/eval_v1.0.jsonl`) bu adımdan önce donmuş olmalı.
""", [
md("### 2.1 Genel Türkçe test metni (300 Vikipedi makalesi, hiçbir eğitimde kullanılmaz)"),
code("""
gt = EVAL / 'genel_test.jsonl'
if not gt.exists():
    rows = sample_general_test(cfg, gt)
print(sum(1 for _ in read_jsonl(gt)), 'makale')
"""),
md("### 2.2 S0 perplexity"),
code("""
model, tok = load(BASE)
domain, general = ppl_texts()
alan = perplexity(model, tok, domain, BLOCK)
genel = perplexity(model, tok, general, BLOCK)
update_results(RESULTS, S0_alan_ppl=round(alan['ppl'], 3), S0_genel_ppl=round(genel['ppl'], 3),
               S0_ppl_ayrinti={'alan': alan, 'genel': genel})
print(alan, genel)
del model; free_gpu()
"""),
md("### 2.3 S0 TurkishMMLU (5-shot, batch 4)"),
code("""
print(run_turkishmmlu(BASE, 'S0'))
"""),
md("### 2.4 S1 cevapları\nÖnce şablonu gözle kontrol edin: sistem mesajı, soru, `<|im_start|>assistant` ve boş `<think></think>`."),
code("""
model, tok = load(INSTRUCT)
print(build_prompt(tok, SYSTEM_PROMPT, eval_rows[0]['question']))
"""),
code("""
n = generate_answers(model, tok, eval_rows, EVAL / 'cevaplar_S1.jsonl', SYSTEM_PROMPT, 'S1',
                     max_new_tokens=cfg['generation']['max_new_tokens'])
answers = list(read_jsonl(EVAL / 'cevaplar_S1.jsonl'))
print(n, 'yeni cevap;', len(answers), '/', len(eval_rows), 'tamam')
print('<|im_end|> ile duran:', sum(a['stopped_at_im_end'] for a in answers), '/', len(answers))
for a in answers[:3]:
    print('---', a['id'], '\\n', a['answer'][:600])
"""),
md("### 2.5 S1 TurkishMMLU\nRehberin sonuç tablosunda S1 satırı da TurkishMMLU içerir; S0 ile aynı ayarlar."),
code("""
del model; free_gpu()
print(run_turkishmmlu(INSTRUCT, 'S1'))
"""),
md("**Bitti mi?** `sonuclar.json` içinde S0'ın üç sayısı ve S1'in TurkishMMLU puanı var; her soru için bir S1 cevabı var. Sonuçları `experiments.md`'ye yazın."),
])

# ---------------- 02: Adım 3-4
write("02_cpt.ipynb", """
# Adım 3–4 – CPT verisi ve CPT eğitimi
%90 alan + %10 genel Türkçe (replay). S0 üzerine LoRA r=32. Çıktı: `models/cpt_adapter`.
Corpus sürümü `config.yaml` → `final.cpt_data_version`: `1.0` sunulan model (~1,6M token), `1.1` ek kanunlarla
~20M token adayı (`data/final/domain_v1.1` → `cpt_run_v1.1`, `cpt_adapter_v1.1`; v1.0 klasörlerine dokunmaz,
T4'te tahminen 7 saat).
""", [
md("### 3. CPT verisi"),
code("""
tok = AutoTokenizer.from_pretrained(BASE)
summary_path = EVAL / f'cpt_veri_ozeti{CSUF}.json'
if not (CPT_DIR / 'cpt_train.jsonl').exists():
    summary = build_cpt_files(cfg, tok, DOMAIN_DIR, CPT_DIR, EVAL / 'genel_test.jsonl', max_docs=N_DOCS)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
summary = json.loads(summary_path.read_text())
print(json.dumps(summary, ensure_ascii=False, indent=2))
"""),
md("""
### 4. CPT eğitimi
Rehber ayarları aynen kullanılır. **Tek sapma:** rehberdeki `eval_steps=save_steps=200`, 20M token'lık bir corpus
için yazılmış. Bizim corpus'umuz yaklaşık 1,6M token (~100 adım) olduğu için 200'de hiç doğrulama ve checkpoint
olmaz. Aralık toplam adımın onda biri seçilir; bu sapma `experiments.md`'ye yazılmalı.
"""),
code("""
from datasets import load_dataset
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

train_ds = load_dataset('json', data_files=str(CPT_DIR / 'cpt_train.jsonl'), split='train').select_columns(['text'])
val_ds = load_dataset('json', data_files=str(CPT_DIR / 'cpt_validation.jsonl'), split='train').select_columns(['text'])

total_tokens = summary['domain_tokens'] + summary['general_tokens']
est_steps = math.ceil(total_tokens / 1024 / 16)
EVAL_STEPS = 200 if est_steps >= 2000 else max(5, est_steps // 10)
print('tahmini adım:', est_steps, '| eval/save aralığı:', EVAL_STEPS)

model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16)
args = SFTConfig(
    output_dir=str(MODELS / f'cpt_run{CSUF}'),
    dataset_text_field='text',
    max_length=1024, packing=True, packing_strategy='wrapped',
    per_device_train_batch_size=4, per_device_eval_batch_size=4, gradient_accumulation_steps=4,
    num_train_epochs=1, learning_rate=1e-4, lr_scheduler_type='cosine', warmup_steps=0.03,
    gradient_checkpointing=True, fp16=True, bf16=False,
    eval_strategy='steps', eval_steps=EVAL_STEPS, save_strategy='steps', save_steps=EVAL_STEPS,
    save_total_limit=2, logging_steps=5, report_to='tensorboard', seed=42,
)
lora = LoraConfig(r=32, lora_alpha=32, target_modules='all-linear', task_type='CAUSAL_LM')
trainer = SFTTrainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds,
                     processing_class=tok, peft_config=lora)
trainer.model.print_trainable_parameters()   # birkaç on milyon olmalı; 0 ise LoRA bağlanmamış
"""),
code("""
%load_ext tensorboard
%tensorboard --logdir {MODELS}/cpt_run{CSUF}
"""),
code("""
# Oturum koptuysa: ayar hücrelerini ve yukarıdaki hücreyi çalıştırıp RESUME = True yapın.
RESUME = False
import time; t0 = time.time()
trainer.train(resume_from_checkpoint=RESUME)
sure_dk = (time.time() - t0) / 60
trainer.save_model(str(MODELS / f'cpt_adapter{CSUF}'))
save_loss_curve(trainer.state.log_history, MODELS / f'cpt_loss{CSUF}.png', f'CPT loss (Qwen3-1.7B-Base, LoRA r=32, corpus v{CPT_V})')
last_eval = [h['eval_loss'] for h in trainer.state.log_history if 'eval_loss' in h]
info = {'sure_dakika_bu_oturum': round(sure_dk, 1), 'adim': trainer.state.global_step,
        'son_egitim_loss': [h['loss'] for h in trainer.state.log_history if 'loss' in h][-1],
        'son_dogrulama_loss': last_eval[-1] if last_eval else None, 'eval_steps': EVAL_STEPS,
        'cpt_veri_surumu': CPT_V, **summary}
(EVAL / f'cpt_egitim_ozeti{CSUF}.json').write_text(json.dumps(info, ensure_ascii=False, indent=2))
print(info)
"""),
md("**Bitti mi?** `models/cpt_adapter` kayıtlı, `models/cpt_loss.png` saklandı. Eğriyi rehberin 9. bölümündeki şekillerle karşılaştırın, süreyi/token sayılarını/son loss'ları `experiments.md`'ye yazın."),
])

# ---------------- 03: Adım 5
write("03_domain_base.ipynb", """
# Adım 5 – Domain Base v1.0 (S2): merge ve ölçüm
S0 + `cpt_adapter` → `models/domain_base_v1.0`. Perplexity ve TurkishMMLU, S0 ile aynı metin ve ayarlarla ölçülür.
`final.cpt_data_version: "1.1"` ile `cpt_adapter_v1.1` → `domain_base_v1.1`, sonuçlar `S2_v1.1_*` anahtarlarına yazılır.
Alan perplexity'si iki sürümde de aynı v1.0 test belgeleriyle ölçülür.
""", [
code("""
from peft import PeftModel
S2_PATH = S2_DIR
if not S2_PATH.exists():
    tok = AutoTokenizer.from_pretrained(BASE)
    base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16)
    merged = PeftModel.from_pretrained(base, str(MODELS / f'cpt_adapter{CSUF}')).merge_and_unload()
    merged.save_pretrained(S2_PATH); tok.save_pretrained(S2_PATH)
    del base, merged; free_gpu()
print(sorted(p.name for p in S2_PATH.iterdir()))
"""),
code("""
model, tok = load(str(S2_PATH))
domain, general = ppl_texts()
alan = perplexity(model, tok, domain, BLOCK)
genel = perplexity(model, tok, general, BLOCK)
update_results(RESULTS, **{f'{S2_NAME}_alan_ppl': round(alan['ppl'], 3), f'{S2_NAME}_genel_ppl': round(genel['ppl'], 3),
                            f'{S2_NAME}_ppl_ayrinti': {'alan': alan, 'genel': genel}})
r = json.loads(RESULTS.read_text())
print(f'alan PPL  S0 → {S2_NAME}:', r.get('S0_alan_ppl'), '→', r[f'{S2_NAME}_alan_ppl'])
print(f'genel PPL S0 → {S2_NAME}:', r.get('S0_genel_ppl'), '→', r[f'{S2_NAME}_genel_ppl'])
"""),
md("### Cümle tamamlama (sunum için örnek; kanıt perplexity'dir)"),
code("""
PROMPTS = [
    'İşveren, iş sözleşmesini bildirim süresine uymadan feshederse',
    'Kira bedelinin belirlenmesinde beş yıllık süre dolduktan sonra',
    'Ödeme emrine itiraz etmek isteyen borçlu',
    'Gözaltına alınan kişi, yakalama anından itibaren',
    'Tüketici, malın ayıplı olduğunu fark ettiğinde',
]
def complete(model, tok):
    out = []
    for p in PROMPTS:
        x = tok(p, return_tensors='pt').to(model.device)
        y = model.generate(**x, do_sample=False, max_new_tokens=60)
        out.append(tok.decode(y[0, x['input_ids'].shape[1]:], skip_special_tokens=True))
    return out
s2 = complete(model, tok); del model; free_gpu()
model, tok = load(BASE); s0 = complete(model, tok); del model; free_gpu()
rows = [{'girdi': p, 'S0': a, 'S2': b} for p, a, b in zip(PROMPTS, s0, s2)]
write_jsonl(EVAL / f'cumle_tamamlama{CSUF}.jsonl', rows)
for r in rows: print(f"\\n> {r['girdi']}\\nS0: {r['S0']}\\nS2: {r['S2']}")
"""),
code("""
print(run_turkishmmlu(str(S2_PATH), S2_NAME))
"""),
md("**Bitti mi?** `models/domain_base_v1.0` hazır, `sonuclar.json`'da S2'nin üç sayısı var. Alan PPL düşmediyse önce loss eğrisine, sonra merge edilmiş modeli ölçtüğünüze bakın."),
])

# ---------------- 04: Adım 6
write("04_sft.ipynb", """
# Adım 6 – SFT eğitimi
Başlangıç: `models/domain_base_v1.0` (S2). Veri: instruction train/validation, sistem + kullanıcı + asistan mesajları.
Veri sürümü `config.yaml` → `final.sft_data_version`: `1.0` sunulan model, `1.1` uydurma atıf düzeltmesi
(`instruction_*_v1.1.jsonl` → `sft_run_v1.1`, `sft_adapter_v1.1`; v1.0 klasörlerine dokunmaz).
""", [
code("""
from datasets import Dataset
S2_PATH = str(S2_DIR)   # CPT sürümüne göre domain_base_v1.0 veya v1.1

def to_messages(r):
    return {'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                         {'role': 'user', 'content': r['instruction']},
                         {'role': 'assistant', 'content': r['response']}]}

train_rows = list(read_jsonl(DATA / f'instruction_train{SUF}.jsonl'))[:N_EXAMPLES]
val_rows = list(read_jsonl(DATA / f'instruction_validation{SUF}.jsonl'))[:N_EXAMPLES]
train_ds = Dataset.from_list([to_messages(r) for r in train_rows])
val_ds = Dataset.from_list([to_messages(r) for r in val_rows])
print(len(train_ds), len(val_ds))
"""),
md("### Chat template kontrolü\nSıra: sistem, soru, `<|im_start|>assistant`, boş `<think></think>`, cevap, `<|im_end|>`.\n\n"
   "Base tokenizer'ı Qwen3 şablonunun eski bir sürümünü taşır; TRL 1.17.1 bunu tanımadığı için `assistant_only_loss` "
   "hata verir. Instruct modelin şablonu TRL'nin bildiği sürümdür ve düz metin mesajlarda aynı metni üretir "
   "(proje verisindeki 4000 örnekte karakter karakter aynı). Hücre aynılığı burada da doğrular, sonra şablonu değiştirir."),
code("""
tok = AutoTokenizer.from_pretrained(S2_PATH)
inst_tok = AutoTokenizer.from_pretrained(INSTRUCT)
if tok.chat_template != inst_tok.chat_template:
    check = [r['messages'] for r in train_ds] + [r['messages'] for r in val_ds]
    for msgs in check:
        for kw in ({}, {'enable_thinking': False}):
            assert tok.apply_chat_template(msgs, tokenize=False, **kw) == inst_tok.apply_chat_template(msgs, tokenize=False, **kw)
            assert (tok.apply_chat_template(msgs[:2], tokenize=False, add_generation_prompt=True, **kw)
                    == inst_tok.apply_chat_template(msgs[:2], tokenize=False, add_generation_prompt=True, **kw))
    tok.chat_template = inst_tok.chat_template
    print('Şablon instruct sürümüyle değiştirildi;', len(check), 'örnekte çıktı aynı.')
print(tok.apply_chat_template(train_ds[0]['messages'], tokenize=False))
"""),
code("""
from peft import LoraConfig
from trl import SFTConfig, SFTTrainer

SFT_EVAL_STEPS = 5 if SMOKE else 50   # küçük denemede 100 örnek ~14 adım eder
model = AutoModelForCausalLM.from_pretrained(S2_PATH, dtype=torch.float16)
args = SFTConfig(
    output_dir=str(MODELS / f'sft_run{RSUF}'),
    assistant_only_loss=True, eos_token='<|im_end|>', packing=False,
    max_length=1024, per_device_train_batch_size=4, per_device_eval_batch_size=4,
    gradient_accumulation_steps=4, num_train_epochs=2, learning_rate=1e-4,
    lr_scheduler_type='cosine', warmup_steps=0.03, gradient_checkpointing=True,
    fp16=True, bf16=False,
    eval_strategy='steps', eval_steps=SFT_EVAL_STEPS, save_strategy='steps', save_steps=SFT_EVAL_STEPS, save_total_limit=3,
    load_best_model_at_end=True, metric_for_best_model='eval_loss', greater_is_better=False,
    logging_steps=10, report_to='tensorboard', seed=42,
)
# Rehber 11. bölüm: base model <|im_end|>'i neredeyse hiç görmedi, satırı eğitilmemiş. LoRA bu satıra dokunmaz;
# yalnızca bu satır ayrıca eğitilir (yalnızca SFT'de). Qwen3'te numara 151645.
IM_END = tok.convert_tokens_to_ids('<|im_end|>')
print('<|im_end|> numarası:', IM_END)
lora = LoraConfig(r=16, lora_alpha=32, target_modules='all-linear', task_type='CAUSAL_LM',
                  trainable_token_indices=[IM_END])
trainer = SFTTrainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds,
                     processing_class=tok, peft_config=lora)
# Rehber 11. bölümdeki bilinen hata: TRL loss'u hesaplarken lm_head.bias okuyor; PEFT'in <|im_end|> satırı için
# lm_head'i saran katmanında (TrainableTokensWrapper) bu özellik yok. Sürümler değişmeden çözüm: Qwen3'ün lm_head'inde
# bias zaten yok (None), sarmalayıcıya da aynısı verilir. Ağırlık tarafı (lm_head.weight) PEFT'in eğitilen satırı
# içeren birleşik matrisi olduğu için hesap değişmez; yerelde iki yolun loss'u aynı çıktı (experiments.md 27).
head = trainer.model.get_output_embeddings()
if type(head).__name__ == 'TrainableTokensWrapper' and not hasattr(head, 'bias'):
    assert head.original_module.bias is None, 'lm_head bias taşıyor; bu çözüm geçerli değil'
    head.bias = None
    print('lm_head.bias = None verildi (rehber 11. bölüm, bilinen hata)')
trainer.model.print_trainable_parameters()
trainable, _ = trainer.model.get_nb_trainable_parameters()
assert any('trainable_tokens' in n and p.requires_grad for n, p in trainer.model.named_parameters()), \
    '<|im_end|> satırı eğitime girmedi (trainable_token_indices)'
if not SMOKE:
    # Rehber: 17.434.624 olmalı; 17.432.576 ise satır eğitime girmemiştir.
    assert trainable == 17_434_624, f'Eğitilecek parametre {trainable:,}; rehber 17.434.624 bekliyor'

# Yalnızca cevaplardan öğrenme gerçekten açık mı? (Şekil 4: bütün token'lar maskelenmişse loss düşmez)
# TRL assistant_masks'i labels'a katar: loss dışındaki token'lar -100 olur.
ex = trainer.train_dataset[0]
learned = [t for t, l in zip(ex['input_ids'], ex['labels']) if l != -100]
print('cevap token:', len(learned), '/', len(ex['input_ids']))
assert 0 < len(learned) < len(ex['input_ids'])
print(repr(tok.decode(learned)))   # yalnızca cevap görünmeli
assert tok.decode(learned).rstrip().endswith('<|im_end|>'), 'Model durmayı öğrenemez: <|im_end|> loss dışında'
"""),
code("""
%load_ext tensorboard
%tensorboard --logdir {MODELS}/sft_run{RSUF}
"""),
code("""
RESUME = False
import time; t0 = time.time()
trainer.train(resume_from_checkpoint=RESUME)
trainer.save_model(str(MODELS / f'sft_adapter{RSUF}'))
save_loss_curve(trainer.state.log_history, MODELS / f'sft_loss{RSUF}.png', f'SFT loss (Domain Base v{CPT_V}, LoRA r=16, veri v{SFT_V})')
info = {'sure_dakika_bu_oturum': round((time.time() - t0) / 60, 1), 'adim': trainer.state.global_step,
        'secilen_checkpoint': trainer.state.best_model_checkpoint, 'en_iyi_dogrulama_loss': trainer.state.best_metric,
        'ornek_train': len(train_ds), 'ornek_validation': len(val_ds), 'egitilen_parametre': trainable,
        'im_end_satiri_egitildi': True, 'sft_veri_surumu': SFT_V, 'cpt_veri_surumu': CPT_V}
(EVAL / f'sft_egitim_ozeti{RSUF}.json').write_text(json.dumps(info, ensure_ascii=False, indent=2))
print(info)
"""),
md("**Bitti mi?** `models/sft_adapter` (v1.1'de `sft_adapter_v1.1`) hazır, `models/sft_loss.png` saklandı, seçilen checkpoint `experiments.md`'ye yazıldı."),
])

# ---------------- 05: Adım 7
write("05_domain_assistant.ipynb", """
# Adım 7 – Domain Assistant v1.0 (S3)
`domain_base_v1.0` + `sft_adapter` → `models/domain_assistant_v1.0`. Cevaplar S1 ile **aynı** ayarlarla üretilir.
Son bölüm final sunumundaki canlı gösterim içindir (her zaman v1.0 modeli).
`final.sft_data_version: "1.1"` ile `domain_assistant_v1.1` kurulur, cevaplar `cevaplar_S3_v1.1.jsonl`'a yazılır.
""", [
code("""
from peft import PeftModel
S2_PATH, S3_PATH = S2_DIR, S3_DIR
if not S3_PATH.exists():
    tok = AutoTokenizer.from_pretrained(S2_PATH)
    tok.chat_template = AutoTokenizer.from_pretrained(INSTRUCT).chat_template   # SFT'de kullanılan şablon (04'e bakın)
    base = AutoModelForCausalLM.from_pretrained(S2_PATH, dtype=torch.float16)
    merged = PeftModel.from_pretrained(base, str(MODELS / f'sft_adapter{RSUF}')).merge_and_unload()
    im_end = tok.convert_tokens_to_ids('<|im_end|>')
    merged.generation_config.eos_token_id = im_end
    merged.save_pretrained(S3_PATH); tok.save_pretrained(S3_PATH)
    del base, merged; free_gpu()
"""),
md("### Merge kontrolü (rehber Adım 7)\nKaydedilen S3 diskten yeniden yüklenir ve S2 ile karşılaştırılır: gömme matrisinde yalnızca `<|im_end|>` satırı değişmiş olmalı, giriş gömmesi ile `lm_head` hâlâ aynı matris olmalı."),
code("""
tok = AutoTokenizer.from_pretrained(S3_PATH)
IM_END = tok.convert_tokens_to_ids('<|im_end|>')
s2 = AutoModelForCausalLM.from_pretrained(S2_PATH, dtype=torch.float16)
s3 = AutoModelForCausalLM.from_pretrained(S3_PATH, dtype=torch.float16)
e2, e3 = s2.get_input_embeddings().weight, s3.get_input_embeddings().weight
changed = (e2 != e3).any(dim=1).nonzero().flatten().tolist()
tied = s3.get_output_embeddings().weight.data_ptr() == e3.data_ptr()
merge_check = {'degisen_satirlar': changed, 'im_end': IM_END, 'tie_word_embeddings': s3.config.tie_word_embeddings,
               'lm_head_ayni_matris': tied, 'eos': s3.generation_config.eos_token_id}
print(merge_check)
assert changed == [IM_END], f'Beklenen yalnızca {IM_END}, değişen: {changed[:10]}'
assert s3.generation_config.eos_token_id == IM_END
if s2.config.tie_word_embeddings:
    assert tied, 'lm_head giriş gömmesinden ayrılmış'
update_results(RESULTS, **{f'{S3_NAME}_merge_kontrolu': merge_check})
del s2, s3, e2, e3; free_gpu()
model, tok = load(str(S3_PATH))
"""),
md("### Duman testi (3–5 soru)"),
code("""
smoke_path = EVAL / f'duman_testi_{S3_NAME}.jsonl'
smoke_path.unlink(missing_ok=True)
generate_answers(model, tok, eval_rows[:5], smoke_path, SYSTEM_PROMPT, S3_NAME)
for a in read_jsonl(smoke_path):
    print('---', a['id'], 'durdu:', a['stopped_at_im_end'], 'token:', a['new_tokens'], '\\n', a['answer'][:600])
"""),
md("### Durma sayımı (validation, değerlendirme seti değil)\nRehber: 50–100 validation sorusunda kaçının 512 token'a varmadan `<|im_end|>` ile durduğunu sayın."),
code("""
N_STOP = 10 if SMOKE else 100
val_q = [{'id': r['id'], 'question': r['instruction']}
         for r in read_jsonl(DATA / f'instruction_validation{SUF}.jsonl')][:N_STOP]
stop_path = EVAL / f'durma_sayimi_validation_{S3_NAME}.jsonl'
generate_answers(model, tok, val_q, stop_path, SYSTEM_PROMPT, S3_NAME, max_new_tokens=cfg['generation']['max_new_tokens'])
stops = list(read_jsonl(stop_path))
n_stop = sum(a['stopped_at_im_end'] for a in stops)
update_results(RESULTS, **{f'{S3_NAME}_validation_durma': {'soru': len(stops), 'im_end_ile_duran': n_stop,
               'ortalama_token': sum(a['new_tokens'] for a in stops) / len(stops)}})
print(f'{n_stop} / {len(stops)} cevap kendiliğinden durdu')
# Çoğu durmuyorsa: rehber 15. bölüm, "Loss eğrisi sağlıklı ama bütün cevaplar 512 token'da kesiliyor".
"""),
md("### Bütün değerlendirme soruları"),
code("""
n = generate_answers(model, tok, eval_rows, EVAL / f'cevaplar_{S3_NAME}.jsonl', SYSTEM_PROMPT, S3_NAME,
                     max_new_tokens=cfg['generation']['max_new_tokens'])
answers = list(read_jsonl(EVAL / f'cevaplar_{S3_NAME}.jsonl'))
print(n, 'yeni;', len(answers), '/', len(eval_rows), '| <|im_end|> ile duran:', sum(a['stopped_at_im_end'] for a in answers))
"""),
code("""
del model; free_gpu()
print(run_turkishmmlu(str(S3_PATH), S3_NAME))
"""),
md("### Canlı gösterim (sunum)\nSunumda yalnızca ilk üç kod hücresini (kurulum, ayar, `load`) çalıştırıp buraya geçin."),
code("""
S3_PATH = MODELS / 'domain_assistant_v1.0'   # önceki hücreler atlansa da çalışsın
model, tok = load(str(S3_PATH))
def sor(soru, max_new_tokens=512):
    x = tok(build_prompt(tok, SYSTEM_PROMPT, soru), return_tensors='pt', add_special_tokens=False).to(model.device)
    y = model.generate(**x, do_sample=False, max_new_tokens=max_new_tokens,
                       eos_token_id=tok.convert_tokens_to_ids('<|im_end|>'))
    return tok.decode(y[0, x['input_ids'].shape[1]:], skip_special_tokens=True).strip()

print(sor(eval_rows[0]['question']))
"""),
code("""
print(sor('Kiracıyım, ev sahibi depozitomu geri vermiyor. Ne yapabilirim?'))
"""),
md("### Canlı gösterim, GPU yoksa (CPU)\nGPU kotası dolduysa yalnızca **ilk kod hücresini** (kurulum ve Drive) çalıştırıp buraya geçin. Model float32 olarak CPU'ya yüklenir (~7 GB RAM); kısa bir cevap 1–3 dakika sürer. Sayısal ayrıntılar GPU (float16) cevabından biraz farklı çıkabilir."),
code("""
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from final_lib import build_prompt, final_config

S3_PATH = Path('/content/drive/MyDrive/bitirme/models/domain_assistant_v1.0')
SYSTEM_PROMPT = final_config()['system_prompt']
tok = AutoTokenizer.from_pretrained(S3_PATH)
model = AutoModelForCausalLM.from_pretrained(S3_PATH, dtype=torch.float32).eval()

def sor(soru, max_new_tokens=256):
    x = tok(build_prompt(tok, SYSTEM_PROMPT, soru), return_tensors='pt', add_special_tokens=False)
    with torch.inference_mode():
        y = model.generate(**x, do_sample=False, max_new_tokens=max_new_tokens,
                           eos_token_id=tok.convert_tokens_to_ids('<|im_end|>'))
    return tok.decode(y[0, x['input_ids'].shape[1]:], skip_special_tokens=True).strip()

print(sor('2918 sayılı Karayolları Trafik Kanunu madde 97 ne diyor?'))
"""),
md("**Bitti mi?** `models/domain_assistant_v1.0` hazır, `cevaplar_S3.jsonl` her soru için bir cevap içeriyor, `sonuclar.json`'da `S3_turkishmmlu` var. Ardından `eval/` dosyalarını depoya kopyalayıp `scripts/22_build_scoring_sheet.py` çalıştırın."),
])

# ---------------- 06: Hafta 7 yükleme
write("06_hf_yukleme.ipynb", """
# Hafta 7 – Hugging Face'e yükleme
Depolar **gizli** açılır. Kullanım hakları (`rights_status=pending_review`) netleşmeden herkese açık yapılmaz.
Colab *Secrets* bölümüne `HF_TOKEN` (write yetkili) ekleyin; token'ı yazdırmayın ve GitHub'a koymayın.
""", [
code("""
from huggingface_hub import HfApi
api = HfApi(token=userdata.get('HF_TOKEN'))
HF_OWNER = 'lexitech-tr'   # Hugging Face organizasyonu
UPLOADS = {
    f'{HF_OWNER}/lexitech-tr-domain-base-v1.0': (MODELS / 'domain_base_v1.0', f'{REPO}/model_cards/DOMAIN_BASE_CARD.md'),
    f'{HF_OWNER}/lexitech-tr-domain-assistant-v1.0': (MODELS / 'domain_assistant_v1.0', f'{REPO}/model_cards/DOMAIN_ASSISTANT_CARD.md'),
}
for repo_id, (folder, card) in UPLOADS.items():
    api.create_repo(repo_id, private=True, exist_ok=True)
    api.upload_folder(repo_id=repo_id, folder_path=str(folder))
    api.upload_file(repo_id=repo_id, path_or_fileobj=card, path_in_repo='README.md')
    print('yüklendi (gizli):', repo_id)
"""),
md("Danışmana erişim: Hugging Face'te depo → *Settings* üzerinden ya da organizasyona üye olarak ekleyin."),
])
print("ok")
