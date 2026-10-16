"""
Tests for phase 5 (LABELS).

    python -m pytest data_pipeline/tests        (or)        python data_pipeline/tests/test_labels.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from data_pipeline import labels as lb  # noqa: E402
from data_pipeline.recording import INTERIM, load_dataset  # noqa: E402


def _keraal(a, b, err_a=None, err_b=None):
    """Raw labels of a doctor-annotated KERAAL recording, as phase 1 reads them (2 annotators)."""
    ann = {"A": {"evaluation": a, "global_errors": [err_a] if err_a else [], "temporal_errors": []},
           "B": {"evaluation": b, "global_errors": [err_b] if err_b else [], "temporal_errors": []}}
    return {"correct": None, "annotators_agree": a == b, "evaluations": {"A": a, "B": b},
            "error_spans": [], "annotators": ann}


def _err(etype, part):
    return {"error_type": etype, "body_part": part, "severity": "LargeError"}


# ---------------------------------------------------------------- unknown stays unknown
def test_annotators_who_disagree_give_no_label_but_both_answers_are_kept():
    out = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-001", _keraal("Correct", "Incorrect"))
    assert out["correct"] is None and out["correct_status"] == lb.DISAGREEMENT
    assert (out["annotator_a"], out["annotator_b"]) == ("Correct", "Incorrect")


def test_incomplete_is_its_own_class_not_incorrect():
    both = lb.keraal_labels("keraal/G1A-ELK-R1-Brest-002", _keraal("Incomplete", "Incomplete"))
    assert both["correct"] is None and both["correct_status"] == lb.OTHER_CLASS and both["evaluation"] == "Incomplete"
    mixed = lb.keraal_labels("keraal/G1A-ELK-R1-Brest-003", _keraal("Incomplete", "Incorrect"))
    assert mixed["correct"] is None and mixed["correct_status"] == lb.DISAGREEMENT   # phase 1 said "agree, 0"


def test_undocumented_irds_code_stays_empty():
    assert lb.correct_label("irds", "irds/x", {"correct": None, "correct_label_raw": "3"}) == \
        {"correct": None, "correct_source": None, "correct_status": lb.UNDOCUMENTED}
    assert lb.correct_label("irds", "irds/x", {"correct": 0, "correct_label_raw": "2"})["correct"] == 0


# ---------------------------------------------------------------- KERAAL codes: decoded only where the guide says
def test_keraal_errors_decoded_only_where_the_guide_is_clear():
    rtk = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-004",
                           _keraal("Incorrect", "Incorrect", _err("Error2", "Spine"), _err("Error2", "Spine")))
    assert rtk["correct"] == 0 and rtk["error_status"] == lb.VERIFIED and rtk["error_type_raw"] == "Error2"
    assert rtk["error_meaning"] == "the torso not turned enough" and rtk["body_part_meaning"] == "spine"
    ctk = lb.keraal_labels("keraal/G1A-CTK-R1-Brest-005",
                           _keraal("Incorrect", "Incorrect", _err("Error1", "BothArms"), _err("Error1", "BothArms")))
    assert ctk["error_type_raw"] == "Error1" and ctk["error_meaning"] is None      # CTK: not in the guide
    g3 = lb.keraal_labels("keraal/G3-RTK-P1T1-Unknown-E2B3-0",
                          {"correct": 0, "error_type": "Error2", "body_part": "Bodypart3", "label_raw": "E2B3"})
    assert g3["error_type_raw"] == "Error2" and g3["error_meaning"] is None and g3["body_part_meaning"] is None


def test_annotators_naming_different_errors_give_no_error_label():
    out = lb.keraal_labels("keraal/G1A-RTK-R1-Brest-006",
                           _keraal("Incorrect", "Incorrect", _err("Error2", "Spine"), _err("Error2", "BothArms")))
    assert out["correct"] == 0 and out["error_status"] == lb.DISAGREEMENT and out["error_type_raw"] is None


# ---------------------------------------------------------------- set scores stay set scores
def test_set_scores_keep_their_scope():
    k = lb.set_score("kimore", {"correct": None, "score": 40.0, "score_po": 12.0, "score_cf": 28.0})
    assert k["score"] == 40.0 and k["score_scope"] == "set" and k["score_status"] == lb.VERIFIED
    assert k["score_max"] is None                                 # not documented in our files: not guessed
    m = lb.set_score("mobiphysio", {"correct": None, "score": None, "score_max": 100, "judges": []})
    assert m["score"] is None and m["score_status"] == lb.NOT_AVAILABLE


def test_which_samples_may_be_per_rep_training_rows():
    assert lb.training_use(True, "rep", lb.VERIFIED, "not_cut") == (True, True)
    assert lb.training_use(True, "multi_rep_file", lb.VERIFIED, "not_cut") == (False, False)    # IRDS multi-rep
    assert lb.training_use(True, "cut_rep", lb.NOT_AVAILABLE, "uncertain") == (False, False)  # pelvis rotation
    assert lb.training_use(True, "cut_rep", lb.NOT_AVAILABLE, "counts_checked") == (False, True)
    assert lb.training_use(True, "execution", lb.DISAGREEMENT, "not_cut") == (False, True)
    assert lb.training_use(False, "rep", lb.VERIFIED, "not_cut") == (False, False)


# ---------------------------------------------------------------- real data (skipped if phase 5 not run)
def test_real_labels():
    if not (INTERIM / "5_labels" / "samples.csv").exists():
        return
    samples, sets = lb.read_tables()
    for d in sets.dataset.unique():                                # raw labels identical to phase 1
        n, changed = lb.raw_labels_unchanged(d, sets)
        assert n > 0 and not changed, (d, changed[:3])
    assert samples.rep_score.isna().all()                          # no repetition ever gets a score
    scored = sets[sets.dataset.isin(["kimore", "mobiphysio"]) & sets.score.notna()]
    assert len(scored) > 0 and (scored.score_scope == "set").all()
    for _, s in scored.iterrows():                                 # the set score = the raw score, unchanged
        assert json.loads(s.raw_labels)["score"] == s.score
    assert not samples[(samples.cut_reliability == "uncertain")][["use_rep_labelled", "use_rep_unlabelled"]].any().any()
    multi = samples[samples.unit == "multi_rep_file"]
    assert len(multi) > 0 and not multi.use_rep_labelled.any() and not multi.use_rep_unlabelled.any()
    assert (multi[multi.correct.notna()].correct_scope == "file").all()
    k = samples[(samples.dataset == "keraal") & (samples.correct_status == lb.DISAGREEMENT)]
    assert len(k) > 0 and k.correct.isna().all() and k.annotator_a.notna().all() and k.annotator_b.notna().all()
    raw = {i: json.loads(r) for i, r in zip(sets.set_id, sets.raw_labels)}
    for _, row in k.iterrows():                                    # both original answers, as the annotators wrote
        assert raw[row.set_id]["evaluations"] == {"A": row.annotator_a, "B": row.annotator_b}
    assert set(sets[sets.dataset == "kimore"].set_id) == {r.rec_id.split("@")[0] for r in load_dataset("kimore", "3_clean")}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
