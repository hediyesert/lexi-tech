"""Final dönemi kuralları: değerlendirme seti, sızıntı, kör puanlama ve bootstrap."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from common import read_jsonl, write_jsonl  # noqa: E402
from final_lib import (REFUSAL_TASKS, bootstrap_ci, build_scoring_sheet,  # noqa: E402
                       load_scores, summarize)

EVAL = ROOT / "eval/eval_v1.0.jsonl"
REQUIRED = {"id", "task_type", "origin", "question", "reference_answer"}


@pytest.fixture(scope="module")
def eval_rows():
    if not EVAL.exists():
        pytest.skip("eval_v1.0.jsonl yok; scripts/21_build_eval_set.py çalıştırın")
    return list(read_jsonl(EVAL))


def test_eval_fields_and_size(eval_rows):
    assert 150 <= len(eval_rows) <= 250
    assert len({r["id"] for r in eval_rows}) == len(eval_rows)
    for r in eval_rows:
        assert REQUIRED <= r.keys(), r["id"]
        assert r["origin"] in {"instruction_test", "elle_yazildi", "asistan_taslagi"}


def test_every_task_type_has_15(eval_rows):
    counts = Counter(r["task_type"] for r in eval_rows)
    assert len(counts) == 12
    assert min(counts.values()) >= 15, counts


def test_eval_questions_not_in_training(eval_rows):
    train = ROOT / "data/final/instruction_train.jsonl"
    if not train.exists():
        pytest.skip("instruction_train.jsonl yok")
    seen = {r["instruction"].lower().strip() for r in read_jsonl(train)}
    leaked = [r["id"] for r in eval_rows if r["question"].lower().strip() in seen]
    assert not leaked


def test_eval_manual_part_is_owner_written(eval_rows):
    origins = Counter(r["origin"] for r in eval_rows)
    assert origins["asistan_taslagi"] == 0
    assert origins["elle_yazildi"] >= 50
    for r in eval_rows:
        if r["origin"] == "elle_yazildi":
            assert r["written_by"] not in (None, "", "asistan"), r["id"]
            assert r.get("reference_approved_by") not in (None, "", "asistan"), r["id"]


def test_manual_origin_is_honest():
    manual = ROOT / "eval/manual_questions_v1.0.jsonl"
    if not manual.exists():
        pytest.skip()
    for r in read_jsonl(manual):
        if r["origin"] == "elle_yazildi":
            assert r["written_by"] not in (None, "", "asistan"), r["id"]
        if r["written_by"] == "asistan":
            assert r["origin"] == "asistan_taslagi", r["id"]


def test_bootstrap_verdicts():
    assert bootstrap_ci([1] * 50 + [0] * 50)["verdict"] == "S3 daha iyi"
    assert bootstrap_ci([-1] * 60 + [0] * 40)["verdict"] == "S1 daha iyi"
    assert bootstrap_ci([1, -1] * 50)["verdict"] == "anlamlı fark bulunamadı"
    r = bootstrap_ci([0.5] * 10)
    assert r["ci95"] == [0.5, 0.5] and r["resamples"] == 1000


def test_scoring_sheet_is_blind_and_round_trips(tmp_path):
    questions = [{"id": f"EV_{i}", "task_type": "bilgi_yetersizligi" if i < 2 else "usul_sure",
                  "question": f"soru {i}", "reference_answer": "ref"} for i in range(6)]
    write_jsonl(tmp_path / "eval.jsonl", questions)
    for s in ("S1", "S3"):
        write_jsonl(tmp_path / f"{s}.jsonl", [{"id": q["id"], "answer": f"{s} cevap"} for q in questions])
    n = build_scoring_sheet(tmp_path / "eval.jsonl",
                            {"S1": tmp_path / "S1.jsonl", "S3": tmp_path / "S3.jsonl"}, tmp_path, 42)
    assert n == 12

    with (tmp_path / "puanlama.csv").open(encoding="utf-8") as f:
        sheet = list(csv.DictReader(f))
    assert "sistem" not in sheet[0] and "eval_id" not in sheet[0]
    assert {r["kod"] for r in sheet} == {f"C{i:04d}" for i in range(1, 13)}

    key = {r["kod"]: r for r in csv.DictReader((tmp_path / "anahtar.csv").open(encoding="utf-8"))}
    for r in sheet:
        s3 = key[r["kod"]]["sistem"] == "S3"
        r.update(dogruluk="4" if s3 else "3", kapsam="4", uydurma="hayır",
                 dogru_ret="evet" if r["ret_sorusu"] == "evet" else "", puanlayan="uye1")
    with (tmp_path / "dolu.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sheet[0]))
        w.writeheader()
        w.writerows(sheet)

    scores, problems = load_scores(tmp_path / "dolu.csv", tmp_path / "anahtar.csv")
    assert not problems
    report = summarize(scores, {"S0_alan_ppl": 9.0})
    assert report["summary"]["S3"]["dogruluk"] == 4 and report["summary"]["S1"]["dogruluk"] == 3
    assert report["summary"]["S3"]["dogru_ret_orani"] == 1.0
    assert report["bootstrap_dogruluk_S3_eksi_S1"]["n"] == 4  # ret soruları hariç
    assert REFUSAL_TASKS == {"bilgi_yetersizligi", "alan_disi"}


def test_assistant_cannot_score(tmp_path):
    (tmp_path / "anahtar.csv").write_text("kod,eval_id,sistem\nC0001,EV_1,S3\n", encoding="utf-8")
    (tmp_path / "dolu.csv").write_text(
        "kod,gorev_turu,ret_sorusu,soru,referans_cevap,model_cevabi,dogruluk,kapsam,uydurma,dogru_ret,puanlayan,not\n"
        "C0001,usul_sure,hayir,s,r,c,5,5,hayır,,asistan,\n", encoding="utf-8")
    _, problems = load_scores(tmp_path / "dolu.csv", tmp_path / "anahtar.csv")
    assert problems and "projeyi yapan kişi" in problems[0]
    scores, problems = load_scores(tmp_path / "dolu.csv", tmp_path / "anahtar.csv", allow_model_based=True)
    assert not problems
    assert summarize(scores, {})["puanlayan_dagilimi"] == {"S3": {"model_tabanli": 1}}


def test_results_json_is_valid_if_present():
    path = ROOT / "eval/sonuclar.json"
    if path.exists():
        json.loads(path.read_text(encoding="utf-8"))
