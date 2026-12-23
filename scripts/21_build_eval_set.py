"""Adım 1: Evaluation Dataset v1.0 (eval/eval_v1.0.jsonl).

Kaynaklar:
  - data/final/instruction_test.jsonl: görev türü başına en fazla
    `max_from_test_per_task` soru, seed 42 ile seçilir.
  - eval/manual_questions_v1.0.jsonl: elle yazılan sorular. `origin`
    `elle_yazildi` (projeyi yapan kişi yazdı veya yeniden yazdı) ya da
    `asistan_taslagi` (asistan taslağı, insan incelemesi bekliyor) olur.
    v1.0'da bu dosya projeyi yapan kişinin kendi 68 sorusunu içerir
    (`qc_manual_questions.py import-own`); asistan taslakları setin dışındadır.

Sızıntı kontrolü (rehber Adım 1): her değerlendirme sorusu instruction
train ve validation sorularıyla karşılaştırılır.
  1. Küçük harf + baş/son boşluk silme sonrası birebir eşleşme.
  2. Art arda `leakage_ngram_words` (8) kelimelik ortak dizi.
Takılan sorular sete girmez, eval/leakage_report_v1.0.json dosyasında listelenir.
Projeyi yapan kişi takılan soruyu okuyup "farklı soru" kararı verirse
eval/leakage_decisions_v1.0.csv dosyasına `id,karar,karar_veren,gerekce`
satırı ekler (karar=farkli_soru). Birebir eşleşmeler bu kararla geri alınamaz.

Çıkış kodu: set üretilir; rehber koşulları sağlanmıyorsa 1 döner.
"""
import csv
import random
import sys
from collections import Counter, defaultdict

from common import load_config, path_of, read_jsonl, tr_lower, words, write_json, write_jsonl

TASK_TYPES = (
    "usul_sure", "kosul_unsur", "tanim_aciklama", "madde_bulma", "hukuki_sonuc",
    "karsilastirma", "bilgi_yetersizligi", "olay_uygulama", "yaptirim",
    "neden_sonuc", "alan_disi", "madde_aciklama",
)
ORIGINS = {"instruction_test", "elle_yazildi", "asistan_taslagi"}
MANUAL_FIELDS = {"id", "task_type", "origin", "question", "reference_answer",
                 "written_by", "reviewed_by"}


def normalize(text):
    return tr_lower(text).strip()


def ngrams(text, size):
    tokens = [tr_lower(w) for w in words(text)]
    return {" ".join(tokens[i:i + size]) for i in range(len(tokens) - size + 1)}


class LeakageIndex:
    def __init__(self, examples, size):
        self.size = size
        self.exact = {}
        self.grams = defaultdict(set)
        for e in examples:
            self.exact.setdefault(normalize(e["instruction"]), e["id"])
            for g in ngrams(e["instruction"], size):
                self.grams[g].add(e["id"])

    def check(self, question):
        hits = {}
        exact = self.exact.get(normalize(question))
        if exact:
            hits["exact"] = [exact]
        shared = defaultdict(list)
        for g in ngrams(question, self.size):
            for ex_id in self.grams.get(g, ()):
                shared[ex_id].append(g)
        if shared:
            hits["ngram"] = {k: v[:3] for k, v in sorted(shared.items())[:10]}
        return hits


def load_manual(path):
    if not path.exists():
        return []
    rows = list(read_jsonl(path))
    ids = Counter(r["id"] for r in rows)
    for r in rows:
        missing = MANUAL_FIELDS - r.keys()
        assert not missing, (r.get("id"), missing)
        assert ids[r["id"]] == 1, f"tekrarlı id {r['id']}"
        assert r["task_type"] in TASK_TYPES, (r["id"], r["task_type"])
        assert r["origin"] in ORIGINS - {"instruction_test"}, (r["id"], r["origin"])
        assert r["question"].strip() and r["reference_answer"].strip(), r["id"]
        if r["origin"] == "elle_yazildi":
            assert r["written_by"] not in (None, "", "asistan"), (
                f"{r['id']}: elle_yazildi için yazan projeyi yapan kişi olmalı")
    return rows


