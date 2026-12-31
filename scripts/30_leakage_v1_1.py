"""Domain Corpus v1.1 ile değerlendirme seti arasında sızıntı kontrolü.

v1.0 corpus'u değerlendirme sorularının dayandığı 12 kanunu zaten içerir;
bu bilinçli bir tasarımdır. v1.1'de bakılan, YENİ eklenen chunk'lardır:
  1. Her soru ve referans cevap için yeni chunk'larla art arda
     `leakage_ngram_words` (8) kelimelik ortak dizi.
  2. Ret beklenen (bilgi_yetersizligi) soruların dayandığı 6 kanunun
     ("NNNN sayılı") yeni chunk'larda kaç kez anıldığı. Bunlar genelde
     atıftır, kanun metni değildir; yine de sayılır.
Çıktı: eval/leakage_report_v1.1.json. Karar kullanıcıya aittir; script
hiçbir chunk'ı kendisi silmez.
"""
import re
from collections import Counter, defaultdict

from common import load_config, path_of, read_jsonl, tr_lower, words, write_json

UNKNOWN_LAWS = ("6100", "6698", "5846", "2918", "634", "5275")


def ngrams(text, size):
    tokens = [tr_lower(w) for w in words(text)]
    return {" ".join(tokens[i:i + size]) for i in range(len(tokens) - size + 1)}


def main():
    config = load_config()
    size = config["final"]["eval"]["leakage_ngram_words"]
    eval_rows = list(read_jsonl(path_of("eval/eval_v1.0.jsonl")))
    new = [c for c in read_jsonl(path_of("data/final/domain_v1.1/train.jsonl"))
           if c.get("dataset_version", "").startswith("1.1")]

    wanted = defaultdict(set)
    for row in eval_rows:
        for field in ("question", "reference_answer"):
            for g in ngrams(row.get(field) or "", size):
                wanted[g].add((row["id"], field))

    hits = defaultdict(lambda: defaultdict(set))
    for chunk in new:
        for g in ngrams(chunk["text"], size):
            for eval_id, field in wanted.get(g, ()):
                hits[eval_id][field].add(chunk["chunk_id"])

    by_id = {r["id"]: r for r in eval_rows}
    flagged = []
    for eval_id, fields in sorted(hits.items()):
        row = by_id[eval_id]
        flagged.append({
            "id": eval_id,
            "task_type": row["task_type"],
            "question": row["question"],
            "fields": {f: sorted(ids)[:5] for f, ids in fields.items()},
            "chunks": len(set().union(*fields.values())),
        })

    mention = re.compile(r"\b(" + "|".join(UNKNOWN_LAWS) + r") sayılı")
    mentions = Counter(m.group(1) for c in new for m in mention.finditer(c["text"]))

    report = {
        "ngram_words": size,
        "eval_questions": len(eval_rows),
        "new_chunks": len(new),
        "questions_with_overlap": len(flagged),
        "overlap_by_task_type": dict(Counter(f["task_type"] for f in flagged)),
        "refusal_questions_with_overlap": [f for f in flagged if f["task_type"] == "bilgi_yetersizligi"],
        "unknown_law_mentions_in_new_chunks": dict(mentions),
        "flagged": flagged,
        "decision": "bekliyor (kullanıcı)",
    }
    write_json(path_of("eval/leakage_report_v1.1.json"), report)
    print({k: v for k, v in report.items() if k not in ("flagged", "refusal_questions_with_overlap")})
    print("ret sorusu çakışması:", len(report["refusal_questions_with_overlap"]))


if __name__ == "__main__":
    main()
