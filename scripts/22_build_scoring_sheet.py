"""Adım 8: S1 ve S3 cevaplarından kör puanlama tablosu.

Çıktı: eval/puanlama.csv (puanlayanlara) ve eval/anahtar.csv (puanlama bitene
kadar açılmaz). Puanları projeyi yapan kişi doldurur; bu script puan yazmaz.
"""
import sys

from common import path_of
from final_lib import build_scoring_sheet, final_config


def main():
    cfg = final_config()
    eval_dir = path_of("eval")
    n = build_scoring_sheet(
        eval_dir / f"eval_v{cfg['eval']['version']}.jsonl",
        {"S1": eval_dir / "cevaplar_S1.jsonl", "S3": eval_dir / "cevaplar_S3.jsonl"},
        eval_dir, cfg["seed"])
    print(f"{n} satır: eval/puanlama.csv ve eval/anahtar.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
