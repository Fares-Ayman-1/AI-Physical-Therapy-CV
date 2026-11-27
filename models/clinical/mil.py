"""D-3: the multiple-instance model (docs/models/04_clinical_score.md, step 3).

Every rep of a set goes through a small rep encoder (2 layers on the rep's summaries + duration + the
exercise); attention pooling weighs the reps; one output: the set's TS. Trained with AdamW (1e-3), dropout,
early stopping on the training fold after the validation fold (as the deep models), and reps dropped at
random from every set while training (0-30 %). The score is learned standardised (training mean and sd)
and turned back into TS points. Small enough for the CPU.
"""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd
import torch
from torch import nn

from models.common import data as D
from models.deep.train import split_for_early_stopping

from .sets import EXERCISES

MAX_EPOCHS = 300
PATIENCE = 30
SEEDS = (0, 1, 2)


class RepScaler:
    """Median imputation + standardisation of the rep inputs, fitted on the training reps."""

    def fit(self, x: np.ndarray) -> RepScaler:
        self.median = np.nanmedian(x, axis=0)
        self.median = np.where(np.isnan(self.median), 0.0, self.median)
        filled = np.where(np.isnan(x), self.median, x)
        self.mean, self.std = filled.mean(axis=0), filled.std(axis=0)
        self.std[self.std < 1e-9] = 1.0
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        filled = np.where(np.isnan(x), self.median, x)
        return ((filled - self.mean) / self.std).astype(np.float32)


def rep_columns(reps: pd.DataFrame) -> list[str]:
    cols = D.summary_columns(reps) + ["duration_s"]
    D.check_inputs(cols)
    return cols


def bags(sets: pd.DataFrame, reps: pd.DataFrame, cols: list[str], scaler: RepScaler, max_reps: int):
    """[N, R, F] rep inputs, [N, R] mask of real reps, [N, E] exercise one-hot (sets in the order given)."""
    by_set = {k: g for k, g in reps.groupby("set_id")}
    n, f = len(sets), len(cols)
    x = np.zeros((n, max_reps, f), dtype=np.float32)
    mask = np.zeros((n, max_reps), dtype=bool)
    for i, sid in enumerate(sets.set_id):
        g = by_set[sid].head(max_reps)
        x[i, :len(g)] = scaler.transform(g[cols].to_numpy(dtype=float))
        mask[i, :len(g)] = True
    ex = np.stack([(sets.exercise == e).to_numpy() for e in EXERCISES], axis=1).astype(np.float32)
    return torch.tensor(x), torch.tensor(mask), torch.tensor(ex)


class SetModel(nn.Module):
    def __init__(self, n_in: int, n_ex: int, hidden: int, dropout: float):
        super().__init__()
        self.enc = nn.Sequential(nn.Linear(n_in + n_ex, hidden), nn.ReLU(), nn.Dropout(dropout),
                                 nn.Linear(hidden, hidden), nn.ReLU())
        self.att = nn.Sequential(nn.Linear(hidden, hidden // 2), nn.Tanh(), nn.Linear(hidden // 2, 1))
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(hidden + n_ex, 1))

    def forward(self, x, mask, ex):                                  # [N, R, F], [N, R], [N, E] -> [N]
        r = x.shape[1]
        h = self.enc(torch.cat([x, ex[:, None, :].expand(-1, r, -1)], dim=2))
        a = self.att(h).squeeze(-1).masked_fill(~mask, float("-inf"))
        w = torch.softmax(a, dim=1)
        pooled = (w[:, :, None] * h).sum(dim=1)
        return self.head(torch.cat([pooled, ex], dim=1)).squeeze(-1)

    def weights(self, x, mask, ex):
        """The attention weight of every rep (for checking what the model looks at)."""
        r = x.shape[1]
        h = self.enc(torch.cat([x, ex[:, None, :].expand(-1, r, -1)], dim=2))
        return torch.softmax(self.att(h).squeeze(-1).masked_fill(~mask, float("-inf")), dim=1)


def drop_reps(mask: torch.Tensor, share: float, gen: torch.Generator) -> torch.Tensor:
    """Hide each real rep with probability `share`; every set keeps at least one rep."""
    if share <= 0:
        return mask
    keep = (torch.rand(mask.shape, generator=gen) >= share) & mask
    empty = ~keep.any(dim=1)
    if empty.any():
        first = mask.float().argmax(dim=1)
        keep[empty, first[empty]] = True
    return keep


def train_one(params: dict, data: tuple, es: tuple, y: torch.Tensor, y_es: torch.Tensor, seed: int):
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    x, mask, ex = data
    model = SetModel(x.shape[2], ex.shape[1], params["hidden"], params["dropout"])
    opt = torch.optim.AdamW(model.parameters(), lr=params["lr"], weight_decay=params["weight_decay"])
    best, best_state, best_epoch, wait = np.inf, None, 0, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        m = drop_reps(mask, params["rep_drop"], gen)
        loss = ((model(x, m, ex) - y) ** 2).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        model.eval()
        with torch.no_grad():
            val = float(((model(*es) - y_es) ** 2).mean())
        if val < best - 1e-5:
            best, best_state, best_epoch, wait = val, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            wait += 1
            if wait >= PATIENCE:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, {"best_epoch": best_epoch + 1, "epochs": epoch + 1}


def fit(params: dict, train: pd.DataFrame, reps: pd.DataFrame, seeds=SEEDS, target: str = "score"):
    """The models of every seed, fitted on `train` sets (early stopping on one of its folds)."""
    torch.set_num_threads(4)
    cols = rep_columns(reps)
    fit_sets, es_sets = split_for_early_stopping(train)
    r_fit = reps[reps.set_id.isin(fit_sets.set_id)]
    scaler = RepScaler().fit(r_fit[cols].to_numpy(dtype=float))
    max_reps = int(reps.groupby("set_id").size().max())
    mu, sd = float(fit_sets[target].mean()), float(fit_sets[target].std() or 1.0)
    data = bags(fit_sets, reps, cols, scaler, max_reps)
    es = bags(es_sets, reps, cols, scaler, max_reps)
    y = torch.tensor(((fit_sets[target] - mu) / sd).to_numpy(), dtype=torch.float32)
    y_es = torch.tensor(((es_sets[target] - mu) / sd).to_numpy(), dtype=torch.float32)
    runs = [train_one(params, data, es, y, y_es, s) for s in seeds]
    return {"models": [m for m, _ in runs], "history": [h for _, h in runs], "scaler": scaler, "cols": cols,
            "max_reps": max_reps, "mu": mu, "sd": sd}


def predict(fitted: dict, sets: pd.DataFrame, reps: pd.DataFrame) -> np.ndarray:
    b = bags(sets, reps, fitted["cols"], fitted["scaler"], fitted["max_reps"])
    with torch.no_grad():
        z = np.mean([m(*b).numpy() for m in fitted["models"]], axis=0)
    return z * fitted["sd"] + fitted["mu"]


def fit_predict(params: dict, reps: pd.DataFrame, seeds=SEEDS, log: list | None = None):
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        f = fit(params, train, reps, seeds)
        if log is not None:
            log.extend(f["history"])
        return predict(f, val, reps)
    return fp
