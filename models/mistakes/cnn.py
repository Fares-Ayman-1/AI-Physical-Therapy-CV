"""C1-3: a small 1D-CNN (the TCN of phase 4, narrower) on the frame features, one model for the 3 exercises
with the exercise as an extra input, 3 outputs (Error1-3).

Early stopping needs reps the model does not train on. With 7 training people per fold, of whom one has 60 %
of the reps, holding out a person would leave too little; so 20 % of the training reps (stratified by code)
are held out for early stopping. The measured person is never among them.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from models.common.prep import sample_weights
from models.deep import sequences as SQ
from models.deep import train as TR

from .table import CODES, EXERCISES

PARAMS = {"channels": 32, "kernel": 5, "dropout": 0.3, "lr": 1e-3, "weight_decay": 1e-2}
SEEDS = (0, 1, 2)
ES_SHARE = 0.2


def setup(target: str = "code", classes=CODES) -> TR.Setup:
    return TR.Setup(task="multiclass", mode="whole", target=target, classes=list(classes),
                    categorical={"exercise": list(EXERCISES)}, use_duration=True, max_epochs=150, patience=20,
                    batch=32)


def load_sequences(t: pd.DataFrame) -> dict:
    return SQ.load(set(t.rec_id), ["keraal"])


def fit_predict(seqs: dict, params: dict = PARAMS, seeds=SEEDS, log: list | None = None, target: str = "code",
                classes=CODES):
    s = setup(target, classes)

    def fp(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
        fit_rows, es_rows = train_test_split(train, test_size=ES_SHARE, stratify=train[target], random_state=0)
        dev = TR.device()
        prep = TR.Prepared(s, seqs, fit_rows, dev)
        fit = prep.batch(fit_rows, sample_weights(fit_rows, target))
        es = prep.batch(es_rows, sample_weights(es_rows, target))
        vb = prep.batch(val)
        out = []
        for seed in seeds:
            model, hist = TR.train_one("tcn", params, prep, fit, es, seed)
            if log is not None:
                log.append(hist)
            out.append(TR.predict(model, prep, vb))
        return np.mean(out, axis=0)
    return fp
