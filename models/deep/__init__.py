"""Deep models on frame sequences, shared by model A (rep quality) and model B (exercise recognition).

  sequences.py   the frame features prepared as the guide says (docs/models/00_foundations.md, section 6)
  augment.py     sampling the time axis (whole rep or 2 s windows) and the training augmentations, on the GPU
  nets.py        1D-CNN / TCN and bidirectional GRU with attention pooling
  train.py       one training run with early stopping, and prediction
"""
