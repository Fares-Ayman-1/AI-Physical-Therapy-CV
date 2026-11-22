"""
Tests for the deep models (models/deep) and the calibration code (models/common/calibrate.py).

    python -m pytest models/tests        (or)        python models/tests/test_deep.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.common import calibrate as K  # noqa: E402
from models.deep import augment as A  # noqa: E402
from models.deep import sequences as S  # noqa: E402
from models.deep import train as TR  # noqa: E402

NAMES = (S.ANGLES + [f"{a}_reliability" for a in S.ANGLES] + S.OTHER)


def _feats(T=40):
    f = np.zeros((T, 24), dtype=np.float32)
    f[:, 0] = np.linspace(100, 160, T)                 # elbow_left
    f[:, 8:16] = 1.0                                   # every angle reliable
    return f


# ---------------------------------------------------------------- sequences
def test_unreliable_angles_are_masked_filled_and_get_a_speed():
    f = _feats()
    f[10:20, 8] = 0.1                                  # elbow_left not reliable for 10 frames
    f[:, 9] = 0.0                                      # elbow_right never reliable
    x = S.prepare(f, NAMES)
    assert x.shape == (40, 32)
    assert x[10:20, 24].all() and not x[:10, 24].any()                     # mask channel
    assert np.allclose(x[:, 0], np.linspace(100, 160, 40), atol=1e-3)      # filled by interpolation in time
    assert np.isnan(x[:, 1]).all() and x[:, 25].all()                      # never visible: NaN + mask
    assert np.allclose(x[1:, 16], 60 / 39 * 30, atol=1e-2)                 # degrees per second at 30 fps


def test_long_sequences_are_resampled_or_cut_to_their_middle():
    x = np.arange(600, dtype=np.float32)[:, None].repeat(32, axis=1)
    whole = S.shorten(x, "whole", 256)
    assert len(whole) == 256 and whole[0, 0] == 0 and whole[-1, 0] == 599
    mid = S.shorten(x, "windows", 256)
    assert len(mid) == 256 and mid[0, 0] == 172


def test_the_scaler_ignores_padding_and_missing_values():
    a, b = np.ones((5, 32), np.float32), np.full((3, 32), 3.0, np.float32)
    a[:, 2] = np.nan
    x, lengths = S.pack([a, b], "whole")
    sc = S.Scaler().fit(x, lengths)
    assert np.isclose(sc.mean[0], (5 * 1 + 3 * 3) / 8) and np.isclose(sc.mean[2], 3.0)
    out = sc.transform(x)
    assert np.isfinite(out).all() and (out[:, 24:] == x[:, 24:]).all()        # masks are not scaled


# ---------------------------------------------------------------- sampling and augmentation
def test_positions_cover_the_rep_and_centre_short_windows():
    lengths = torch.tensor([100, 40])
    pos, tempo = A.positions(lengths, "whole", False, A.AugConfig(), None)
    assert pos.shape == (2, A.OUT_A) and pos[0, 0] == 0 and pos[0, -1] == 99 and (tempo == 1).all()
    pos, _ = A.positions(lengths, "windows", False, A.AugConfig(), None)
    assert pos[0, 0] == 20 and pos[1, 0] == -10                                # 40 frames: 10 padded on each side
    gen = torch.Generator().manual_seed(0)
    pos, tempo = A.positions(lengths, "windows", True, A.AugConfig(), gen)
    assert ((tempo >= 0.8) & (tempo <= 1.2)).all() and (pos[:, 1:] >= pos[:, :-1]).all()


def test_gather_interpolates_and_repeats_the_end_frames():
    x = torch.arange(10, dtype=torch.float32).reshape(1, 1, 10).repeat(1, 32, 1)
    out = A.gather(x, torch.tensor([10]), torch.tensor([[-3.0, 0.0, 2.5, 9.0, 12.0]]))
    assert out[0, 0].tolist() == [0.0, 0.0, 2.5, 9.0, 9.0]


def test_mirror_swaps_left_and_right_and_flips_sideways_signs():
    raw = torch.zeros(1, 32, 5)
    raw[0, 0], raw[0, 1], raw[0, 11] = 10.0, 20.0, 7.0                       # elbow left/right, trunk lean
    m = A.mirror(raw, torch.tensor([True]))
    assert m[0, 0, 0] == 20 and m[0, 1, 0] == 10 and m[0, 11, 0] == -7


def test_hiding_joints_sets_the_mask():
    out = torch.zeros(64, 32, 60)
    gen = torch.Generator().manual_seed(1)
    aug = A.augment_values(out.clone(), A.AugConfig(noise=0.0, hide_p=1.0), gen)
    assert (aug[:, 24:32] == 1).any(dim=2).any(dim=1).all()                   # every row hides an angle somewhere


# ---------------------------------------------------------------- training
def _toy_table(n_people=10, reps=8, seed=0):
    rng = np.random.default_rng(seed)
    rows, seqs = [], {}
    for p in range(n_people):
        for r in range(reps):
            bad = (p + r) % 2
            T = int(rng.integers(30, 90))
            f = _feats(T)
            f[:, 0] = np.linspace(100, 160 if not bad else 115, T) + rng.normal(0, 1, T)  # incorrect: small range
            rec = f"toy/p{p}_r{r}@front"
            seqs[rec] = S.prepare(f, NAMES)
            rows.append({"rec_id": rec, "sample_id": rec.split("@")[0], "subject": f"p{p}", "split": "train",
                         "fold": p % 5, "measured": True, "incorrect": bad, "duration_s": T / 30,
                         "family": "squat", "cam": "front", "dataset": "toy"})
    return pd.DataFrame(rows), seqs


def test_the_training_fold_after_the_validation_fold_holds_the_early_stopping_people():
    t, _ = _toy_table()
    fit, es = TR.split_for_early_stopping(t[t.fold != 2])
    assert set(es.fold) == {3} and set(fit.fold) == {0, 1, 4}
    fit, es = TR.split_for_early_stopping(t[t.fold != 4])
    assert set(es.fold) == {0}


def test_a_small_network_learns_the_easy_rule():
    t, seqs = _toy_table()
    setup = TR.Setup(task="binary", mode="whole", target="incorrect", categorical={"family": ["squat", "other"]},
                     use_duration=True, max_epochs=25, patience=10)
    fp = TR.fit_predict("tcn", {"channels": 16, "kernel": 3, "dropout": 0.1, "lr": 3e-3, "weight_decay": 1e-4},
                        setup, seqs)
    val = t[t.fold == 1]
    p = fp(t[t.fold != 1], val)
    assert p.shape == (len(val),) and ((p >= 0) & (p <= 1)).all()
    assert ((p > 0.5) == val.incorrect.astype(bool)).mean() >= 0.8


# ---------------------------------------------------------------- calibration and thresholds
def test_thresholds_are_chosen_on_other_folds_and_remapped_to_half():
    oof = pd.DataFrame({"fold": [0, 0, 1, 1, 2, 2], "family": "squat", "y": [1, 0, 1, 0, 1, 0],
                        "p": [0.3, 0.1, 0.35, 0.2, 0.32, 0.05]})
    assert K.best_threshold(oof.y, oof.p) <= 0.3
    c = K.cross_fit_thresholds(oof)
    h = K.as_half(c)
    assert ((h.p >= 0.5) == (c.p >= c.t)).all()


def test_an_exercise_keeps_the_models_cut_unless_its_own_threshold_wins_on_new_folds():
    rng = np.random.default_rng(0)
    rows = []
    for fam, shift in (("squat", 0.0), ("elbow_flexion", -0.3)):        # elbow: probabilities 0.3 too low
        for k in range(5):
            y = rng.integers(0, 2, 40)
            p = np.clip(0.5 + (y - 0.5) * 0.5 + rng.normal(0, 0.1, 40) + shift, 0.01, 0.99)
            rows += [{"fold": k, "family": fam, "y": int(a), "p": float(b)} for a, b in zip(y, p, strict=True)]
    cal = pd.DataFrame(rows).assign(t_base=0.5)
    final, chosen, table = K.choose_thresholds(cal, 0.5)
    assert final["squat"] == 0.5                                         # nothing to gain: the model's cut stays
    assert final["elbow_flexion"] < 0.4                                  # a real shift: its own threshold wins
    assert (chosen[chosen.family == "squat"].t == 0.5).all()
    assert len(table) == 2 and {r["family"] for r in table} == {"squat", "elbow_flexion"}


def test_temperature_scaling_softens_an_overconfident_model():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 3, 300)
    P = np.full((300, 3), 0.005)
    right = rng.random(300) < 0.7                                            # right 70 % of the time, 99 % sure
    guess = np.where(right, y, (y + 1) % 3)
    P[np.arange(300), guess] = 0.99
    T = K.fit_temperature(P, y)
    assert T > 1.5
    oof = pd.DataFrame(P, columns=["p_a", "p_b", "p_c"]).assign(y=np.array(list("abc"))[y], fold=np.arange(300) % 5)
    assert K.nll_multi(K.cross_fit_temperature(oof, list("abc")), list("abc")) < K.nll_multi(oof, list("abc"))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS  {name}")
    print("All tests passed.")
