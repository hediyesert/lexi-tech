"""Final dönemi ortak fonksiyonları (Final Rehberi Adım 2-9).

Colab not defterleri bu modülü depodan içe aktarır. torch, transformers ve
datasets yalnızca ilgili fonksiyon çağrıldığında yüklenir; puanlama ve analiz
fonksiyonları GPU'suz yerel ortamda da çalışır.
"""
import csv
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

from common import load_config, read_jsonl, write_json, write_jsonl

# Rehber: bilgi yetersizliği kategorisi alan dışı soruları da kapsar.
REFUSAL_TASKS = {"bilgi_yetersizligi", "alan_disi"}
SCORE_COLUMNS = ["dogruluk", "kapsam", "uydurma", "dogru_ret", "puanlayan", "not"]
SYSTEMS = ("S0", "S1", "S2", "S3")


def final_config():
    cfg = load_config()
    out = dict(cfg["final"])
    out["seed"] = cfg["project"]["random_seed"]
    return out


# --------------------------------------------------------------------------
# sonuclar.json
# --------------------------------------------------------------------------

def update_results(path, **values):
    """eval/sonuclar.json içine değer ekler; var olan anahtarları ezmeden günceller."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data.update(values)
    write_json(path, data)
    return data


# --------------------------------------------------------------------------
# Adım 2 ve 3: genel Türkçe metin (Vikipedi)
# --------------------------------------------------------------------------

def wikipedia_stream(cfg):
    from datasets import load_dataset

    g = cfg["general_text"]
    stream = load_dataset(g["dataset"], g["subset"], split="train", streaming=True)
    stream = stream.shuffle(seed=cfg["seed"], buffer_size=g["shuffle_buffer"])
    for article in stream:
        if len(article["text"]) >= g["min_chars"]:
            yield article


def sample_general_test(cfg, out_path):
    """Adım 2: eğitimde hiç kullanılmayacak 300 Vikipedi makalesi."""
    rows = []
    for article in wikipedia_stream(cfg):
        rows.append({"id": article["id"], "title": article["title"], "text": article["text"]})
        if len(rows) >= cfg["general_text"]["test_articles"]:
            break
    write_jsonl(out_path, rows)
    return rows


def build_cpt_files(cfg, tokenizer, final_dir, out_dir, general_test_path, max_docs=None):
    """Adım 3: %90 alan + %10 genel Türkçe karışık CPT eğitim dosyası.

    final_dir vizedeki corpus kümelerini, out_dir cpt_train/cpt_validation
    çıktısını tutar (tam çalışmada ikisi aynı klasördür).
    """
    final_dir, out_dir = Path(final_dir), Path(out_dir)
    rng = random.Random(cfg["seed"])
    count = lambda text: len(tokenizer(text, add_special_tokens=False)["input_ids"])  # noqa: E731

    domain = [r["text"] for r in read_jsonl(final_dir / "train.jsonl")]
    domain = domain[:max_docs] if max_docs else domain
    rng.shuffle(domain)
    selected, domain_tokens = [], 0
    for text in domain:
        n = count(text)
        if domain_tokens + n > cfg["cpt"]["max_domain_tokens"]:
            break
        selected.append(text)
        domain_tokens += n

    target = math.ceil(domain_tokens / 9)  # 9 birim alana 1 birim genel = %10
    excluded = {r["id"] for r in read_jsonl(general_test_path)}
    general, general_tokens = [], 0
    for article in wikipedia_stream(cfg):
        if article["id"] in excluded:
            continue
        general.append(article["text"])
        general_tokens += count(article["text"])
        if general_tokens >= target:
            break

    mixed = [{"text": t, "source": "domain"} for t in selected]
    mixed += [{"text": t, "source": "wikipedia_tr"} for t in general]
    rng.shuffle(mixed)
    write_jsonl(out_dir / "cpt_train.jsonl", mixed)

    validation = [{"text": r["text"], "source": "domain"}
                  for r in read_jsonl(final_dir / "validation.jsonl")]
    validation = validation[:cfg["cpt"]["validation_docs"]]
    write_jsonl(out_dir / "cpt_validation.jsonl", validation)

    summary = {
        "domain_docs": len(selected), "domain_docs_available": len(domain),
        "domain_tokens": domain_tokens,
        "general_docs": len(general), "general_tokens": general_tokens,
        "general_share": round(general_tokens / (domain_tokens + general_tokens), 4),
        "validation_docs": len(validation),
        "tokenizer": tokenizer.name_or_path,
    }
    return summary


# --------------------------------------------------------------------------
# Adım 2 ve 5: perplexity
# --------------------------------------------------------------------------

def perplexity(model, tokenizer, texts, block_tokens=1024):
    """Dokümanları block_tokens'lık parçalara böler, parça loss'larının ortalamasından PPL."""
    import torch

    model.eval()
    losses = []
    for text in texts:
        ids = tokenizer(text, add_special_tokens=False)["input_ids"]
        for start in range(0, len(ids), block_tokens):
            block = ids[start:start + block_tokens]
            if len(block) < 2:
                continue
            x = torch.tensor([block], device=model.device)
            with torch.no_grad():
                losses.append(model(input_ids=x, labels=x).loss.float().item())
    mean_loss = sum(losses) / len(losses)
    return {"ppl": math.exp(mean_loss), "mean_loss": mean_loss, "blocks": len(losses)}


# --------------------------------------------------------------------------
# Adım 2 ve 7: cevap üretimi (S1 ve S3 aynı ayarlarla)
# --------------------------------------------------------------------------

def build_prompt(tokenizer, system_prompt, question):
    messages = [{"role": "system", "content": system_prompt},
                {"role": "user", "content": question}]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)


def generate_answers(model, tokenizer, eval_rows, out_path, system_prompt,
                     system_name, max_new_tokens=512, batch_size=8):
    """Her cevabı üretildiği anda yazar; dosyada olan soruları atlar (kaldığı yerden devam)."""
    import torch

    out_path = Path(out_path)
    done = {r["id"] for r in read_jsonl(out_path)} if out_path.exists() else set()
    todo = [r for r in eval_rows if r["id"] not in done]
    im_end = tokenizer.convert_tokens_to_ids("<|im_end|>")
    tokenizer.padding_side = "left"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model.eval()
    with out_path.open("a", encoding="utf-8") as f:
        for i in range(0, len(todo), batch_size):
            batch = todo[i:i + batch_size]
            prompts = [build_prompt(tokenizer, system_prompt, r["question"]) for r in batch]
            enc = tokenizer(prompts, return_tensors="pt", padding=True,
                            add_special_tokens=False).to(model.device)
            with torch.no_grad():
                out = model.generate(**enc, do_sample=False, max_new_tokens=max_new_tokens,
                                     eos_token_id=im_end, pad_token_id=tokenizer.pad_token_id)
            for row, seq in zip(batch, out[:, enc["input_ids"].shape[1]:]):
                seq = seq.tolist()
                stopped = im_end in seq
                if stopped:
                    seq = seq[:seq.index(im_end)]
                answer = tokenizer.decode(seq, skip_special_tokens=True).strip()
                f.write(json.dumps({
                    "id": row["id"], "system": system_name, "answer": answer,
                    "new_tokens": len(seq), "stopped_at_im_end": stopped,
                }, ensure_ascii=False) + "\n")
                f.flush()
    return len(todo)


# --------------------------------------------------------------------------
# Adım 2, 5, 7: TurkishMMLU
# --------------------------------------------------------------------------

def turkishmmlu_command(model_path, output_path, batch_size=4, limit=None):
    """Bütün sistemler için aynı ayar: 5-shot, fp16, batch <= 4."""
    return (
        f"{sys.executable} -m lm_eval --model hf "
        f"--model_args pretrained={model_path},dtype=float16 "
        "--tasks turkishmmlu --num_fewshot 5 "
        f"--batch_size {batch_size} --output_path {output_path}"
        + (f" --limit {limit}" if limit else "")
    )


def latest_lm_eval_results(output_path):
    files = sorted(Path(output_path).rglob("results_*.json"), key=lambda p: p.stat().st_mtime)
    assert files, f"{output_path} altında lm_eval sonucu yok"
    return files[-1]


def turkishmmlu_score(results_json):
    """Dokuz dersin acc değerlerinin yüzde olarak ortalaması."""
    data = json.loads(Path(results_json).read_text(encoding="utf-8"))
    subjects = {k: v["acc,none"] for k, v in data["results"].items()
                if k.startswith("turkishmmlu_") and "acc,none" in v}
    assert len(subjects) == 9, f"9 ders bekleniyordu, {len(subjects)} bulundu: {sorted(subjects)}"
    return {"score": 100 * sum(subjects.values()) / len(subjects),
            "subjects": {k: round(100 * v, 2) for k, v in sorted(subjects.items())}}


# --------------------------------------------------------------------------
# Eğitim yardımcıları
# --------------------------------------------------------------------------

def free_gpu():
    """Çağıran önce `del model` yapmalı; bu yalnızca belleği geri toplar."""
    import gc

    import torch

    gc.collect()
    torch.cuda.empty_cache()


def save_loss_curve(log_history, png_path, title):
    """Eğitim (mavi) ve doğrulama (turuncu) loss eğrisi + ham log JSON."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    train = [(h["step"], h["loss"]) for h in log_history if "loss" in h]
    val = [(h["step"], h["eval_loss"]) for h in log_history if "eval_loss" in h]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    if train:
        ax.plot(*zip(*train), color="tab:blue", label="eğitim loss")
    if val:
        ax.plot(*zip(*val), color="tab:orange", marker="o", label="doğrulama loss")
    ax.set_xlabel("adım")
    ax.set_ylabel("loss")
    ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    png_path = Path(png_path)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=150)
    plt.close(fig)
    write_json(png_path.with_suffix(".json"), log_history)


