"""The sequence steps of model E (guide 05 §5, steps 3 and 4). Higher score = less normal, like detectors.py.

  AutoEncoder   step 3: one network for the 6 app exercises (the exercise is an input of the encoder and the
                decoder). A rep (the whole rep resampled to 64 frames, the 32 channels of models/deep/sequences.py)
                is squeezed through 16 numbers and rebuilt. Trained on NORMAL reps only, with light augmentation
                (tempo +-10 %, uneven speed, noise 0.02 on the scaled values; no hidden joints: a missing limb has to
                look unusual). Score = the rebuild error: squared error of the angle and speed channels where the
                angle is reliable, of the 8 trunk channels everywhere, and of the 8 "was missing" masks (so a limb
                that disappears is unusual although its values are not measured).
  Embedder      step 4: the body of model A's 1D-CNN (phase 4's chosen settings), trained on the labelled reps
                of the training people (correct and incorrect); a rep's embedding = the average and the maximum
                over time of the last block (256 numbers). The Mahalanobis detector of step 1 is then fitted on the
                normal reps' embeddings, per exercise.

Early stopping uses the people of one training fold (models.deep.train.split_for_early_stopping), so the
validation people are never seen.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pandas as pd
import torch
from torch import nn

from models.common import data as D
from models.deep import augment as A
from models.deep import train as TR

APP = list(D.APP_EXERCISES)
BOTTLENECK = 16
AE_PARAMS = {"channels": 64, "lr": 1e-3, "weight_decay": 1e-4, "dropout": 0.1}
AE_AUG = A.AugConfig(crop=0.05, tempo=0.10, jitter=0.10, noise=0.0, hide_p=0.0, mirror_p=0.0)
AE_NOISE = 0.02                    # added to the scaled values of the input; the target is without it
AE_EPOCHS, AE_PATIENCE, AE_BATCH = 200, 20, 64
ANGLE, TRUNK, SPEED, MASK = slice(0, 8), slice(8, 16), slice(16, 24), slice(24, 32)

# model A's chosen 1D-CNN of phase 4 (models/artifacts/quality_deep/final.json)
A_PARAMS = {"channels": 128, "kernel": 5, "dropout": 0.1115960183966365, "lr": 0.0003559480082801,
            "weight_decay": 0.0002243617940206}


def ae_setup() -> TR.Setup:
    return TR.Setup(task="binary", mode="whole", target="y0", categorical={"family": APP}, aug=AE_AUG)


class AutoEncoder(nn.Module):
    """[N, 32, 64] + exercise one-hot [N, 6] -> [N, 32, 64]; 64 -> 32 -> 16 -> 8 frames -> 16 numbers."""

    def __init__(self, c_in: int = 32, n_cond: int = len(APP), channels: int = 64, bottleneck: int = BOTTLENECK,
                 dropout: float = 0.1):
        super().__init__()
        c = channels

        def down(a, b):
            return nn.Sequential(nn.Conv1d(a, b, 5, stride=2, padding=2), nn.BatchNorm1d(b), nn.ReLU(),
                                 nn.Dropout(dropout))

        def up(a, b):
            return nn.Sequential(nn.ConvTranspose1d(a, b, 4, stride=2, padding=1), nn.BatchNorm1d(b), nn.ReLU())

        self.enc = nn.Sequential(down(c_in + n_cond, c), down(c, c), down(c, c))
        self.to_code = nn.Linear(c * 8, bottleneck)
        self.from_code = nn.Linear(bottleneck + n_cond, c * 8)
        self.dec = nn.Sequential(up(c, c), up(c, c), up(c, c), nn.Conv1d(c, c_in, 5, padding=2))
        self.c = c

    def forward(self, x, cond):
        n, _, length = x.shape
        h = self.enc(torch.cat([x, cond[:, :, None].expand(-1, -1, length)], dim=1))
        code = self.to_code(h.flatten(1))
        h = self.from_code(torch.cat([code, cond], dim=1)).reshape(n, self.c, 8)
        return self.dec(h)


def rebuild_error(x: torch.Tensor, out: torch.Tensor) -> torch.Tensor:
    """Per-rep error [N] (see the module text). x is the scaled input, out the network's output."""
    ok = 1 - x[:, MASK]                                                   # 1 where the angle is reliable
    e = (out - x) ** 2
    angle = (e[:, ANGLE] * ok).sum(dim=(1, 2)) + (e[:, SPEED] * ok).sum(dim=(1, 2))
    trunk = e[:, TRUNK].sum(dim=(1, 2))
    mask = e[:, MASK].sum(dim=(1, 2))
    n_values = 2 * ok.sum(dim=(1, 2)) + 8 * x.shape[2]
    return (angle + trunk) / n_values.clamp(min=1) + mask / (8 * x.shape[2])


