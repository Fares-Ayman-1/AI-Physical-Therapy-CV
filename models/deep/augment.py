"""Sampling the time axis and the training augmentations, batch by batch on the GPU (or CPU).

Two ways to turn a stored sequence [32, L] into the fixed-length input of a network:
  whole    model A: the whole repetition resampled to OUT_A = 64 frames
  windows  model B: a 60-frame window at 30 fps (random during training, centred otherwise); a repetition
           shorter than 60 frames repeats its first and last frame (the rest pose), like windows.py
Both are linear interpolation at fractional frame positions, so time warping, cropping and dropped frames are
just other positions (docs/models/00_foundations.md, section 6):
  whole    crop 0-10 % of the ends, uneven speed inside the rep (positions jittered), tempo +-10 % (the
           duration input and the speed channels change with it)
  windows  tempo 0.8-1.2x (the window covers more or fewer frames; speeds scale with it), uneven speed
Then, on the scaled values: Gaussian noise, hiding 1-2 joint angles for part of the time (value and speed 0,
mask 1, like a limb out of view), and for model B a left/right mirror.

Joint sequences (kind "joints", models/deep/joints.py, 65 channels in torso units, not scaled) get the skeleton
augmentations of the guide instead: tempo on the speeds, left/right mirror (joints swap, x flips), scale +-10 %,
rotation in the picture plane +-10 degrees, noise on the positions, and 1-2 joints hidden for part of the time.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import torch

from models.deep import joints as JT

OUT_A = 64
WINDOW = 60
# left/right pairs of the 32 channels (angles, trunk tilt left/right, speeds, masks), and channels whose sign
# flips in a mirror image (sideways lean and the tilt of the shoulder and hip lines)
PAIRS = [(0, 1), (2, 3), (4, 5), (6, 7), (8, 9), (16, 17), (18, 19), (20, 21), (22, 23), (24, 25), (26, 27),
         (28, 29), (30, 31)]
SIGN_FLIP = [11, 12, 13]


@dataclass
class AugConfig:
    crop: float = 0.10          # whole: up to this share cut from the two ends together
    tempo: float = 0.10         # whole: +-; windows use (0.8, 1.2) through tempo_windows
    tempo_windows: tuple = (0.8, 1.2)
    jitter: float = 0.3         # uneven speed: random step sizes 1 +- jitter
    noise: float = 0.05         # Gaussian noise on scaled values
    hide_p: float = 0.3         # chance to hide 1-2 angles for part of the rep
    mirror_p: float = 0.0       # chance of a left/right mirror (model B only)
    kind: str = "features"      # "features" (32 frame channels) or "joints" (65 joint channels)
    scale: float = 0.10         # joints: +-
    rotate_deg: float = 10.0    # joints: +- degrees in the picture plane
    joint_noise: float = 0.015  # joints: torso lengths


def _steps(n: int, length: int, jitter: float, gen: torch.Generator, device) -> torch.Tensor:
    """Monotonic positions 0..1 with uneven steps (uneven movement speed / dropped frames)."""
    step = 1 + jitter * (2 * torch.rand(n, length - 1, generator=gen, device=device) - 1)
    pos = torch.cat([torch.zeros(n, 1, device=device), step.cumsum(1)], dim=1)
    return pos / pos[:, -1:]


def positions(lengths: torch.Tensor, mode: str, train: bool, cfg: AugConfig, gen: torch.Generator | None):
    """Fractional frame positions [N, out] and the tempo factor [N] (1 without augmentation)."""
    n, dev = len(lengths), lengths.device
    last = (lengths - 1).float()
    if mode == "whole":
        if not train:
            return torch.linspace(0, 1, OUT_A, device=dev)[None, :] * last[:, None], torch.ones(n, device=dev)
        cut = cfg.crop * torch.rand(n, generator=gen, device=dev)
        start = cut * torch.rand(n, generator=gen, device=dev)
        span = 1 - cut
        pos = (start[:, None] + span[:, None] * _steps(n, OUT_A, cfg.jitter, gen, dev)) * last[:, None]
        tempo = 1 + cfg.tempo * (2 * torch.rand(n, generator=gen, device=dev) - 1)
        return pos, tempo
    if mode == "windows":
        if not train:
            start = torch.div(lengths - WINDOW, 2, rounding_mode="floor").float()    # negative: padded both sides
            return start[:, None] + torch.arange(WINDOW, device=dev)[None, :].float(), torch.ones(n, device=dev)
        lo, hi = cfg.tempo_windows
        tempo = lo + (hi - lo) * torch.rand(n, generator=gen, device=dev)
        cover = (WINDOW - 1) * tempo                                                  # frames the window spans
        room = (last - cover).clamp(min=0)
        start = torch.where(last > cover, room * torch.rand(n, generator=gen, device=dev), (last - cover) / 2)
        pos = start[:, None] + cover[:, None] * _steps(n, WINDOW, cfg.jitter, gen, dev)
        return pos, tempo
    raise ValueError(mode)


def gather(x: torch.Tensor, lengths: torch.Tensor, pos: torch.Tensor) -> torch.Tensor:
    """Linear interpolation of x [N, C, L] at positions [N, out], clamped to each sequence's real frames."""
    pos = torch.minimum(pos.clamp(min=0), (lengths - 1).float()[:, None])
    i0 = pos.floor().long()
    i1 = torch.minimum(i0 + 1, (lengths - 1)[:, None])
    w = (pos - i0.float())[:, None, :]
    c = x.shape[1]
    g0 = x.gather(2, i0[:, None, :].expand(-1, c, -1))
    g1 = x.gather(2, i1[:, None, :].expand(-1, c, -1))
    return g0 * (1 - w) + g1 * w


