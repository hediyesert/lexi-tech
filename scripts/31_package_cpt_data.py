"""Domain Corpus v1.1 kümelerini Drive'a yüklenecek tek pakete koyar.

Çıktı: data/final/bitirme_cpt_paketi_v1.1.zip (+ .sha256). Paketi Drive'da `bitirme/` klasörüne yükleyin;
not defterleri `final.cpt_data_version: "1.1"` iken paketi `bitirme/data/final/domain_v1.1/` içine kendisi açar.
"""
import hashlib
import sys
import zipfile

from common import path_of

FILES = ("domain_v1.1/train.jsonl", "domain_v1.1/validation.jsonl", "domain_v1.1/test.jsonl")


def main():
    final = path_of("data/final")
    missing = [f for f in FILES if not (final / f).exists()]
    if missing:
        print("Eksik (önce scripts/29_build_domain_corpus_v1_1.py):", missing)
        return 1
    out = final / "bitirme_cpt_paketi_v1.1.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in FILES:
            z.write(final / f, f)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    (final / "bitirme_cpt_paketi_v1.1.sha256").write_text(f"{digest}  {out.name}\n")
    print(out, round(out.stat().st_size / 1e6, 1), "MB", digest[:12])
    return 0


if __name__ == "__main__":
    sys.exit(main())
