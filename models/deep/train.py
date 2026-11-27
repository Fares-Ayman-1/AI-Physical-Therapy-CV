"""Training the deep models with the person-grouped folds (docs/models/00_foundations.md, sections 6 and 8).

    fp = fit_predict(arch, params, task=..., mode=..., target=..., seqs=...)   # for models.common.cv

Inside one fit_predict(train, val):
  - early stopping needs its own people: of the 4 training folds, the next one after the validation fold is
    held out for early stopping (its measured rows); the model trains on the other 3 folds
  - the scaler, the duration scale and the weights are fitted on those 3 folds only
  - every repetition and every class weigh the same in the loss (models.common.prep.sample_weights)
  - AdamW, batch 64, at most 100 epochs, stop after 15 epochs without a better early-stopping loss, learning
    rate halved after 5 epochs without progress; the best epoch's weights are kept
  - with several seeds, the probabilities of the seeds are averaged
  - joint sequences (Setup.input = "joints", phase 6) are not scaled (torso units already); a pre-trained body
    (models/deep/pretrain.py, one per validation fold) can be the starting point, with a smaller learning rate
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

from models.common.prep import sample_weights
from models.deep import augment as A
from models.deep import joints as JT
from models.deep import nets
from models.deep import sequences as S

N_FOLDS = 5


def device() -> torch.device:
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


@dataclass
class Batch:
    x: torch.Tensor                     # [N, 32, L] scaled
    lengths: torch.Tensor               # [N]
    y: torch.Tensor                     # [N] float (binary) or long (classes)
    w: torch.Tensor                     # [N] training weights
    log_duration: torch.Tensor | None   # [N] raw log(duration in s), model A
    cats: torch.Tensor | None           # [N, K] one-hot exercise + camera, model A

    def take(self, idx):
        return Batch(self.x[idx], self.lengths[idx], self.y[idx], self.w[idx],
                     None if self.log_duration is None else self.log_duration[idx],
                     None if self.cats is None else self.cats[idx])


@dataclass
class Setup:
    task: str                            # "binary" or "multiclass"
    mode: str                            # "whole" (model A) or "windows" (model B)
    target: str
    classes: list = field(default_factory=list)
    categorical: dict = field(default_factory=dict)      # column -> list of values (one-hot extras)
    use_duration: bool = False
    aug: A.AugConfig = field(default_factory=A.AugConfig)
    label_smoothing: float = 0.0
    max_epochs: int = 100
    patience: int = 15
    batch: int = 64
    input: str = "features"             # "features" (32 frame channels) or "joints" (65 joint channels)

    @property
    def n_out(self):
        return 1 if self.task == "binary" else len(self.classes)

    @property
    def n_extra(self):
        return int(self.use_duration) + sum(len(v) for v in self.categorical.values())


class Prepared:
    """Scaler, duration scale and one-hot layout fitted on the training rows; turns rows into a Batch."""

    def __init__(self, setup: Setup, seqs: dict, fit_rows: pd.DataFrame, dev: torch.device):
        self.setup, self.seqs, self.dev = setup, seqs, dev
        if setup.input == "joints":
            self.n_channels = JT.N_CHANNELS
            self.scaler = Unscaled()
            mean, std = np.zeros(JT.N_CHANNELS, np.float32), np.ones(JT.N_CHANNELS, np.float32)
        else:
            self.n_channels = S.N_CHANNELS
            x, lengths = S.pack([seqs[r] for r in fit_rows.rec_id], setup.mode)
            self.scaler = S.Scaler().fit(x, lengths)
            mean = np.concatenate([self.scaler.mean, np.zeros(8)]).astype(np.float32)
            std = np.concatenate([self.scaler.std, np.ones(8)]).astype(np.float32)
        self.stats = (torch.tensor(mean, device=dev), torch.tensor(std, device=dev))
        if setup.use_duration:
            d = np.log(fit_rows.duration_s.clip(lower=0.1).to_numpy())
            self.dur = (float(d.mean()), float(d.std() or 1.0))

    def batch(self, rows: pd.DataFrame, weights: np.ndarray | None = None) -> Batch:
        s = self.setup
        x, lengths = S.pack([self.seqs[r] for r in rows.rec_id], s.mode)
        y = (torch.tensor(rows[s.target].astype(float).to_numpy(), dtype=torch.float32) if s.task == "binary" else
             torch.tensor(rows[s.target].map({c: i for i, c in enumerate(s.classes)}).to_numpy(), dtype=torch.long))
        w = weights if weights is not None else np.ones(len(rows))
        log_d = (torch.tensor(np.log(rows.duration_s.clip(lower=0.1).to_numpy()), dtype=torch.float32, device=self.dev)
                 if s.use_duration else None)
        cats = None
        if s.categorical:
            parts = [np.stack([(rows[c] == v).to_numpy() for v in values], axis=1)
                     for c, values in s.categorical.items()]
            cats = torch.tensor(np.concatenate(parts, axis=1).astype(np.float32), device=self.dev)
        return Batch(torch.tensor(self.scaler.transform(x), device=self.dev), torch.tensor(lengths, device=self.dev),
                     y.to(self.dev), torch.tensor(w, dtype=torch.float32, device=self.dev), log_d, cats)

    def extra(self, b: Batch, tempo: torch.Tensor | None):
        parts = []
        if b.log_duration is not None:
            log_d = b.log_duration + (torch.log(tempo) if tempo is not None else 0)
            parts.append(((log_d - self.dur[0]) / self.dur[1])[:, None])
        if b.cats is not None:
            parts.append(b.cats)
        return torch.cat(parts, dim=1) if parts else None


class Unscaled:
    """Joint sequences are in torso units already: nothing to fit, missing values were filled (joints.py)."""
    mean, std = None, None

    def transform(self, x: np.ndarray) -> np.ndarray:
        return np.nan_to_num(x, nan=0.0, copy=False)             # in place: x is a fresh pack, saves a copy


SKELETON = ("stgcn", "transformer")


def loss_fn(setup: Setup, logits, y, w):
    if setup.task == "binary":
        loss = F.binary_cross_entropy_with_logits(logits.squeeze(1), y, reduction="none")
    else:
        loss = F.cross_entropy(logits, y, reduction="none", label_smoothing=setup.label_smoothing)
    return (loss * w).sum() / w.sum()


def probabilities(setup: Setup, logits) -> np.ndarray:
    if setup.task == "binary":
        return torch.sigmoid(logits.squeeze(1)).cpu().numpy()
    return torch.softmax(logits, dim=1).cpu().numpy()


@torch.no_grad()
def predict(model, prep: Prepared, b: Batch, chunk: int = 1024) -> np.ndarray:
    model.eval()
    out = []
    for i in range(0, len(b.y), chunk):
        sub = b.take(slice(i, i + chunk))
        x, _ = A.sample(sub.x, sub.lengths, prep.setup.mode, False, prep.setup.aug)
        out.append(probabilities(prep.setup, model(x, prep.extra(sub, None))))
    return np.concatenate(out)


@torch.no_grad()
def eval_loss(model, prep: Prepared, b: Batch, chunk: int = 1024) -> float:
    model.eval()
    total, weight = 0.0, 0.0
    for i in range(0, len(b.y), chunk):
        sub = b.take(slice(i, i + chunk))
        x, _ = A.sample(sub.x, sub.lengths, prep.setup.mode, False, prep.setup.aug)
        total += float(loss_fn(prep.setup, model(x, prep.extra(sub, None)), sub.y, sub.w)) * float(sub.w.sum())
        weight += float(sub.w.sum())
    return total / weight


def train_one(arch: str, params: dict, prep: Prepared, fit: Batch, es: Batch, seed: int, init: dict | None = None,
              lr_factor: float = 1.0):
    """init: pre-trained weights of the network body (the head starts fresh); lr_factor < 1 for fine-tuning."""
    s = prep.setup
    torch.manual_seed(seed)
    gen = torch.Generator(device=prep.dev).manual_seed(seed)
    model = nets.build(arch, prep.n_channels, s.n_out, s.n_extra, params).to(prep.dev)
    if init is not None:
        missing, unexpected = model.load_state_dict(init, strict=False)
        if unexpected or any(not k.startswith("head.") for k in missing):
            raise ValueError(f"pre-trained weights do not fit: missing {missing}, unexpected {unexpected}")
    opt = torch.optim.AdamW(model.parameters(), lr=params["lr"] * lr_factor, weight_decay=params["weight_decay"])
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, factor=0.5, patience=5)
    best, best_state, best_epoch, wait = math.inf, None, 0, 0
    n = len(fit.y)
    for epoch in range(s.max_epochs):
        model.train()
        order = torch.randperm(n, generator=gen, device=prep.dev)
        for i in range(0, n, s.batch):
            idx = order[i:i + s.batch]
            if len(idx) < 2:                                     # batch norm needs 2 or more
                continue
            b = fit.take(idx)
            x, tempo = A.sample(b.x, b.lengths, s.mode, True, s.aug, gen, prep.stats)
            loss = loss_fn(s, model(x, prep.extra(b, tempo if s.mode == "whole" else None)), b.y, b.w)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            if arch in SKELETON:                                 # attention and graph layers: keep steps small
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        val = eval_loss(model, prep, es)
        sched.step(val)
        if val < best - 1e-4:
            best, best_state, best_epoch, wait = val, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            wait += 1
            if wait >= s.patience:
                break
    model.load_state_dict(best_state)
    return model, {"best_epoch": best_epoch + 1, "epochs": epoch + 1, "es_loss": best}


def split_for_early_stopping(train: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The training fold after the (missing) validation fold holds the early-stopping people."""
    present = set(train.fold.dropna().astype(int))
    missing = [k for k in range(N_FOLDS) if k not in present]
    inner = (missing[0] + 1) % N_FOLDS if missing else 0
    while inner not in present:
        inner = (inner + 1) % N_FOLDS
    return train[train.fold != inner], train[(train.fold == inner) & train.measured]


