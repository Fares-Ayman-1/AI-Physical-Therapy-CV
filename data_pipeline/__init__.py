"""Data pipeline: turns the 9 raw datasets in data/ into one clean training set.

Phase 1 (READ): every dataset has a reader in readers/ that returns Recording objects
(see recording.py). Run it with:   python -m data_pipeline.read
"""