def sample(x, lengths, mode: str, train: bool, cfg: AugConfig, gen=None, stats=None):
    """The network input [N, 32, out] and the tempo factor [N] of a batch. x is scaled; stats = (mean, std) of
    the 32 channels (masks: 0 and 1) so that tempo and mirror are applied in real units."""
    pos, tempo = positions(lengths, mode, train, cfg, gen)
    out = gather(x, lengths, pos)
    if train and cfg.kind == "joints":
        out = augment_joints(out, tempo if mode == "windows" else 1 / tempo, cfg, gen)
    elif train:
        mean, std = stats
        raw = out * std[None, :, None] + mean[None, :, None]
        # faster movement -> larger speeds. Windows: tempo > 1 covers more frames in the same 60. Whole reps keep
        # their 64 positions; a rep played 1.1x slower has 1/1.1 of the speeds and 1.1x the duration (the caller
        # scales the duration input with the returned tempo).
        factor = tempo if mode == "windows" else 1 / tempo
        raw[:, 16:24] = raw[:, 16:24] * factor[:, None, None]
        if cfg.mirror_p:
            raw = mirror(raw, torch.rand(len(raw), generator=gen, device=raw.device) < cfg.mirror_p)
        out = (raw - mean[None, :, None]) / std[None, :, None]
        out = augment_values(out, cfg, gen)
    return out, tempo


def mirror(raw: torch.Tensor, flip: torch.Tensor) -> torch.Tensor:
    """Left/right mirror of the selected rows (real units: left and right swap, sideways signs flip)."""
    if not flip.any():
        return raw
    m = raw[flip]
    for a, b in PAIRS:
        m[:, [a, b]] = m[:, [b, a]]
    m[:, SIGN_FLIP] = -m[:, SIGN_FLIP]
    raw = raw.clone()
    raw[flip] = m
    return raw


