"""Pre-training the skeleton models on unlabelled reps (docs/models/01_rep_quality.md, step 4).

The network body learns what movement looks like before it sees a label: in every training sequence 15 % of the
frames are hidden (all channels 0, every joint marked "not seen") and the body has to predict the hidden joints'
positions back from the frames around them. Loss: squared error on the hidden frames, only where the joint was
really seen.

Data: the usable reps of the TRAINING people only (rep_unlabelled, split == "train": labelled or not, every view,
mirror copies, KIMORE included), never the test people or MobiPhysio. For the cross-validation every fold gets its
own pre-training WITHOUT that fold's people (so the people a fold is measured on were never seen, not even
unlabelled); the final model's body is pre-trained on all training people.

Batches mix the two ways the models read sequences (whole reps at 64 frames, 2-second windows), so one
pre-trained body serves model A and model B. Augmentation: the joint augmentations of training.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
import torch
from torch import nn

from models.deep import augment as A
from models.deep import joints as JT
from models.deep import nets
from models.deep import sequences as S

HIDE_SHARE = 0.15
EPOCHS = 60
BATCH = 64


class Reconstruct(nn.Module):
    """The network body + a small layer that predicts every joint's x, y in every frame."""

    def __init__(self, arch: str, params: dict):
        super().__init__()
        self.net = nets.build(arch, JT.N_CHANNELS, 1, 0, params)
        d = self.net.d
        self.out = nn.Conv2d(d, 2, 1) if arch == "stgcn" else nn.Linear(d, 2 * JT.V)

    def forward(self, x):                                          # [N, 65, L] -> [N, 2, L, V]
        h = self.net.encode(x)                                     # [N, D, L, V] or [N, D, L, 1]
        if isinstance(self.out, nn.Conv2d):
            return self.out(h)
        n, _, length, _ = h.shape
        return self.out(h.squeeze(-1).transpose(1, 2)).reshape(n, length, 2, JT.V).permute(0, 2, 1, 3)


def hide_frames(x: torch.Tensor, gen: torch.Generator) -> tuple[torch.Tensor, torch.Tensor]:
    """Hide HIDE_SHARE of the frames of every sequence. Returns the input and the hidden frames [N, L]."""
    n, _, length = x.shape
    k = max(1, round(HIDE_SHARE * length))
    scores = torch.rand(n, length, generator=gen, device=x.device)
    hidden = torch.zeros(n, length, dtype=torch.bool, device=x.device)
    hidden.scatter_(1, scores.topk(k, dim=1).indices, True)
    out = x.reshape(n, JT.KINDS, JT.V, length).clone()
    out[:, :4] = out[:, :4].masked_fill(hidden[:, None, None, :], 0.0)
    out[:, 4] = out[:, 4].masked_fill(hidden[:, None, :], 1.0)
    return out.reshape(n, JT.N_CHANNELS, length), hidden


def loss_on_hidden(pred: torch.Tensor, x: torch.Tensor, hidden: torch.Tensor) -> torch.Tensor:
    """Squared error of the predicted x, y on the hidden frames where the joint was really seen."""
    n, _, length = x.shape
    j = x.reshape(n, JT.KINDS, JT.V, length)
    target = j[:, :2].permute(0, 1, 3, 2)                          # [N, 2, L, V]
    seen = (j[:, 4] < 0.5).transpose(1, 2) & hidden[:, :, None]    # [N, L, V]
    err = ((pred - target) ** 2).sum(dim=1)                        # [N, L, V]
    return (err * seen).sum() / seen.sum().clamp(min=1)


def pretrain(arch: str, params: dict, seqs: dict, rows: pd.DataFrame, aug: A.AugConfig, dev: torch.device,
             epochs: int = EPOCHS, seed: int = 0, label: str = "") -> tuple[dict, dict]:
    """The pre-trained body's weights (without the head) and a little history."""
    torch.manual_seed(seed)
    gen = torch.Generator(device=dev).manual_seed(seed)
    x_all, lengths = S.pack([seqs[r] for r in rows.rec_id], "windows")        # long reps keep their middle
    x_all = torch.tensor(np.nan_to_num(x_all), device=dev)
    lengths = torch.tensor(lengths, device=dev)
    model = Reconstruct(arch, params).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=params["lr"], weight_decay=params["weight_decay"])
    n, losses, t0 = len(lengths), [], time.time()
    for epoch in range(epochs):
        model.train()
        order = torch.randperm(n, generator=gen, device=dev)
        total, count = 0.0, 0
        for i in range(0, n, BATCH):
            idx = order[i:i + BATCH]
            if len(idx) < 2:
                continue
            mode = "whole" if (i // BATCH) % 2 == 0 else "windows"
            x, tempo = A.sample(x_all[idx], lengths[idx], mode, True, aug, gen)
            inp, hidden = hide_frames(x, gen)
            loss = loss_on_hidden(model(inp), x, hidden)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total, count = total + loss.item() * len(idx), count + len(idx)
        losses.append(total / max(count, 1))
        if label and (epoch + 1) % 20 == 0:
            print(f"    pre-training {label}: epoch {epoch + 1}/{epochs}, loss {losses[-1]:.4f} "
                  f"({time.time() - t0:.0f} s)", flush=True)
    body = {k: v.detach().cpu() for k, v in model.net.state_dict().items() if not k.startswith("head.")}
    return body, {"epochs": epochs, "first_loss": losses[0], "last_loss": losses[-1], "sequences": n}
