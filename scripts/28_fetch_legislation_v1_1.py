"""v1.1 corpus için ek kanun PDF'lerini mevzuat.gov.tr'den indirir.

Girdi : reports/sources/legislation_candidates_v1.1.csv
        (yürürlükteki kanunlar; mevcut 12 kanun, ret eğitimindeki 6 kanun
        ve yalnızca değişiklik/onay kanunları çıkarılmış hâli)
        reports/sources/legislation_candidates_v1.1_ek.csv
        (tüzük, içtüzük, CB ve BK yönetmelikleri, KHK, CB kararnameleri;
        ret kanunlarına bağlı 3 belge çıkarılmış hâli)
Çıktı : data/raw/legislation_v1.1/<tertip>_<no>.pdf  (kanun; git dışı)
        data/raw/legislation_v1.1/<tur>_<tertip>_<no>.pdf  (diğer türler)
        reports/sources/legislation_inventory_v1.1.csv  (SHA-256 envanteri)

Siteyi yormamak için istekler arasında en az 1 saniye beklenir.
Yarıda kalırsa yeniden çalıştırılabilir: inen dosyalar atlanır.
"""
import csv
import hashlib
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = (ROOT / "reports/sources/legislation_candidates_v1.1.csv",
              ROOT / "reports/sources/legislation_candidates_v1.1_ek.csv")
OUT_DIR = ROOT / "data/raw/legislation_v1.1"
INVENTORY = ROOT / "reports/sources/legislation_inventory_v1.1.csv"
DELAY = 1.0
UA = "Mozilla/5.0 (academic research corpus builder)"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if not data.startswith(b"%PDF"):
        raise ValueError("PDF değil")
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.rename(dest)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = [row for path in CANDIDATES if path.exists()
            for row in csv.DictReader(open(path, encoding="utf-8"))]
    inventory, errors = [], []
    for i, row in enumerate(rows, 1):
        tur = row.get("mevzuat_tur", "1")
        stem = f"{row['tertip']}_{row['law_number']}" if tur == "1" else f"{tur}_{row['tertip']}_{row['law_number']}"
        dest = OUT_DIR / f"{stem}.pdf"
        if not dest.exists():
            for attempt in range(3):
                try:
                    fetch(row["url"], dest)
                    break
                except Exception as e:  # ağ hatası: bekle, tekrar dene
                    err = str(e)
                    time.sleep(DELAY * 5 * (attempt + 1))
            else:
                errors.append((row["law_number"], err))
            time.sleep(DELAY)
        if dest.exists():
            inventory.append({
                "law_number": row["law_number"],
                "tertip": row["tertip"],
                "mevzuat_tur": tur,
                "document_type": row.get("document_type", "kanun"),
                "title": row["title"],
                "source_url": row["url"],
                "file": str(dest.relative_to(ROOT)),
                "bytes": dest.stat().st_size,
                "sha256": sha256(dest),
                "retrieved": date.today().isoformat(),
            })
        if i % 50 == 0:
            print(f"{i}/{len(rows)} indirildi, hata {len(errors)}", flush=True)
    with open(INVENTORY, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(inventory[0]))
        w.writeheader()
        w.writerows(inventory)
    print(f"bitti: {len(inventory)} dosya, "
          f"{sum(r['bytes'] for r in inventory) / 1e6:.0f} MB, hata {len(errors)}")
    for no, e in errors:
        print("HATA", no, e)


if __name__ == "__main__":
    main()