def augment_values(out: torch.Tensor, cfg: AugConfig, gen: torch.Generator) -> torch.Tensor:
    """Noise and hidden joints, on scaled values."""
    n, _, length = out.shape
    dev = out.device
    if cfg.noise:
        out[:, :24] = out[:, :24] + cfg.noise * torch.randn(n, 24, length, generator=gen, device=dev)
    if cfg.hide_p:
        hide = torch.rand(n, generator=gen, device=dev) < cfg.hide_p
        for _ in range(2):
            angle = torch.randint(0, 8, (n,), generator=gen, device=dev)
            seg = (0.1 + 0.2 * torch.rand(n, generator=gen, device=dev)) * length
            start = torch.rand(n, generator=gen, device=dev) * (length - seg)
            t = torch.arange(length, device=dev)[None, :]
            in_seg = (t >= start[:, None]) & (t < (start + seg)[:, None]) & hide[:, None]       # [N, L]
            sel = torch.zeros(n, 8, length, dtype=torch.bool, device=dev)
            sel[torch.arange(n, device=dev), angle] = in_seg
            out[:, 0:8] = out[:, 0:8].masked_fill(sel, 0.0)
            out[:, 16:24] = out[:, 16:24].masked_fill(sel, 0.0)
            out[:, 24:32] = out[:, 24:32].masked_fill(sel, 1.0)
            hide = hide & (torch.rand(n, generator=gen, device=dev) < 0.5)               # a second angle sometimes
    return out


# ---------------------------------------------------------------- joints
def augment_joints(x: torch.Tensor, speed_factor: torch.Tensor, cfg: AugConfig, gen: torch.Generator) -> torch.Tensor:
    """x [N, 65, L] in real units (torso lengths): see the module text. Returns a new tensor."""
    n, _, length = x.shape
    dev = x.device
    v = JT.V
    x = x.reshape(n, JT.KINDS, v, length).clone()
    x[:, 2:4] = x[:, 2:4] * speed_factor[:, None, None, None]
    if cfg.mirror_p:
        flip = torch.rand(n, generator=gen, device=dev) < cfg.mirror_p
        if flip.any():
            m = x[flip][:, :, JT.MIRROR]
            m[:, 0] = -m[:, 0]
            m[:, 2] = -m[:, 2]
            x[flip] = m
    if cfg.scale:
        k = 1 + cfg.scale * (2 * torch.rand(n, generator=gen, device=dev) - 1)
        x[:, :4] = x[:, :4] * k[:, None, None, None]
    if cfg.rotate_deg:
        a = math.radians(cfg.rotate_deg) * (2 * torch.rand(n, generator=gen, device=dev) - 1)
        c, s = torch.cos(a)[:, None, None], torch.sin(a)[:, None, None]
        for i in (0, 2):                                                    # positions, then speeds
            px, py = x[:, i].clone(), x[:, i + 1].clone()
            x[:, i], x[:, i + 1] = c * px - s * py, s * px + c * py
    if cfg.joint_noise:
        x[:, :2] = x[:, :2] + cfg.joint_noise * torch.randn(n, 2, v, length, generator=gen, device=dev)
    if cfg.hide_p:
        hide = torch.rand(n, generator=gen, device=dev) < cfg.hide_p
        t = torch.arange(length, device=dev)[None, :]
        for _ in range(2):
            joint = torch.randint(0, v, (n,), generator=gen, device=dev)
            seg = (0.1 + 0.2 * torch.rand(n, generator=gen, device=dev)) * length
            start = torch.rand(n, generator=gen, device=dev) * (length - seg)
            in_seg = (t >= start[:, None]) & (t < (start + seg)[:, None]) & hide[:, None]       # [N, L]
            sel = torch.zeros(n, v, length, dtype=torch.bool, device=dev)
            sel[torch.arange(n, device=dev), joint] = in_seg
            x[:, :4] = x[:, :4].masked_fill(sel[:, None], 0.0)
            x[:, 4] = x[:, 4].masked_fill(sel, 1.0)
            hide = hide & (torch.rand(n, generator=gen, device=dev) < 0.5)
    return x.reshape(n, JT.N_CHANNELS, length)
