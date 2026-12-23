"""Elle yazılacak değerlendirme soruları için tablo: dışa ve içe aktarma.

  python scripts/qc_manual_questions.py export
      eval/elle_soru_yazim_v1.0.csv yazar (Google Sheets'e yüklenir).
  python scripts/qc_manual_questions.py import [dolu.csv]
      Doldurulan tabloyu eval/manual_questions_v1.0.jsonl dosyasına geri yazar.
  python scripts/qc_manual_questions.py import-own
      eval/kendi_sorularim_v1.0.csv (projeyi yapan kişinin kendi yazdığı sorular)
      eval/manual_questions_v1.0.jsonl dosyasına `elle_yazildi` olarak yazılır.
      Asistan taslakları eval/asistan_taslaklari_v1.0.jsonl dosyasına taşınır ve
      sete girmez. Soru metni olduğu gibi alınır; referans cevabı asistan taslak
      olarak yazar, satır ancak `referans_onay=onaylandi` ise (projeyi yapan kişi
      okuyup onayladıysa) alınır.

Bir satır yalnızca şu durumda `elle_yazildi` olur: `yeni_soru` dolu ve taslaktan
farklı, `yazan` projeyi yapan kişi (asistan değil). `yeni_referans` boşsa taslak referans kullanılır
ve yazan kişi onu kontrol etmiş sayılır (`reviewed_by`). Diğer satırlar
`asistan_taslagi` olarak kalır. Taslakta olmayan yeni sorular da ekleyebilir:
`id` boş bırakılır, `task_type` ve `yeni_soru`/`yeni_referans` doldurulur.
"""
import csv
import sys

from common import path_of, read_jsonl, write_jsonl

MANUAL = path_of("eval/manual_questions_v1.0.jsonl")
OWN = path_of("eval/kendi_sorularim_v1.0.csv")
DRAFTS = path_of("eval/asistan_taslaklari_v1.0.jsonl")
OWNER = "proje_sahibi"
SHEET = path_of("eval/elle_soru_yazim_v1.0.csv")
COLUMNS = ["id", "task_type", "subtype", "kaynak_maddeler", "taslak_soru", "taslak_referans",
           "yeni_soru", "yeni_referans", "yazan", "not"]


def export():
    rows = list(read_jsonl(MANUAL))
    with SHEET.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            draft = r["origin"] == "asistan_taslagi"
            w.writerow({
                "id": r["id"], "task_type": r["task_type"], "subtype": r.get("subtype") or "",
                "kaynak_maddeler": ";".join(r.get("source_articles", [])),
                "taslak_soru": r["question"] if draft else r.get("draft_question", ""),
                "taslak_referans": r["reference_answer"] if draft else r.get("draft_reference", ""),
                "yeni_soru": "" if draft else r["question"],
                "yeni_referans": "" if draft else r["reference_answer"],
                "yazan": "" if draft else r["written_by"],
                "not": r.get("review_note", ""),
            })
    print(f"{len(rows)} satır: {SHEET}")


def import_(path):
    existing = {r["id"]: r for r in read_jsonl(MANUAL)}
    with open(path, encoding="utf-8-sig", newline="") as f:
        sheet = list(csv.DictReader(f))
    out, problems, n_new = [], [], 0
    next_id = max(int(i[1:]) for i in existing) + 1
    for s in sheet:
        new_q, new_ref = s["yeni_soru"].strip(), s["yeni_referans"].strip()
        writer = s["yazan"].strip()
        base = existing.get(s["id"].strip())
        if base is None:
            if not new_q:
                continue
            if not (new_ref and writer and s["task_type"].strip()):
                problems.append(f"yeni satır '{new_q[:40]}': task_type, yeni_referans, yazan gerekli")
                continue
            base = {"id": f"M{next_id:03d}", "task_type": s["task_type"].strip(),
                    "subtype": s["subtype"].strip() or None, "source_articles": []}
            next_id += 1
        row = dict(base)
        row["review_note"] = s["not"].strip()
        if new_q:
            if not writer or writer.lower() == "asistan":
                problems.append(f"{row['id']}: yazan projeyi yapan kişi olmalı (asistan olamaz)")
                continue
            draft_q = s["taslak_soru"].strip()
            if draft_q and new_q == draft_q:
                problems.append(f"{row['id']}: yeni_soru taslakla aynı; yeniden yazılmadı")
                continue
            if draft_q:
                row["draft_question"] = draft_q
                row["draft_reference"] = s["taslak_referans"].strip()
            row.update(origin="elle_yazildi", question=new_q,
                       reference_answer=new_ref or s["taslak_referans"].strip(),
                       written_by=writer, reviewed_by=writer)
            n_new += 1
        out.append(row)
    if problems:
        print("\n".join(problems))
        return 1
    write_jsonl(MANUAL, out)
    print(f"{len(out)} soru yazıldı, {n_new} tanesi elle_yazildi. Şimdi: python scripts/21_build_eval_set.py")
    return 0


def import_own():
    from collections import Counter
    import importlib.util
    spec = importlib.util.spec_from_file_location("build", path_of("scripts/21_build_eval_set.py"))
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    TASK_TYPES = build.TASK_TYPES
    with OWN.open(encoding="utf-8-sig", newline="") as f:
        sheet = list(csv.DictReader(f))
    out, problems = [], []
    for s in sheet:
        no = s["no"].strip()
        if s["task_type"] not in TASK_TYPES:
            problems.append(f"{no}: task_type '{s['task_type']}' geçersiz")
        if s["referans_onay"].strip() != "onaylandi":
            problems.append(f"{no}: referans onaylanmadı")
        if not (s["soru"].strip() and s["referans_taslagi"].strip()):
            problems.append(f"{no}: soru veya referans boş")
        out.append({
            "id": f"K{int(no):03d}", "task_type": s["task_type"], "subtype": None,
            "origin": "elle_yazildi", "question": s["soru"], "reference_answer": s["referans_taslagi"].strip(),
            "source_articles": [], "written_by": OWNER, "reviewed_by": OWNER,
            "author_label": s["yazarin_turu"], "reference_drafted_by": "asistan",
            "reference_approved_by": OWNER, "reference_basis": s["dayanak"],
            "reference_source": s["referans_kaynagi"], "review_note": s["not"],
        })
    if problems:
        print("\n".join(problems))
        return 1
    drafts = [r for r in read_jsonl(MANUAL) if r["origin"] == "asistan_taslagi"]
    if drafts:
        write_jsonl(DRAFTS, drafts)
    write_jsonl(MANUAL, out)
    print(f"{len(out)} soru elle_yazildi olarak yazıldı: {dict(Counter(r['task_type'] for r in out))}")
    print(f"Asistan taslakları ({len(drafts)}) setin dışında: {DRAFTS.name}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["export"]:
        export()
    elif sys.argv[1:2] == ["import-own"]:
        sys.exit(import_own())
    elif sys.argv[1:2] == ["import"]:
        sys.exit(import_(sys.argv[2] if len(sys.argv) > 2 else SHEET))
    else:
        print(__doc__)
        sys.exit(2)