def load_decisions(path):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = {}
    for r in rows:
        assert r["karar"] == "farkli_soru", r
        assert r["karar_veren"].strip() and r["karar_veren"] != "asistan", r
        out[r["id"]] = {"karar_veren": r["karar_veren"], "gerekce": r["gerekce"]}
    return out


def main():
    cfg = load_config()["final"]
    ecfg = cfg["eval"]
    final = path_of("data/final")
    eval_dir = path_of("eval")

    train = list(read_jsonl(final / "instruction_train.jsonl"))
    validation = list(read_jsonl(final / "instruction_validation.jsonl"))
    test = list(read_jsonl(final / "instruction_test.jsonl"))
    index = LeakageIndex(train + validation, ecfg["leakage_ngram_words"])

    candidates = []
    rng = random.Random(load_config()["project"]["random_seed"])
    by_type = defaultdict(list)
    for e in test:
        by_type[e["task_type"]].append(e)
    for task in TASK_TYPES:
        pool = sorted(by_type[task], key=lambda e: e["id"])
        rng.shuffle(pool)
        for e in pool[:ecfg["max_from_test_per_task"]]:
            candidates.append({
                "id": f"EV_{e['id']}",
                "task_type": task,
                "origin": "instruction_test",
                "question": e["instruction"],
                "reference_answer": e["response"],
                "source_id": e["id"],
                "source_articles": e["source_articles"],
            })

    manual = load_manual(eval_dir / f"manual_questions_v{ecfg['version']}.jsonl")
    for m in manual:
        candidates.append({
            "id": f"EV_{m['id']}",
            "task_type": m["task_type"],
            "origin": m["origin"],
            "question": m["question"],
            "reference_answer": m["reference_answer"],
            "source_id": m["id"],
            "source_articles": m.get("source_articles", []),
            "subtype": m.get("subtype"),
            "written_by": m["written_by"],
            "reviewed_by": m["reviewed_by"],
            **{k: m[k] for k in ("reference_drafted_by", "reference_approved_by",
                                  "reference_basis", "reference_source") if k in m},
        })

    decisions = load_decisions(eval_dir / f"leakage_decisions_v{ecfg['version']}.csv")
    kept, flagged, restored = [], [], []
    for c in candidates:
        hits = index.check(c["question"])
        if hits and "exact" not in hits and c["id"] in decisions:
            restored.append({"id": c["id"], **decisions[c["id"]], "hits": hits})
        elif hits:
            flagged.append({"id": c["id"], "origin": c["origin"],
                            "question": c["question"], "hits": hits})
            continue
        kept.append(c)

    counts = Counter(c["task_type"] for c in kept)
    origins = Counter(c["origin"] for c in kept)
    checks = {
        "toplam_150_250": ecfg["min_total"] <= len(kept) <= ecfg["max_total"],
        "her_tur_en_az_15": all(counts[t] >= ecfg["min_per_task"] for t in TASK_TYPES),
        "elle_yazildi_en_az_50": origins["elle_yazildi"] >= ecfg["min_manual"],
        "asistan_taslagi_yok": origins["asistan_taslagi"] == 0,
        "sizinti_kalmadi": True,
    }
    write_jsonl(eval_dir / f"eval_v{ecfg['version']}.jsonl", kept)
    report = {
        "total": len(kept),
        "origins": dict(origins),
        "task_types": {t: counts[t] for t in TASK_TYPES},
        "checks": checks,
        "leakage": {
            "compared_against": ["instruction_train", "instruction_validation"],
            "ngram_words": ecfg["leakage_ngram_words"],
            "candidates": len(candidates),
            "flagged": len(flagged),
            "flagged_items": flagged,
            "restored_by_decision": restored,
        },
    }
    write_json(eval_dir / f"leakage_report_v{ecfg['version']}.json", report)

    print(f"Değerlendirme seti: {len(kept)} soru, kökenler {dict(origins)}")
    print(f"Sızıntıda takılan ve çıkarılan: {len(flagged)}")
    for t in TASK_TYPES:
        mark = "" if counts[t] >= ecfg["min_per_task"] else "  <-- 15 altı"
        print(f"  {t:20s} {counts[t]:3d}{mark}")
    for name, ok in checks.items():
        print(f"  [{'OK' if ok else 'EKSİK'}] {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
