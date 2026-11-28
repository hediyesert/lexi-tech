"""Kullanım: python scripts/smoke_local.py ÇIKTI_KLASÖRÜ 01_hazir_modeller.ipynb ...
(torch + requirements-train.txt kurulu ayrı bir ortamda.)
Not defterlerini yerelde, küçük test modeliyle, CPU'da hücre hücre çalıştırır.
Drive/clone ve ayar hücreleri yerel karşılıklarıyla değiştirilir; diğer hücreler aynen çalışır,
yalnızca CPU için fp16 -> fp32 ve cuda -> cpu yamaları uygulanır."""
import json, sys, time, traceback
from pathlib import Path
REPO = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]); names = sys.argv[2:]
LOCAL = f'''
SMOKE = True
import gc, json, math, os, sys
sys.path.insert(0, "{REPO}/scripts")
from pathlib import Path
import torch
from final_lib import *
from common import read_jsonl, write_jsonl
cfg = final_config()
REPO = "{REPO}"
DATA = Path(REPO) / "data/final"
ROOT = Path("{OUT}")
EVAL, MODELS = ROOT / "eval", ROOT / "models"
CPT_DIR = ROOT / "data/final"
for p in (EVAL, MODELS, CPT_DIR): p.mkdir(parents=True, exist_ok=True)
BASE = INSTRUCT = "trl-internal-testing/tiny-Qwen3ForCausalLM"
SYSTEM_PROMPT = cfg["system_prompt"]
RESULTS = EVAL / "sonuclar.json"
N_DOCS, N_EXAMPLES, N_EVAL, MMLU_LIMIT = 50, 100, 10, 2
BLOCK = cfg["perplexity"]["block_tokens"]
eval_rows = list(read_jsonl(f"{{REPO}}/eval/eval_v1.0.jsonl"))[:N_EVAL]
import final_lib
_cmd = final_lib.turkishmmlu_command
turkishmmlu_command = lambda *a, **k: _cmd(*a, **k).replace("dtype=float16", "dtype=float32") + " --device cpu"
'''
PATCH = [("dtype=torch.float16", "dtype=torch.float32"), ("device_map='cuda'", "device_map='cpu'"),
         ("fp16=True, bf16=False", "fp16=False, bf16=False, use_cpu=True")]
for name in names:
    nb = json.load(open(REPO / 'notebooks' / name))
    codes = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
    cells = [LOCAL] + codes[2:]
    g = {}
    print(f'\n######## {name}: {len(cells)} hücre', flush=True)
    for i, src in enumerate(cells):
        lines = [l for l in src.splitlines() if not l.lstrip().startswith(('%', '!'))]
        src = '\n'.join(lines)
        for a, b in PATCH: src = src.replace(a, b)
        t = time.time()
        try:
            exec(compile(src, f'{name}[{i}]', 'exec'), g)
        except Exception:
            print(f'!!! {name} hücre {i} HATA'); traceback.print_exc(); sys.exit(1)
        print(f'--- hücre {i} tamam ({time.time()-t:.1f}s)', flush=True)
print('\nHEPSİ TAMAM')
