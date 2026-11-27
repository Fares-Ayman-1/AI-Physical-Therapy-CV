"""The two deep models of the guide (docs/models/01_rep_quality.md, step 3), small on purpose (the data is small).

  TCN   4 convolution blocks (dilation 1-2-4-8, batch norm, ReLU, dropout, residual connections), then
        average + max pooling over time
  GRU   a 2-layer bidirectional GRU with attention pooling over time
Both end in the same head: the pooled sequence + the extra inputs (model A: duration, exercise, camera view)
-> a 64-unit layer -> the outputs (1 logit for model A, 7 for model B).

The skeleton models of step 4 (phase 6) read the 65 joint channels (models/deep/joints.py):
  STGCN        spatial-temporal graph network: 4 blocks (graph convolution over the 13 joints with the guide's
               edges and a learned weight per edge, then a temporal convolution), channels 32-32-64-64; the bones
               (each joint minus its parent) are 2 more input channels; average + max pooling (a movement of one
               joint must not be averaged away over the 13)
  Transformer  every frame (all joints) -> a 64-number token; a class token and a learned position code; 2-4
               encoder layers with 4 heads and a 128-unit feed-forward part
Both have encode(x) -> per-frame features, used by the masked-frame pre-training (models/deep/pretrain.py).
"""
from __future__ import annotations

import torch
from torch import nn

from models.deep import joints as JT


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


class GraphBlock(nn.Module):
    """Graph convolution over the joints (A, with a learned weight per edge), then a temporal convolution."""

    def __init__(self, c_in: int, c_out: int, adjacency: torch.Tensor, kernel: int, dropout: float):
        super().__init__()
        self.register_buffer("adj", adjacency)
        self.edge = nn.Parameter(torch.ones_like(adjacency))
        self.spatial = nn.Conv2d(c_in, c_out, 1)
        self.temporal = nn.Sequential(nn.BatchNorm2d(c_out), nn.ReLU(),
                                      nn.Conv2d(c_out, c_out, (kernel, 1), padding=(kernel // 2, 0)),
                                      nn.BatchNorm2d(c_out), nn.Dropout(dropout))
        self.skip = nn.Conv2d(c_in, c_out, 1) if c_in != c_out else nn.Identity()

    def forward(self, x):                                       # x [N, C, L, V]
        h = torch.einsum("nclv,vw->nclw", self.spatial(x), self.adj * self.edge)
        return torch.relu(self.temporal(h) + self.skip(x))


class STGCN(nn.Module):
    def __init__(self, n_out: int, n_extra: int = 0, width: int = 32, kernel: int = 9, dropout: float = 0.3):
        super().__init__()
        adj = torch.tensor(JT.adjacency())
        self.register_buffer("parent", torch.tensor(JT.PARENT_INDEX))
        c_in = JT.KINDS + 2                                      # x, y, speeds, mask + the bone vector
        sizes = [width, width, 2 * width, 2 * width]
        blocks, c = [], c_in
        for c_out in sizes:
            blocks.append(GraphBlock(c, c_out, adj, kernel, dropout))
            c = c_out
        self.norm_in = nn.BatchNorm1d(c_in * JT.V)
        self.blocks = nn.Sequential(*blocks)
        self.d = c
        self.head = Head(2 * c, n_extra, n_out, dropout)       # average + max over frames and joints

    def encode(self, x):                                        # x [N, 65, L] -> [N, D, L, V]
        n, _, length = x.shape
        j = x.reshape(n, JT.KINDS, JT.V, length)
        bones = j[:, :2] - j[:, :2, self.parent]
        h = torch.cat([j, bones], dim=1)                        # [N, 7, V, L]
        h = self.norm_in(h.reshape(n, -1, length)).reshape(n, -1, JT.V, length)
        return self.blocks(h.permute(0, 1, 3, 2))               # [N, D, L, V]

    def forward(self, x, extra=None):
        h = self.encode(x)
        return self.head(torch.cat([h.mean(dim=(2, 3)), h.amax(dim=(2, 3))], dim=1), extra)


class Transformer(nn.Module):
    def __init__(self, n_out: int, n_extra: int = 0, layers: int = 2, d_model: int = 64, heads: int = 4,
                 ff: int = 128, dropout: float = 0.2, max_len: int = 64):
        super().__init__()
        self.embed = nn.Linear(JT.N_CHANNELS, d_model)
        self.cls = nn.Parameter(torch.zeros(1, 1, d_model))
        self.pos = nn.Parameter(torch.zeros(1, max_len + 1, d_model))
        nn.init.normal_(self.pos, std=0.02)
        layer = nn.TransformerEncoderLayer(d_model, heads, ff, dropout, batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d_model)
        self.d = d_model
        self.head = Head(d_model, n_extra, n_out, dropout)

    def tokens(self, x):                                        # x [N, 65, L] -> [N, 1 + L, D]
        h = self.embed(x.transpose(1, 2))
        h = torch.cat([self.cls.expand(len(h), -1, -1), h], dim=1)
        return self.norm(self.encoder(h + self.pos[:, :h.shape[1]]))

    def encode(self, x):                                        # -> [N, D, L, 1] (one feature vector per frame)
        return self.tokens(x)[:, 1:].transpose(1, 2).unsqueeze(-1)

    def forward(self, x, extra=None):
        return self.head(self.tokens(x)[:, 0], extra)


def build(arch: str, c_in: int, n_out: int, n_extra: int, params: dict) -> nn.Module:
    if arch == "stgcn":
        return STGCN(n_out, n_extra, params["width"], params["kernel"], params["dropout"])
    if arch == "transformer":
        return Transformer(n_out, n_extra, params["layers"], dropout=params["dropout"])
    if arch == "tcn":
        return TCN(c_in, n_out, n_extra, params["channels"], params["kernel"], params["dropout"])
    if arch == "gru":
        return GRUNet(c_in, n_out, n_extra, params["hidden"], params["dropout"])
    raise ValueError(arch)


def n_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