# --------------------------------------------------------------------------
# Adım 8: kör puanlama tablosu
# --------------------------------------------------------------------------

def build_scoring_sheet(eval_path, answer_paths, out_dir, seed):
    """S1 ve S3 cevaplarını karıştırıp kodlar; puanlama.csv ve anahtar.csv yazar."""
    out_dir = Path(out_dir)
    questions = {r["id"]: r for r in read_jsonl(eval_path)}
    rows = []
    for system, path in answer_paths.items():
        answers = {r["id"]: r for r in read_jsonl(path)}
        missing = set(questions) - set(answers)
        assert not missing, f"{system}: {len(missing)} soru cevapsız, örn. {sorted(missing)[:3]}"
        for qid, q in questions.items():
            rows.append({"eval_id": qid, "sistem": system, "q": q, "a": answers[qid]["answer"]})

    random.Random(seed).shuffle(rows)
    sheet = out_dir / "puanlama.csv"
    key = out_dir / "anahtar.csv"
    with sheet.open("w", encoding="utf-8", newline="") as fs, \
         key.open("w", encoding="utf-8", newline="") as fk:
        ws = csv.writer(fs)
        wk = csv.writer(fk)
        ws.writerow(["kod", "gorev_turu", "ret_sorusu", "soru", "referans_cevap",
                     "model_cevabi", *SCORE_COLUMNS])
        wk.writerow(["kod", "eval_id", "sistem"])
        for n, r in enumerate(rows, 1):
            code = f"C{n:04d}"
            q = r["q"]
            refusal = "evet" if q["task_type"] in REFUSAL_TASKS else "hayir"
            ws.writerow([code, q["task_type"], refusal, q["question"], q["reference_answer"],
                         r["a"], *[""] * len(SCORE_COLUMNS)])
            wk.writerow([code, r["eval_id"], r["sistem"]])
    return len(rows)


