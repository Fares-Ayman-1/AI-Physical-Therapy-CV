"""The models of the project, built in phases on top of the data pipeline (data/interim/).

    python -m models.foundations        phase 1: data checks, folds, metrics, dummy baselines

Shared code is in models/common (tables, folds, metrics, experiment log, reports). Every phase writes a
report to models/reports/ and one row per run to models/experiment_log.csv. Saved models and out-of-fold
predictions go to models/artifacts/ (not in git: they are rebuilt by running the phases).
"""
