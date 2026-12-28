"""Instruction Dataset v1.1 adayı: v1.0'daki SFT verisinin uydurma atıf eğilimini azaltır.

Neden: v1.0 train cevaplarının %57'si soruda geçmeyen bir madde numarasını kendisi ekliyor.
Değerlendirme sorularının maddeleri ise SFT'de hiç geçmiyor (sızıntı önlemi), bu yüzden model
test sorularında her madde numarasını hafızadan tahmin ediyor ve çoğu yanlış çıkıyor.

Ne yapar (yalnızca train ve validation; test kümesine ve değerlendirme setine dokunmaz):
1. Kaynak veri setinden gelen soru-cevaplarda, soruda geçmeyen madde atıflarını cevaptan çıkarır:
   parantez içindeki atıflar silinir, "X m. N'e göre," gibi cümle başları "Kanuna göre," olur.
   Güvenle temizlenemeyen cevaplı örnekler setten çıkarılır.
2. Soru doğrudan madde numarasını soruyorsa, temizlenen cevabın sonuna sabit bir not eklenir
   (madde numarasını doğrulayamadığını söyler). Not metni asistan tarafından yazılmıştır ve
   her örnekte `v1_1_not_yazan="asistan"` olarak işaretlenir.
3. "Evet" ile başlayan cevap sayısını "Hayır" ile başlayanlara eşitler (en düşük kanıt skorlu
   "Evet" örnekleri çıkarılır).
Kural tabanlı ve elle yazılmış şablon örneklerine dokunulmaz. Onay alanları değişmez.
"""
import importlib
import json
import re
import sys
from collections import Counter

from common import path_of, read_jsonl, write_json, write_jsonl

_filter = importlib.import_module("06_filter_instruction")
resolve_citations = _filter.resolve_citations

SOURCE_METHODS = {"llm_uretimi_kaynak_veri_seti", "kaynak_veri_seti_yontem_bilinmiyor"}
EDIT_SPLITS = ("train", "validation")
VERSION = "1.1-rc1"

LAW = (r"(?:TCK|CMK|TMK|TBK|TTK|İİK|İYUK|VUK|HMK|Anayasa|İş\s+Kanunu"
       r"|\d{3,4}\s+sayılı(?:\s+[A-ZÇĞİÖŞÜ][\w'’]*){0,6})")
ART = (r"(?:(?:geçici|ek|mükerrer)\s+)?(?:[Mm]adde(?:si)?|md\.?|m\.)\s*\d{1,4}(?:/[0-9a-zA-Z]+)?"
       r"(?:\s*(?:,|ve|-|–)\s*\d{1,4})*(?:\s*(?:\.\s*)?(?:fıkra|bent)\w*\s*\w*)?")
ORDINAL = r"\d{1,4}\s*\.?\s*(?:inci|ıncı|uncu|üncü|nci|ncı|ncu|ncü)?\s*[Mm]adde\w*"
PAREN = re.compile(r"\s*\((?:[^()]{0,60}?)(?:" + ART + "|" + ORDINAL + r")[^()]{0,40}\)")
LEAD = re.compile(
    r"(?:^|(?<=[.!?]\s))(?:" + LAW + r"['’]?\w{0,4}\s+)?(?:" + ART + r"|\d{1,4}\s*\.\s*madde\w*)"
    r"['’]?\s*\w{0,5}\s+(?:göre|uyarınca|gereğince|hükmüne\s+göre|kapsamında)\s*,?\s*")
ASKS_ARTICLE = re.compile(r"(?i)hangi\s+madde|kaçıncı\s+madde|madde\s+numara|hangi\s+hüküm")
YES_NO = re.compile(r"^\s*(Evet|Hayır)\b")

ARTICLE_NOTE = ("Bu konunun hangi madde numarasında düzenlendiğini doğrulanmış bir kaynağa "
                "dayanarak veremiyorum; madde numarası için ilgili kanunun güncel metnine "
                "bakmanızı öneririm.")


def article_numbers(text):
    """Metinde geçen bütün madde numaraları; kanun adı yazılmamış olsa da sayılır."""
    found = {m.group(2) or m.group(5) for m in _filter.ARTICLE_MENTION.finditer(text)}
    found |= {m.group(2) for m in _filter.LAW_THEN_NUMBER.finditer(text)}
    return {str(int(x)) for x in found if x}


def new_articles(question, answer):
    return article_numbers(answer) - article_numbers(question)