# --------------------------------------------------------------------------
# Adım 9: sonuçlar
# --------------------------------------------------------------------------

def _read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _yes(value):
    return value.strip().lower() in {"evet", "e", "yes", "1", "true"}


def load_scores(filled_path, key_path, allow_model_based=False):
    """allow_model_based: danışman onayıyla `puanlayan=asistan` satırları kabul edilir ve ayrı sayılır."""
    key = {r["kod"]: r for r in _read_csv(key_path)}
    scores, problems = [], []
    for r in _read_csv(filled_path):
        k = key[r["kod"]]
        refusal = r["ret_sorusu"] == "evet"
        row = {"kod": r["kod"], "eval_id": k["eval_id"], "sistem": k["sistem"],
               "task_type": r["gorev_turu"], "refusal": refusal, "puanlayan": r["puanlayan"].strip()}
        try:
            row["dogruluk"] = int(r["dogruluk"])
            row["kapsam"] = int(r["kapsam"])
            assert 1 <= row["dogruluk"] <= 5 and 1 <= row["kapsam"] <= 5
        except (ValueError, AssertionError):
            problems.append(f"{r['kod']}: dogruluk/kapsam 1-5 olmalı")
            continue
        row["uydurma"] = _yes(r["uydurma"])
        if refusal:
            if not r["dogru_ret"].strip():
                problems.append(f"{r['kod']}: ret sorusunda dogru_ret boş")
            row["dogru_ret"] = _yes(r["dogru_ret"])
        if not row["puanlayan"] or (row["puanlayan"].lower() == "asistan" and not allow_model_based):
            problems.append(f"{r['kod']}: puanlayan projeyi yapan kişi olmalı (asistan olamaz)")
        scores.append(row)
    return scores, problems