class AEScorer:
    """Fitted on normal rows (column `rec_id` = the key of the sequence in `seqs`, `family`)."""

    def __init__(self, seeds=(0, 1, 2), params: dict = AE_PARAMS):
        self.seeds, self.params = seeds, params

    def fit(self, train: pd.DataFrame, seqs: dict) -> AEScorer:
        dev = TR.device()
        s = ae_setup()
        train = train.assign(y0=0.0)
        fit_rows, es_rows = TR.split_for_early_stopping(train)
        self.prep = TR.Prepared(s, seqs, fit_rows, dev)
        fit, es = self.prep.batch(fit_rows), self.prep.batch(es_rows)
        self.models, self.history = [], []
        for seed in self.seeds:
            m, h = self._train(fit, es, seed)
            self.models.append(m)
            self.history.append(h)
        return self

    def _inputs(self, b: TR.Batch, train: bool, gen=None) -> torch.Tensor:
        x, _ = A.sample(b.x, b.lengths, "whole", train, AE_AUG, gen, self.prep.stats)
        return x

    def _train(self, fit: TR.Batch, es: TR.Batch, seed: int):
        p, dev = self.params, self.prep.dev
        torch.manual_seed(seed)
        gen = torch.Generator(device=dev).manual_seed(seed)
        model = AutoEncoder(channels=p["channels"], dropout=p["dropout"]).to(dev)
        opt = torch.optim.AdamW(model.parameters(), lr=p["lr"], weight_decay=p["weight_decay"])
        sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, factor=0.5, patience=5)
        x_es = self._inputs(es, False)
        best, best_state, best_epoch, wait = math.inf, None, 0, 0
        n = len(fit.y)
        for epoch in range(AE_EPOCHS):
            model.train()
            order = torch.randperm(n, generator=gen, device=dev)
            for i in range(0, n, AE_BATCH):
                idx = order[i:i + AE_BATCH]
                if len(idx) < 2:
                    continue
                b = fit.take(idx)
                target = self._inputs(b, True, gen)                 # tempo, crop, uneven speed (no noise)
                noisy = target.clone()
                noisy[:, :24] += AE_NOISE * torch.randn(noisy[:, :24].shape, generator=gen, device=dev)
                loss = rebuild_error(target, model(noisy, b.cats)).mean()
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
            model.eval()
            with torch.no_grad():
                val = float(rebuild_error(x_es, model(x_es, es.cats)).mean())
            sched.step(val)
            if val < best - 1e-5:
                best, best_state, best_epoch, wait = val, copy.deepcopy(model.state_dict()), epoch, 0
            else:
                wait += 1
                if wait >= AE_PATIENCE:
                    break
        model.load_state_dict(best_state)
        model.eval()
        return model, {"best_epoch": best_epoch + 1, "epochs": epoch + 1, "es_error": best}

    @torch.no_grad()
    def score(self, rows: pd.DataFrame, chunk: int = 2048) -> np.ndarray:
        out = []
        rows = rows.assign(y0=0.0)
        for i in range(0, len(rows), chunk):
            b = self.prep.batch(rows.iloc[i:i + chunk])
            x = self._inputs(b, False)
            out.append(np.mean([rebuild_error(x, m(x, b.cats)).cpu().numpy() for m in self.models], axis=0))
        return np.concatenate(out) if out else np.zeros(0)


# ---------------------------------------------------------------- step 4: model A's learned space
class Embedder:
    """Model A's 1D-CNN trained on the labelled training rows; embed() = its body's average + maximum over time."""

    def __init__(self, setup: TR.Setup, seeds=(0,), params: dict = A_PARAMS):
        self.setup, self.seeds, self.params = setup, seeds, params

    def fit(self, labelled: pd.DataFrame, seqs: dict) -> Embedder:
        self.prep, self.models, self.history = TR.fit_models("tcn", self.params, self.setup, seqs, labelled,
                                                             self.seeds)
        for m in self.models:
            m.eval()
        return self

    @torch.no_grad()
    def embed(self, rows: pd.DataFrame, chunk: int = 2048) -> np.ndarray:
        out = []
        for i in range(0, len(rows), chunk):
            sub = rows.iloc[i:i + chunk]
            b = self.prep.batch(sub, np.ones(len(sub)))
            x, _ = A.sample(b.x, b.lengths, "whole", False, self.setup.aug)
            parts = []
            for m in self.models:
                h = m.body(x)
                parts.append(torch.cat([h.mean(dim=2), h.amax(dim=2)], dim=1).cpu().numpy())
            out.append(np.mean(parts, axis=0))
        return np.concatenate(out).astype(np.float64) if out else np.zeros((0, 2 * self.params["channels"]))


