"""Domain Corpus v1.1 adayını kurar: v1.0 + mevzuat.gov.tr'den ek mevzuat.

Ek mevzuat: 741 kanun ile tüzük, içtüzük, CB ve BK yönetmelikleri, KHK ve
CB kararnameleri (envanterde `document_type`).

Girdi : reports/sources/legislation_inventory_v1.1.csv (28_fetch_legislation_v1_1.py)
        data/final/{train,validation,test}.jsonl (v1.0 chunk'ları)
Çıktı : data/final/domain_v1.1/{train,validation,test}.jsonl
        data/final/domain_v1.1/domain_corpus_v1.1_new.jsonl (yalnızca yeni belgeler)
        reports/statistics/domain_build_v1.1.json

Kurallar:
- v1.0'ın validation ve test chunk'ları aynen kopyalanır; perplexity
  karşılaştırması bozulmasın diye yeni belgeler yalnızca train'e girer.
- Temizlik 03b'deki fonksiyonlarla yapılır. Doğrudan indirilen PDF'lerde
  tarayıcı sayfa başlığı yoktur; varsa silinir. Boşluk dışı karakterlerin
  değişmediği her belge için doğrulanır.
- "... SAYILI KANUNA EK VE DEĞİŞİKLİK GETİREN ..." tablosu v1.0'daki gibi
  dışlanır; tablo başlığından sonrası eğitime alınmaz.
- Sayfa başına metni çok az olan (taranmış) belgeler dışlanır.
- Değerlendirmede ret ile ölçülen 6 kanunun metni corpus'a girmemeli: bu
  kanunlardan birini adıyla anan hiçbir paragraf dışlanmaz ama sayılır ve
  rapora yazılır (sizinti kontrolü 30_leakage_v1_1.py'de).
"""
import csv
import importlib.util
import logging
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

from langdetect import DetectorFactory, detect
from langdetect.lang_detect_exception import LangDetectException
from pypdf import PdfReader
from transformers import AutoTokenizer

from common import load_config, path_of, read_jsonl, sha256_file, sha256_text, strip_whitespace, tr_lower, words, write_json, write_jsonl

logging.disable(logging.CRITICAL)
DetectorFactory.seed = 42
VERSION = "1.1-rc1"
HERE = Path(__file__).resolve().parent


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


clean = load_module("clean_v1", "03b_clean_legislation.py")
build = load_module("build_v1", "05_build_domain_corpus.py")

TABLE = re.compile(
    r"(?m)^.{0,120}(?:KANUNA|KARARNAMEYE|YÖNETMELİĞE|TÜZÜĞE|NİZAMNAMEYE|İÇTÜZÜĞE)\s+EK\s+VE\s+DEĞİŞİKLİK\s+GETİREN"
)
UNINCORPORATED = re.compile(r"(?m)^.{0,60}SAYILI KANUNA İŞLENEMEYEN HÜKÜMLER")
YEAR = re.compile(r"Kabul Tarihi\s*:\s*\d{1,2}/\d{1,2}/(\d{4})")
MIN_CHARS_PER_PAGE = 200
# Ret eğitiminde ve değerlendirmede "bilmiyorum" beklenen kanunlar.
UNKNOWN_LAWS = ("6100", "6698", "5846", "2918", "634", "5275")


def document_id(row):
    """Kanunlar v1.0 adıyla (law_<tertip>_<no>); diğer türler tür ve tür kodunu da taşır."""
    kind = row.get("document_type") or "kanun"
    if kind == "kanun":
        return f"law_{row['tertip']}_{row['law_number']}"
    return f"{kind}_{row['mevzuat_tur']}_{row['tertip']}_{row['law_number']}"


def language(text):
    """Harf içermeyen parça (yalnızca sayı veya tablo) için 'bilinmiyor'."""
    try:
        return detect(text[:2000])
    except LangDetectException:
        return "bilinmiyor"