def bootstrap_ci(diffs, n_resamples=1000, seed=42):
    """Rehberdeki yöntem: geri koyarak çekim, 1000 ortalama, en küçük/büyük 25 atılır."""
    import numpy as np

    rng = np.random.default_rng(seed)
    diffs = np.asarray(diffs, dtype=float)
    means = np.sort([rng.choice(diffs, size=len(diffs), replace=True).mean()
                     for _ in range(n_resamples)])
    cut = int(round(n_resamples * 0.025))
    low, high = float(means[cut]), float(means[n_resamples - cut - 1])
    if low > 0:
        verdict = "S3 daha iyi"
    elif high < 0:
        verdict = "S1 daha iyi"
    else:
        verdict = "anlamlı fark bulunamadı"
    return {"mean_diff": float(diffs.mean()), "ci95": [low, high], "n": int(len(diffs)),
            "resamples": n_resamples, "verdict": verdict}


def summarize(scores, results, seed=42):
    by_system = defaultdict(list)
    for s in scores:
        by_system[s["sistem"]].append(s)

    summary = {}
    for system in SYSTEMS:
        row = {
            "alan_ppl": results.get(f"{system}_alan_ppl"),
            "genel_ppl": results.get(f"{system}_genel_ppl"),
            "turkishmmlu": results.get(f"{system}_turkishmmlu"),
        }
        rows = by_system.get(system, [])
        normal = [s for s in rows if not s["refusal"]]
        refusal = [s for s in rows if s["refusal"]]
        if normal:
            row["dogruluk"] = sum(s["dogruluk"] for s in normal) / len(normal)
            row["kapsam"] = sum(s["kapsam"] for s in normal) / len(normal)
            row["uydurma_orani"] = sum(s["uydurma"] for s in normal) / len(normal)
            row["n_normal"] = len(normal)
        if refusal:
            row["dogru_ret_orani"] = sum(s["dogru_ret"] for s in refusal) / len(refusal)
            row["n_ret"] = len(refusal)
        summary[system] = row

    per_task = defaultdict(lambda: defaultdict(list))
    for s in scores:
        per_task[s["task_type"]][s["sistem"]].append(s["dogruluk"])
    task_table = {t: {sys_: sum(v) / len(v) for sys_, v in d.items()} | {"n": len(d.get("S3", []))}
                  for t, d in sorted(per_task.items())}

    paired = defaultdict(dict)
    for s in scores:
        if not s["refusal"]:
            paired[s["eval_id"]][s["sistem"]] = s["dogruluk"]
    diffs = [d["S3"] - d["S1"] for d in paired.values() if "S1" in d and "S3" in d]
    significance = bootstrap_ci(diffs, seed=seed) if diffs else None

    raters = defaultdict(lambda: defaultdict(int))
    for s in scores:
        raters[s["sistem"]]["model_tabanli" if s["puanlayan"].lower() == "asistan" else "insan"] += 1

    return {"summary": summary, "per_task": task_table, "bootstrap_dogruluk_S3_eksi_S1": significance,
            "puanlayan_dagilimi": {k: dict(v) for k, v in sorted(raters.items())}}


