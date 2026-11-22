"""The two deep models of the guide (docs/models/01_rep_quality.md, step 3), small on purpose (the data is small).

  TCN   4 convolution blocks (dilation 1-2-4-8, batch norm, ReLU, dropout, residual connections), then
        average + max pooling over time
  GRU   a 2-layer bidirectional GRU with attention pooling over time
Both end in the same head: the pooled sequence + the extra inputs (model A: duration, exercise, camera view)
-> a 64-unit layer -> the outputs (1 logit for model A, 7 for model B).
"""
from __future__ import annotations

import torch
from torch import nn


class Block(nn.Module):
    def __init__(self, c_in: int, c_out: int, kernel: int, dilation: int, dropout: float):
        super().__init__()
        pad = dilation * (kernel - 1) // 2
        self.conv = nn.Conv1d(c_in, c_out, kernel, padding=pad, dilation=dilation)
        self.norm = nn.BatchNorm1d(c_out)
        self.drop = nn.Dropout(dropout)
        self.skip = nn.Conv1d(c_in, c_out, 1) if c_in != c_out else nn.Identity()

    def forward(self, x):
        return self.drop(torch.relu(self.norm(self.conv(x)))) + self.skip(x)


class Head(nn.Module):
    def __init__(self, d_seq: int, n_extra: int, n_out: int, dropout: float):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(d_seq + n_extra, 64), nn.ReLU(), nn.Dropout(dropout), nn.Linear(64, n_out))

    def forward(self, pooled, extra):
        return self.net(torch.cat([pooled, extra], dim=1) if extra is not None and extra.shape[1] else pooled)


class TCN(nn.Module):
    def __init__(self, c_in: int, n_out: int, n_extra: int = 0, channels: int = 64, kernel: int = 5,
                 dropout: float = 0.2):
        super().__init__()
        layers, c = [], c_in
        for d in (1, 2, 4, 8):
            layers.append(Block(c, channels, kernel, d, dropout))
            c = channels
        self.body = nn.Sequential(*layers)
        self.head = Head(2 * channels, n_extra, n_out, dropout)

    def forward(self, x, extra=None):
        h = self.body(x)
        return self.head(torch.cat([h.mean(dim=2), h.amax(dim=2)], dim=1), extra)


class GRUNet(nn.Module):
    def __init__(self, c_in: int, n_out: int, n_extra: int = 0, hidden: int = 64, dropout: float = 0.2):
        super().__init__()
        self.gru = nn.GRU(c_in, hidden, num_layers=2, batch_first=True, bidirectional=True, dropout=dropout)
        self.attn = nn.Linear(2 * hidden, 1)
        self.head = Head(2 * hidden, n_extra, n_out, dropout)

    def forward(self, x, extra=None):
        h, _ = self.gru(x.transpose(1, 2))                      # [N, L, 2H]
        a = torch.softmax(self.attn(h).squeeze(-1), dim=1)       # attention over time
        return self.head((h * a.unsqueeze(-1)).sum(dim=1), extra)


def build(arch: str, c_in: int, n_out: int, n_extra: int, params: dict) -> nn.Module:
    if arch == "tcn":
        return TCN(c_in, n_out, n_extra, params["channels"], params["kernel"], params["dropout"])
    if arch == "gru":
        return GRUNet(c_in, n_out, n_extra, params["hidden"], params["dropout"])
    raise ValueError(arch)


def n_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
