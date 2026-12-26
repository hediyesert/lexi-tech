"""Adım 8: tek kişilik kalibrasyon, iki tur arasındaki uyum.

Girdi: eval/kalibrasyon_tur1.csv (ilk 20 satırın donmuş 1. tur puanları) ve
eval/kalibrasyon_tur2.csv (aynı satırlar, birkaç gün sonra, 1. turu görmeden;
`24_scoring_app.py --tur2` ile girilir).
Çıktı: eval/kalibrasyon_uyumu.json ve ekrana bir tablo. Puan üretmez, yalnızca karşılaştırır.
"""
import csv
import sys

from common import path_of, write_json

CRITERIA = ["dogruluk", "kapsam", "uydurma", "dogru_ret"]


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["kod"]: r for r in csv.DictReader(f)}


def main():
    eval_dir = path_of("eval")
    t1, t2 = read(eval_dir / "kalibrasyon_tur1.csv"), read(eval_dir / "kalibrasyon_tur2.csv")
    missing = [k for k in t1 if not (t2.get(k, {}).get("dogruluk") and t2[k].get("kapsam") and t2[k].get("uydurma"))]
    if missing:
        print(f"2. turda eksik satır var ({len(missing)}): {', '.join(missing)}")
        return 1
    report = {"satir": len(t1), "olcutler": {}}
    for c in CRITERIA:
        pairs = [(t1[k][c].strip().lower(), t2[k][c].strip().lower()) for k in t1 if t1[k][c].strip()]
        if not pairs:
            continue
        item = {"n": len(pairs), "birebir_uyum": sum(a == b for a, b in pairs) / len(pairs)}
        if c in ("dogruluk", "kapsam"):
            diffs = [abs(int(a) - int(b)) for a, b in pairs]
            item["en_fazla_1_fark"] = sum(d <= 1 for d in diffs) / len(diffs)
            item["ortalama_mutlak_fark"] = sum(diffs) / len(diffs)
        report["olcutler"][c] = item
    report["farkli_satirlar"] = {k: {c: [t1[k][c], t2[k][c]] for c in CRITERIA if t1[k][c] != t2[k][c]}
                                 for k in t1 if any(t1[k][c] != t2[k][c] for c in CRITERIA)}
    write_json(eval_dir / "kalibrasyon_uyumu.json", report)
    print("| Ölçüt | n | Birebir uyum | ≤1 fark | Ort. mutlak fark |\n|---|---|---|---|---|")
    for c, m in report["olcutler"].items():
        extra = (f"%{100 * m['en_fazla_1_fark']:.0f} | {m['ortalama_mutlak_fark']:.2f}"
                 if "en_fazla_1_fark" in m else "– | –")
        print(f"| {c} | {m['n']} | %{100 * m['birebir_uyum']:.0f} | {extra} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