def extract(path):
    pages = [p.extract_text() or "" for p in PdfReader(path).pages]
    text = "\n\n".join(pages)
    if clean.PAGE_LINE.search(text) or re.search(r"(?m)^Sayfa\s+\d+\s*/\s*\d+", text):
        try:
            text, _ = clean.remove_page_headers(text)
        except (ValueError, IndexError):
            pass
    lengths = [len(p.strip()) for p in pages]
    body_pages = lengths[:-1] or lengths
    scanned = sum(body_pages) / len(body_pages) < MIN_CHARS_PER_PAGE and len(pages) > 1
    return text, len(pages), scanned


def sections_of(text):
    table = TABLE.search(text)
    end = table.start() if table else len(text)
    sections = []
    unincorporated = UNINCORPORATED.search(text, 0, end)
    if unincorporated:
        sections.append({"section_type": "main_law", "start_char": 0, "end_char": unincorporated.start()})
        sections.append({"section_type": "unincorporated", "start_char": unincorporated.start(), "end_char": end})
    else:
        sections.append({"section_type": "main_law", "start_char": 0, "end_char": end})
    if table:
        sections.append({"section_type": "amendment_table", "start_char": end, "end_char": len(text)})
    return sections


def repair(stages, base_vocabulary):
    """03b'deki sözlük tabanlı boşluk onarımı; sözlük v1.0 kanunları ve bütün yeni belgelerden kurulur."""
    for _ in range(3):
        vocabulary = base_vocabulary + Counter(tr_lower(w) for s in stages.values() for w in words(s["text"]))
        prefixes = Counter()
        for word, count in vocabulary.items():
            for size in range(2, min(len(word), 9) + 1):
                prefixes[word[:size]] += count
        for stage in stages.values():
            stage["text"], _ = clean.join_spaced_s(stage["text"], vocabulary, prefixes)
    vocabulary = base_vocabulary + Counter(tr_lower(w) for s in stages.values() for w in words(s["text"]))
    for doc, stage in stages.items():
        text = clean.collapse_letter_spacing(stage["text"], vocabulary)
        text = clean.join_impossible_onset(text)
        text, _ = clean.join_fragments(text, vocabulary)
        final = clean.normalize_whitespace(text)
        if strip_whitespace(final) != stage["content"]:
            raise ValueError(f"Boşluk dışı karakter değişti: {doc}")
        stage["text"] = final


