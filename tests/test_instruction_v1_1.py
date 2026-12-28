"""Instruction v1.1 adayının kuralları: pytest tests/test_instruction_v1_1.py

Veri dosyaları Git'te olmadığı için dosya yoksa testler atlanır.
"""
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

V10 = ROOT / "data/final/instruction_v1.0"
V11 = ROOT / "data/final/instruction_v1.1"
SPLITS = ("train", "validation", "test")

pytestmark = pytest.mark.skipif(not (V11 / "train.jsonl").exists(),
                                reason="v1.1 dosyaları yok; scripts/26_build_instruction_v1_1.py çalıştırın")


def load(folder, split):
    with open(folder / f"{split}.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


@pytest.fixture(scope="module")
def build():
    return importlib.import_module("26_build_instruction_v1_1")


def test_test_split_is_unchanged():
    old, new = load(V10, "test"), load(V11, "test")
    assert [r["id"] for r in old] == [r["id"] for r in new]
    assert [r["response"] for r in old] == [r["response"] for r in new]


@pytest.mark.parametrize("split", SPLITS)
def test_only_removes_or_edits_existing_examples(split):
    old = {r["id"]: r for r in load(V10, split)}
    for r in load(V11, split):
        assert r["id"] in old, r["id"]
        assert r["instruction"] == old[r["id"]]["instruction"]
        assert r["split"] == split
        for flag in ("verified", "verified_by", "training_approved", "rights_status"):
            assert r[flag] == old[r["id"]][flag], (r["id"], flag)
        assert r["messages"][-1]["content"] == r["response"]


@pytest.mark.parametrize("split", ("train", "validation"))
def test_source_answers_add_no_new_article_numbers(build, split):
    for r in load(V11, split):
        if r["generation_method"] in build.SOURCE_METHODS:
            assert not build.new_articles(r["instruction"], r["response"]), r["id"]


@pytest.mark.parametrize("split", ("train", "validation"))
def test_yes_no_balanced(build, split):
    starts = [m.group(1) for r in load(V11, split) if (m := build.YES_NO.match(r["response"]))]
    assert starts.count("Evet") == starts.count("Hayır")


def test_assistant_note_is_labeled(build):
    for split in ("train", "validation"):
        for r in load(V11, split):
            has_note = build.ARTICLE_NOTE in r["response"]
            assert has_note == (r["v1_1_not_yazan"] == "asistan"), r["id"]


def test_size_within_guide_range():
    total = sum(len(load(V11, s)) for s in SPLITS)
    assert 3000 <= total <= 5000