def validation_fold(train: pd.DataFrame) -> int | str:
    """The fold left out of `train` (the one being measured), or "all" when every fold is in it (final model)."""
    present = set(train.fold.dropna().astype(int))
    missing = [k for k in range(N_FOLDS) if k not in present]
    return missing[0] if missing else "all"


def fit_models(arch: str, params: dict, setup: Setup, seqs: dict, train: pd.DataFrame, seeds=(0,),
               pretrained: dict | None = None, lr_factor: float = 1.0):
    """pretrained: {validation fold or "all": body weights}, made without the people of that fold."""
    dev = device()
    fit_rows, es_rows = split_for_early_stopping(train)
    prep = Prepared(setup, seqs, fit_rows, dev)
    fit = prep.batch(fit_rows, sample_weights(fit_rows, setup.target))
    es = prep.batch(es_rows, sample_weights(es_rows, setup.target))
    init = pretrained[validation_fold(train)] if pretrained else None
    runs = [train_one(arch, params, prep, fit, es, seed, init, lr_factor) for seed in seeds]
    return prep, [m for m, _ in runs], [h for _, h in runs]


def fit_predict(arch: str, params: dict, setup: Setup, seqs: dict, seeds=(0,), log: list | None = None,
                pretrained: dict | None = None, lr_factor: float = 1.0):
    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        prep, models, hist = fit_models(arch, params, setup, seqs, train, seeds, pretrained, lr_factor)
        vb = prep.batch(val)
        if log is not None:
            log.extend(hist)
        return np.mean([predict(m, prep, vb) for m in models], axis=0)
    return fp
