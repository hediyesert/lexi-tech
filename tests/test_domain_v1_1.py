"""Domain Corpus v1.1 adayının kuralları: pytest tests/test_domain_v1_1.py

Veri dosyaları Git'te olmadığı için dosya yoksa testler atlanır.
"""
import csv
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
V10 = ROOT / "data/final"
V11 = ROOT / "data/final/domain_v1.1"
EXISTING = {"2709", "4721", "6098", "5237", "5271", "4857", "6102", "6502", "2577", "213", "2004", "5510"}
UNKNOWN = {"6100", "6698", "5846", "2918", "634", "5275"}

pytestmark = pytest.mark.skipif(not (V11 / "train.jsonl").exists(),
                                reason="v1.1 dosyaları yok; scripts/29_build_domain_corpus_v1_1.py çalıştırın")


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


@pytest.fixture(scope="module")
def train():
    return load(V11 / "train.jsonl")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_validation_and_test_unchanged():
    for split in ("validation", "test"):
        assert digest(V11 / f"{split}.jsonl") == digest(V10 / f"{split}.jsonl")


def test_v1_0_train_kept_in_order(train):
    v10 = load(V10 / "train.jsonl")
    assert train[:len(v10)] == v10


def test_new_chunks_only_in_train_and_from_new_laws(train):
    new = [c for c in train if c["dataset_version"].startswith("1.1")]
    assert new
    assert all(c["split"] == "train" for c in new)
    numbers = {c["law_number"] for c in new if c.get("document_type", "kanun") == "kanun"}
    assert not numbers & EXISTING, "v1.0 kanunu tekrar eklenmiş"
    assert not numbers & UNKNOWN, "ret ile ölçülen kanun corpus'a girmiş"


def test_no_document_leaks_into_validation_or_test(train):
    held_out = {c["document_id"] for s in ("validation", "test") for c in load(V11 / f"{s}.jsonl")}
    assert not {c["document_id"] for c in train} & held_out


def test_no_amendment_tables_and_chunk_limit(train):
    assert all(c["section_type"] != "amendment_table" for c in train)
    assert max(c["token_count"] for c in train) <= 2048


def test_refusal_law_regulations_excluded(train):
    titles = {c["title"] for c in train if c["dataset_version"].startswith("1.1")}
    banned = ("CEZA VE GÜVENLİK TEDBİRLERİNİN İNFAZI", "KİŞİSEL VERİLERİ KORUMA", "KARAYOLLARI TRAFİK",
              "KAT MÜLKİYETİ", "FİKİR VE SANAT ESERLERİ KANUNU")
    assert not [t for t in titles if any(b in t for b in banned)]


def test_approval_flags_untouched(train):
    assert not any(c["training_approved"] for c in train if c["dataset_version"].startswith("1.1"))


def test_every_new_document_in_inventory(train):
    inventory = ROOT / "reports/sources/legislation_inventory_v1.1.csv"
    with open(inventory, encoding="utf-8") as f:
        known = {f"law_{r['tertip']}_{r['law_number']}" if r.get("document_type", "kanun") == "kanun"
                 else f"{r['document_type']}_{r['mevzuat_tur']}_{r['tertip']}_{r['law_number']}"
                 for r in csv.DictReader(f)}
    new_docs = {c["document_id"] for c in train if c["dataset_version"].startswith("1.1")}
    assert new_docs <= known
