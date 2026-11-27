"""Final dönemi veri düzeni: rehberin istediği altı dosyayı data/final/ altına yazar.

Corpus kümeleri (train/validation/test.jsonl) vizeden hazırdır ve dokunulmaz.
Instruction kümeleri vizedeki ayrımla aynen kopyalanır; yeniden ve rastgele
ayrım yapılmaz. Sistem mesajı burada eklenmez, SFT not defteri config'teki
sabit mesajı ekler.
"""
import json
import sys
from collections import Counter

from common import path_of, read_jsonl, write_json, write_jsonl

KEEP = ("id", "task_type", "instruction", "response", "source_document",
        "source_articles", "generation_method", "split")


def main():
    final = path_of("data/final")
    summary = {"corpus": {}, "instruction": {}}

    for split in ("train", "validation", "test"):
        rows = list(read_jsonl(final / f"{split}.jsonl"))
        assert all(r.get("text") for r in rows), f"{split}.jsonl: boş text"
        summary["corpus"][split] = {"chunks": len(rows),
                                    "documents": len({r["document_id"] for r in rows})}

        source = final / "instruction_v1.0" / f"{split}.jsonl"
        examples = []
        for r in read_jsonl(source):
            assert r["split"] == split, r["id"]
            row = {k: r[k] for k in KEEP}
            row["messages"] = [
                {"role": "user", "content": r["instruction"]},
                {"role": "assistant", "content": r["response"]},
            ]
            examples.append(row)
        write_jsonl(final / f"instruction_{split}.jsonl", examples)
        summary["instruction"][split] = {
            "examples": len(examples),
            "task_types": dict(Counter(e["task_type"] for e in examples).most_common()),
        }

    write_json(path_of("reports/statistics/final_files_v1.0.json"), summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