def main():
    config = load_config()
    final_dir = path_of(config["paths"]["final"])
    out_dir = final_dir / "domain_v1.1"
    out_dir.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(config["tokenizer"], use_fast=True)
    max_tokens = config["domain"]["max_chunk_tokens"]

    def count_tokens(value):
        return len(tokenizer.encode(value, add_special_tokens=False, truncation=False))

    inventory = list(csv.DictReader(open(path_of("reports/sources/legislation_inventory_v1.1.csv"), encoding="utf-8")))
    stages, skipped = {}, []
    for row in inventory:
        path = path_of(row["file"])
        if sha256_file(path) != row["sha256"]:
            raise ValueError(f"Ham PDF değişmiş: {path}")
        doc = document_id(row)
        text, pages, scanned = extract(path)
        if scanned:
            skipped.append({"document_id": doc, "reason": "taranmis_pdf", "pages": pages})
            continue
        text = clean.join_spaced_g(clean.normalize_characters(text))
        stages[doc] = {"row": row, "pages": pages, "text": text, "content": strip_whitespace(text)}
    print("çıkarıldı:", len(stages), "dışlandı:", len(skipped), flush=True)
    base_vocabulary = Counter(
        tr_lower(w)
        for f in sorted(path_of(config["paths"]["cleaned"], "legislation_v1.0").glob("*.txt"))
        for w in words(f.read_text(encoding="utf-8"))
    )
    repair(stages, base_vocabulary)

    documents, new_chunks, excluded = [], [], []
    for doc, stage in stages.items():
        row, text = stage["row"], stage["text"]
        sections = sections_of(text)
        year = YEAR.search(text)
        documents.append({
            "document_id": doc,
            "title": row["title"],
            "law_number": row["law_number"],
            "tertip": row["tertip"],
            "source": "mevzuat.gov.tr",
            "url": row["source_url"],
            "language": "tr",
            "document_type": row.get("document_type") or "kanun",
            "publication_year": int(year.group(1)) if year else None,
            "access_date": row["retrieved"],
            "subtopic": "diger_mevzuat",
            "split": "train",
            "raw_sha256": row["sha256"],
            "text_sha256": sha256_text(text),
            "rights_status": "pending_review",
            "pages": stage["pages"],
            "char_count": len(text),
            "token_count": count_tokens(text),
            "tokenizer_name": config["tokenizer"],
            "sections": sections,
            "text": text,
        })
        number = 0
        for section in sections:
            for start, end in build.chunk_section(text, section, max_tokens, count_tokens):
                body = text[start:end].strip()
                if not body:
                    continue
                number += 1
                chunk = {
                    "chunk_id": f"{doc}_chunk_{number:05d}",
                    "document_id": doc,
                    "title": row["title"],
                    "law_number": row["law_number"],
                    "source": "mevzuat.gov.tr",
                    "url": row["source_url"],
                    "document_type": row.get("document_type") or "kanun",
                    "language": language(body),
                    "subtopic": "diger_mevzuat",
                    "split": "train",
                    "section_type": section["section_type"],
                    "start_char": start,
                    "end_char": end,
                    "char_count": len(body),
                    "token_count": count_tokens(body),
                    "dataset_version": VERSION,
                    "training_approved": False,
                    "text": body,
                }
                if section["section_type"] == "amendment_table":
                    chunk["exclusion_reason"] = "amendment_table"
                elif chunk["language"] != "tr":
                    chunk["exclusion_reason"] = f"dil_{chunk['language']}"
                if "exclusion_reason" in chunk:
                    excluded.append(chunk)
                else:
                    new_chunks.append(chunk)
        if len(documents) % 50 == 0:
            print(len(documents), "belge", flush=True)

    v10_train = list(read_jsonl(final_dir / "train.jsonl"))
    write_jsonl(out_dir / "train.jsonl", v10_train + new_chunks)
    for split in ("validation", "test"):
        shutil.copyfile(final_dir / f"{split}.jsonl", out_dir / f"{split}.jsonl")
    write_jsonl(out_dir / "domain_corpus_v1.1_new.jsonl", documents)
    write_jsonl(path_of("data/interim/domain_excluded_chunks_v1.1.jsonl"), excluded)

    mention = re.compile(r"\b(" + "|".join(UNKNOWN_LAWS) + r") sayılı")
    v10_tokens = sum(c["token_count"] for c in v10_train)
    new_tokens = sum(c["token_count"] for c in new_chunks)
    write_json(path_of(config["paths"]["reports"], "statistics/domain_build_v1.1.json"), {
        "version": VERSION,
        "documents_new": len(documents),
        "documents_by_type": dict(Counter(d["document_type"] for d in documents)),
        "tokens_new_by_type": dict(sum((Counter({c["document_type"]: c["token_count"]}) for c in new_chunks), Counter())),
        "documents_skipped": skipped,
        "chunks_train_v1_0": len(v10_train),
        "chunks_train_new": len(new_chunks),
        "tokens_train_v1_0": v10_tokens,
        "tokens_train_new": new_tokens,
        "tokens_train_total": v10_tokens + new_tokens,
        "validation_test": "v1.0 ile aynı (kopya)",
        "chunks_excluded": dict(Counter(c["exclusion_reason"] for c in excluded)),
        "chunks_mentioning_unknown_laws": sum(bool(mention.search(c["text"])) for c in new_chunks),
        "max_chunk_tokens": max_tokens,
        "tokenizer": config["tokenizer"],
    })
    print(f"yeni belge {len(documents)}, yeni chunk {len(new_chunks)}, "
          f"yeni token {new_tokens:,}, toplam train {v10_tokens + new_tokens:,}")


if __name__ == "__main__":
    sys.exit(main())