def strip_citations(question, answer):
    """Soruda olmayan atıfları çıkarır. (yeni_cevap, durum); temizlenemezse yeni_cevap None."""
    if not new_articles(question, answer):
        return answer, "degismedi"
    text = PAREN.sub("", answer)
    text = LEAD.sub("Kanuna göre, ", text)
    text = re.sub(r"göre,\s*:", "göre:", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text).strip()
    text = text[:1].upper() + text[1:]
    if new_articles(question, text) or len(text) < 20:
        return None, "temizlenemedi"
    return text, "atif_cikarildi"


def balance_yes_no(records):
    """Evet ile başlayanları Hayır sayısına indirir; en düşük kanıt skorlular çıkar."""
    yes = [r for r in records if (m := YES_NO.match(r["response"])) and m.group(1) == "Evet"]
    no = [r for r in records if (m := YES_NO.match(r["response"])) and m.group(1) == "Hayır"]
    excess = len(yes) - len(no)
    if excess <= 0:
        return records, []
    yes.sort(key=lambda r: (r.get("evidence_score") or 0, r["id"]))
    drop = {r["id"] for r in yes[:excess]}
    return [r for r in records if r["id"] not in drop], sorted(drop)


def main():
    src = path_of("data/final/instruction_v1.0")
    out = path_of("data/final/instruction_v1.1")
    report = {"version": VERSION, "kaynak": "instruction_v1.0", "kumeler": {}}
    all_rows = []

    for split in ("train", "validation", "test"):
        rows = list(read_jsonl(src / f"{split}.jsonl"))
        stats = Counter()
        removed = {"temizlenemedi": [], "evet_dengesi": []}
        kept = []
        for r in rows:
            r = dict(r)
            r["dataset_version"] = VERSION
            r["v1_1_degisiklik"] = None
            r["v1_1_not_yazan"] = None
            if split in EDIT_SPLITS and r["generation_method"] in SOURCE_METHODS:
                text, status = strip_citations(r["instruction"], r["response"])
                stats[status] += 1
                if text is None:
                    removed["temizlenemedi"].append(r["id"])
                    continue
                if status == "atif_cikarildi":
                    r["v1_1_degisiklik"] = "atif_cikarildi"
                    if ASKS_ARTICLE.search(r["instruction"]):
                        text = f"{text} {ARTICLE_NOTE}"
                        r["v1_1_degisiklik"] = "atif_cikarildi_madde_notu"
                        r["v1_1_not_yazan"] = "asistan"
                        stats["madde_notu"] += 1
                    r["response"] = text
                    r["messages"] = [{"role": "user", "content": r["instruction"]},
                                     {"role": "assistant", "content": text}]
            kept.append(r)

        if split in EDIT_SPLITS:
            kept, removed["evet_dengesi"] = balance_yes_no(kept)

        starts = Counter(m.group(1) for r in kept if (m := YES_NO.match(r["response"])))
        report["kumeler"][split] = {
            "v1_0": len(rows),
            "v1_1": len(kept),
            "atif_islemi": dict(stats),
            "cikarilan": {k: len(v) for k, v in removed.items()},
            "cikarilan_idler": removed,
            "evet_hayir": dict(starts),
            "gorev_turleri": dict(Counter(r["task_type"] for r in kept).most_common()),
            "soruda_olmayan_madde_veren_cevap": sum(
                bool(new_articles(r["instruction"], r["response"])) for r in kept),
            "bunlarin_kural_tabanli_olani": sum(
                bool(new_articles(r["instruction"], r["response"]))
                and r["generation_method"] not in SOURCE_METHODS for r in kept),
        }
        write_jsonl(out / f"{split}.jsonl", kept)
        # Not defteri 04'ün okuduğu biçim (20_prepare_final_files ile aynı alanlar).
        write_jsonl(path_of("data/final") / f"instruction_{split}_v1.1.jsonl", [
            {k: r[k] for k in ("id", "task_type", "instruction", "response", "source_document",
                               "source_articles", "generation_method", "split", "messages")}
            for r in kept])
        all_rows.extend(kept)

    write_jsonl(path_of("data/final/instruction_v1.1.jsonl"), all_rows)
    write_json(path_of("reports/statistics/instruction_build_v1.1.json"), report)
    summary = {s: {k: v for k, v in d.items() if k != "cikarilan_idler"}
               for s, d in report["kumeler"].items()}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
