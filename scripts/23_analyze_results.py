"""Adım 9: puanları anahtarla birleştirip sonuç tablolarını üretir.

Girdi: eval/puanlama_dolu.csv, eval/anahtar.csv, eval/sonuclar.json.
Çıktı: eval/analiz_v1.0.json, reports/final/sonuc_tablolari.md,
eval/hata_analizi.csv (S3 doğruluk <= 2; hata türü elle doldurulur).
Eksik puan varsa durur. `puanlayan=asistan` satırları yalnızca config.yaml
`final.scoring.model_based_approved` (danışman onayı) doluysa kabul edilir ve ayrı sayılır.
"""
import json
import sys

from common import path_of, write_json
from final_lib import error_sheet, final_config, load_scores, results_markdown, summarize


def main():
    cfg = final_config()
    eval_dir = path_of("eval")
    scoring = cfg.get("scoring", {})
    scores, problems = load_scores(eval_dir / "puanlama_dolu.csv", eval_dir / "anahtar.csv",
                                   allow_model_based=bool(scoring.get("model_based_approved")))
    if problems:
        print(f"{len(problems)} sorunlu satır, analiz yapılmadı:")
        print("\n".join(problems[:20]))
        return 1

    results_path = eval_dir / "sonuclar.json"
    results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else {}
    report = summarize(scores, results, seed=cfg["seed"])
    write_json(eval_dir / "analiz_v1.0.json", report)

    n_err = error_sheet(scores, eval_dir / f"eval_v{cfg['eval']['version']}.jsonl",
                        eval_dir / "cevaplar_S3.jsonl", eval_dir / "hata_analizi.csv")
    out = path_of("reports/final/sonuc_tablolari.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# Sonuç tabloları\n\n" + results_markdown(report), encoding="utf-8")
    print(results_markdown(report))
    print(f"Hata analizi için {n_err} S3 cevabı: eval/hata_analizi.csv (en az 30'u okunmalı)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
