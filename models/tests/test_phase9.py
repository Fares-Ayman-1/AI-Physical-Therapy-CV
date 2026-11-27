"""
Tests for phase 9: model E's sequence steps (the autoencoder's error), model F's rule phase labels, the causal
per-frame networks and the timing measures.

    python -m pytest models/tests        (or)        python models/tests/test_phase9.py
"""
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from models.confidence import sequence as SE  # noqa: E402
from models.phases import framenets as FN  # noqa: E402
from models.phases import labels as LB  # noqa: E402
from models.phases import timing as TM  # noqa: E402


def rep_angle(rest=20, going=30, hold=20, back=30, rest2=20, a0=170.0, a1=90.0):
    return np.r_[np.full(rest, a0), np.linspace(a0, a1, going), np.full(hold, a1), np.linspace(a1, a0, back),
                 np.full(rest2, a0)]


def test_rule_labels_follow_the_movement():
    lab = LB.rule_labels(rep_angle())
    runs = [int(lab[0])] + [int(b) for a, b in zip(lab[:-1], lab[1:], strict=True) if a != b]
    assert runs == [LB.REST, LB.GOING, LB.HOLD, LB.RETURNING, LB.REST]
    assert LB.changes(lab) == 4
    b1, b2, b3 = LB.borders(lab)
    assert 18 <= b1 <= 23 and 45 <= b2 <= 52 and 97 <= b3 <= 103


def test_rule_labels_need_a_movement():
    assert LB.rule_labels(np.full(80, 120.0) + np.random.default_rng(0).normal(0, 1, 80)) is None


def test_main_channel_is_the_side_that_moves():
    x = np.zeros((120, 32), dtype=np.float32)
    x[:, LB.ANGLES.index("knee_left")] = 170
    x[:, LB.ANGLES.index("knee_right")] = rep_angle()
    assert LB.main_channel(x, "squat") == LB.ANGLES.index("knee_right")
    x[:, 24 + LB.ANGLES.index("knee_right")] = 1.0                 # right knee not reliable
    assert LB.main_channel(x, "squat") == LB.ANGLES.index("knee_left")


def test_frame_networks_do_not_see_the_future():
    torch.manual_seed(0)
    for arch in ("tcn", "gru"):
        net = FN.build(arch, 10, 4).eval()
        x = torch.randn(1, 10, 50)
        y = x.clone()
        y[:, :, 30:] = torch.randn(1, 10, 20)
        with torch.no_grad():
            a, b = net(x), net(y)
        assert torch.allclose(a[:, :, :30], b[:, :, :30], atol=1e-6)
        assert not torch.allclose(a[:, :, 30:], b[:, :, 30:])


def test_phone_noise_is_fixed_and_recomputes_speeds():
    x = np.zeros((40, 32))
    x[:, 0] = np.linspace(0, 39, 40)
    a = FN.phone_noise(x, np.random.default_rng(1))
    b = FN.phone_noise(x, np.random.default_rng(1))
    assert np.array_equal(a, b)
    assert np.allclose(a[1:, 16], np.diff(a[:, 0]) * FN.FPS)


def test_autoencoder_error_counts_masks_not_hidden_values():
    x = torch.zeros(2, 32, 64)
    x[1, 24] = 1.0                                                  # angle 0 missing in rep 1
    out = x.clone()
    out[:, 0] = 5.0                                                 # a wrong angle 0
    e = SE.rebuild_error(x, out)
    assert e[0] > 0 and torch.isclose(e[1], torch.tensor(0.0))     # hidden in rep 1: not counted
    out2 = x.clone()
    out2[1, 24] = 0.0                                               # the mask itself rebuilt wrong
    assert SE.rebuild_error(x, out2)[1] > 0
    net = SE.AutoEncoder()
    assert net(torch.randn(3, 32, 64), torch.eye(6)[:3]).shape == (3, 32, 64)


def test_timing_measures():
    y = TM.frame_labels([[1.0, 2.0]], 90)
    assert y.sum() == 31 and y[30] == 1 and y[29] == 0
    t = y > 0
    assert TM.iou(t, t) == 1.0 and TM.start_error(t, t) == 0.0
    p = np.zeros(90, bool)
    p[45:75] = True
    assert np.isclose(TM.iou(t, p), 16 / 45)
    assert np.isclose(TM.start_error(t, p), 0.5)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
