"""Per-frame networks of model F (guide 06) and their training. Both look only at past frames, so they can run on
a live stream:

  CausalTCN  dilated convolutions that see only the past: kernel 3, dilations 1-2-4-8-16 (63 frames, about 2 s at
             30 fps), 64 channels, dropout 0.2, residual connections; one output vector per frame
  GRU        one direction, one layer, hidden 64

An item = {"x": [T, 32] frame channels in real units (models/deep/sequences.py), "y": [T] the per-frame target,
"cond": [K] one-hot extra input (the exercise)}. The values are scaled with the training items' mean and standard
deviation (channels 0-23; the 8 masks stay 0/1), then the one-hot is added to every frame.

Strong training augmentation (guide 06, F1 ladder step 1), in real units, per item: tempo 0.8-1.2x (labels follow),
a random crop of at most CROP frames, Gaussian noise of 0-6 degrees on the 8 angles, half of the items with 0-20 %
of the frames dropped (the previous frame repeated), 30 % with one angle hidden for 10-30 % of the rep; the
angle speeds are computed again from the noisy angles. `phone_noise` is the fixed noise of the noisy test.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

FPS = 30
CROP = 256
VALUES = 24
ANGLE, SPEED, MASK = slice(0, 8), slice(16, 24), slice(24, 32)
TEST_NOISE_DEG = 4.0
TEST_DROP = 0.10


# ---------------------------------------------------------------- networks
class CausalBlock(nn.Module):
    def __init__(self, c_in: int, c_out: int, dilation: int, dropout: float, kernel: int = 3):
        super().__init__()
        self.pad = dilation * (kernel - 1)
        self.conv = nn.Conv1d(c_in, c_out, kernel, dilation=dilation)
        self.drop = nn.Dropout(dropout)
        self.skip = nn.Conv1d(c_in, c_out, 1) if c_in != c_out else nn.Identity()

    def forward(self, x):
        return self.drop(torch.relu(self.conv(F.pad(x, (self.pad, 0))))) + self.skip(x)


class CausalTCN(nn.Module):
    def __init__(self, c_in: int, n_out: int, channels: int = 64, dilations=(1, 2, 4, 8, 16), dropout: float = 0.2):
        super().__init__()
        blocks, c = [], c_in
        for d in dilations:
            blocks.append(CausalBlock(c, channels, d, dropout))
            c = channels
        self.body = nn.Sequential(*blocks)
        self.out = nn.Conv1d(channels, n_out, 1)

    def forward(self, x):                                       # [N, C, L] -> [N, n_out, L]
        return self.out(self.body(x))


class FrameGRU(nn.Module):
    def __init__(self, c_in: int, n_out: int, hidden: int = 64, dropout: float = 0.2):
        super().__init__()
        self.gru = nn.GRU(c_in, hidden, batch_first=True)
        self.drop = nn.Dropout(dropout)
        self.out = nn.Linear(hidden, n_out)

    def forward(self, x):
        h, _ = self.gru(x.transpose(1, 2))
        return self.out(self.drop(h)).transpose(1, 2)


def build(arch: str, c_in: int, n_out: int) -> nn.Module:
    return {"tcn": CausalTCN, "gru": FrameGRU}[arch](c_in, n_out)


# ---------------------------------------------------------------- noise and augmentation (real units)
def speeds_from_angles(x: np.ndarray) -> np.ndarray:
    x = x.copy()
    if len(x) > 1:
        x[1:, SPEED] = np.diff(x[:, ANGLE], axis=0) * FPS
        x[0, SPEED] = x[1, SPEED]
    return x


def drop_frames(x: np.ndarray, share: float, rng: np.random.Generator) -> np.ndarray:
    """Some frames lost: the previous frame is shown again."""
    x = x.copy()
    n = len(x)
    lost = np.flatnonzero(rng.random(n) < share)
    for t in lost[lost > 0]:
        x[t] = x[t - 1]
    return x


def phone_noise(x: np.ndarray, rng: np.random.Generator, deg: float = TEST_NOISE_DEG,
                drop: float = TEST_DROP) -> np.ndarray:
    """The noisy test: angle noise of `deg` degrees in every frame, then `drop` of the frames lost."""
    x = x.copy()
    x[:, ANGLE] = x[:, ANGLE] + rng.normal(0.0, deg, size=x[:, ANGLE].shape)
    x = drop_frames(x, drop, rng)
    return speeds_from_angles(x)


def augment(x: np.ndarray, y: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    n = len(x)
    f = rng.uniform(0.8, 1.2)
    m = max(8, int(round(n / f)))
    idx = np.round(np.linspace(0, n - 1, m)).astype(int)
    x, y = x[idx].copy(), y[idx]
    if len(x) > CROP:
        a = int(rng.integers(0, len(x) - CROP + 1))
        x, y = x[a:a + CROP], y[a:a + CROP]
    x[:, ANGLE] = x[:, ANGLE] + rng.normal(0.0, rng.uniform(0, 6.0), size=x[:, ANGLE].shape)
    if rng.random() < 0.5:
        x = drop_frames(x, rng.uniform(0, 0.2), rng)
    x = speeds_from_angles(x)
    if rng.random() < 0.3:
        c = int(rng.integers(0, 8))
        seg = max(1, int(len(x) * rng.uniform(0.1, 0.3)))
        a = int(rng.integers(0, len(x) - seg + 1))
        x[a:a + seg, c] = np.nan
        x[a:a + seg, 16 + c] = np.nan
        x[a:a + seg, 24 + c] = 1.0
    return x, y


# ---------------------------------------------------------------- scaling and batches
class Scaler:
    def fit(self, items: list[dict]) -> Scaler:
        v = np.concatenate([it["x"][:, :VALUES] for it in items]).astype(np.float64)
        self.mean = np.nan_to_num(np.nanmean(v, axis=0))
        sd = np.nanstd(v, axis=0)
        self.std = np.where(sd > 1e-6, sd, 1.0)
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        out = x.astype(np.float32).copy()
        out[:, :VALUES] = (x[:, :VALUES] - self.mean) / self.std
        return np.nan_to_num(out, nan=0.0)


def make_batch(xs, ys, conds, scaler: Scaler, dev, y_dtype):
    """Pad to the longest; target -1 (multiclass) or NaN (binary) marks padding."""
    n, length = len(xs), max(len(x) for x in xs)
    c_in = xs[0].shape[1] + len(conds[0])
    x = np.zeros((n, c_in, length), dtype=np.float32)
    pad = -1 if y_dtype == torch.long else np.nan
    y = np.full((n, length), pad, dtype=np.float64)
    for i, (xi, yi, ci) in enumerate(zip(xs, ys, conds, strict=True)):
        s = scaler.transform(xi)
        x[i, :s.shape[1], :len(s)] = s.T
        x[i, s.shape[1]:, :len(s)] = np.asarray(ci, dtype=np.float32)[:, None]
        y[i, :len(yi)] = yi
    return torch.tensor(x, device=dev), torch.tensor(y, device=dev).to(y_dtype)


# ---------------------------------------------------------------- training
def loss_of(task: str, logits, y, weight):
    if task == "multiclass":
        return F.cross_entropy(logits, y, weight=weight, ignore_index=-1)
    ok = torch.isfinite(y)
    return F.binary_cross_entropy_with_logits(logits[:, 0][ok], y[ok], pos_weight=weight)


def class_weight(task: str, items: list[dict], n_out: int, dev):
    y = np.concatenate([it["y"] for it in items])
    if task == "multiclass":
        counts = np.bincount(y.astype(int), minlength=n_out).astype(np.float64)
        w = counts.sum() / np.maximum(counts, 1) / n_out
        return torch.tensor(w, dtype=torch.float32, device=dev)
    pos = float(np.nanmean(y))
    return torch.tensor((1 - pos) / max(pos, 1e-6), dtype=torch.float32, device=dev)


def train(arch: str, task: str, n_out: int, fit_items: list[dict], es_items: list[dict], seed: int = 0,
          lr: float = 1e-3, weight_decay: float = 1e-4, batch: int = 32, max_epochs: int = 60, patience: int = 8,
          dev=None):
    dev = dev or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    scaler = Scaler().fit(fit_items)
    y_dtype = torch.long if task == "multiclass" else torch.float32
    c_in = fit_items[0]["x"].shape[1] + len(fit_items[0]["cond"])
    model = build(arch, c_in, n_out).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    weight = class_weight(task, fit_items, n_out, dev)
    es_batches = [make_batch([it["x"] for it in es_items[i:i + 64]], [it["y"] for it in es_items[i:i + 64]],
                             [it["cond"] for it in es_items[i:i + 64]], scaler, dev, y_dtype)
                  for i in range(0, len(es_items), 64)]
    best, best_state, best_epoch, wait = math.inf, None, 0, 0
    for epoch in range(max_epochs):
        model.train()
        order = rng.permutation(len(fit_items))
        for i in range(0, len(order), batch):
            chosen = [fit_items[j] for j in order[i:i + batch]]
            aug = [augment(it["x"], it["y"], rng) for it in chosen]
            x, y = make_batch([a[0] for a in aug], [a[1] for a in aug], [it["cond"] for it in chosen], scaler, dev,
                              y_dtype)
            loss = loss_of(task, model(x), y, weight)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            val = float(np.mean([float(loss_of(task, model(x), y, weight)) for x, y in es_batches]))
        if val < best - 1e-4:
            best, best_state, best_epoch, wait = val, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            wait += 1
            if wait >= patience:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, scaler, {"best_epoch": best_epoch + 1, "epochs": epoch + 1, "es_loss": best}


@torch.no_grad()
def predict(model, scaler: Scaler, xs: list[np.ndarray], conds: list, task: str, chunk: int = 64) -> list[np.ndarray]:
    """Per item: [T, n_out] probabilities (multiclass) or [T] P(1) (binary), over the whole item."""
    dev = next(model.parameters()).device
    out = []
    for i in range(0, len(xs), chunk):
        x, _ = make_batch(xs[i:i + chunk], [np.zeros(len(a)) for a in xs[i:i + chunk]], conds[i:i + chunk], scaler,
                          dev, torch.float32)
        logits = model(x)
        p = torch.softmax(logits, dim=1) if task == "multiclass" else torch.sigmoid(logits[:, 0])
        p = p.cpu().numpy()
        for j, a in enumerate(xs[i:i + chunk]):
            out.append(p[j, :, :len(a)].T if task == "multiclass" else p[j, :len(a)])
    return out