def error_sheet(scores, eval_path, answers_path, out_path, max_score=2):
    """S3'ün dogruluk<=2 cevapları; hata_turu ve muhtemel_neden elle doldurulur."""
    questions = {r["id"]: r for r in read_jsonl(eval_path)}
    answers = {r["id"]: r["answer"] for r in read_jsonl(answers_path)}
    rows = [s for s in scores if s["sistem"] == "S3" and s["dogruluk"] <= max_score]
    with Path(out_path).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["eval_id", "gorev_turu", "dogruluk", "soru", "referans_cevap",
                    "model_cevabi", "hata_turu", "muhtemel_neden", "inceleyen"])
        for s in sorted(rows, key=lambda s: s["eval_id"]):
            q = questions[s["eval_id"]]
            w.writerow([s["eval_id"], s["task_type"], s["dogruluk"], q["question"],
                        q["reference_answer"], answers[s["eval_id"]], "", "", ""])
    return len(rows)


def results_markdown(report):
    fmt = lambda v, p=2: "–" if v is None else (f"{v:.{p}f}" if isinstance(v, float) else str(v))  # noqa: E731
    pct = lambda v: "–" if v is None else f"%{100 * v:.0f}"  # noqa: E731
    names = {"S0": "S0 Hazır base", "S1": "S1 Hazır instruct",
             "S2": "S2 Domain Base", "S3": "S3 Domain Assistant"}
    lines = ["| Sistem | Alan PPL | Genel PPL | TurkishMMLU | Doğruluk (1–5) | Kapsam (1–5) | Uydurma | Doğru ret |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for s in SYSTEMS:
        r = report["summary"][s]
        lines.append(f"| {names[s]} | {fmt(r['alan_ppl'])} | {fmt(r['genel_ppl'])} | "
                     f"{fmt(r['turkishmmlu'], 1)} | {fmt(r.get('dogruluk'))} | {fmt(r.get('kapsam'))} | "
                     f"{pct(r.get('uydurma_orani'))} | {pct(r.get('dogru_ret_orani'))} |")
    lines += ["", "| Görev türü | S1 doğruluk | S3 doğruluk | Soru |", "|---|---:|---:|---:|"]
    for t, d in report["per_task"].items():
        lines.append(f"| {t} | {fmt(d.get('S1'))} | {fmt(d.get('S3'))} | {d['n']} |")
    b = report["bootstrap_dogruluk_S3_eksi_S1"]
    if b:
        lines += ["", f"Bootstrap (S3 − S1 doğruluk, {b['n']} soru, {b['resamples']} tekrar): "
                      f"ortalama fark {b['mean_diff']:+.2f}, %95 aralık [{b['ci95'][0]:+.2f}, "
                      f"{b['ci95'][1]:+.2f}] → {b['verdict']}."]
    raters = report.get("puanlayan_dagilimi") or {}
    if any(v.get("model_tabanli") for v in raters.values()):
        parts = ", ".join(f"{s}: {v.get('insan', 0)} insan + {v.get('model_tabanli', 0)} model tabanlı"
                          for s, v in raters.items())
        lines += ["", f"Puanlayan dağılımı ({parts}). Model tabanlı puanlar danışman onayıyla "
                      "`puanlayan=asistan` etiketiyle girildi; ayrıntı EVAL_CARD.md."]
    return "\n".join(lines) + "\n"
