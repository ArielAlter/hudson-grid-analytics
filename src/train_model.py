"""Tune on expanding windows, select using training folds, then evaluate once."""

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    auc,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .config import FEATURES, HOLDOUT


def windows(train):
    dates = np.sort(train.date.unique())
    for before, after in TimeSeriesSplit(n_splits=3, gap=1).split(dates):
        yield train[train.date.isin(dates[before])], train[train.date.isin(dates[after])]


def tune(estimator, train):
    targets, scores = [], []
    for before, after in windows(train):
        fitted = clone(estimator).fit(before[FEATURES], before.label)
        scores.extend(fitted.predict_proba(after[FEATURES])[:, 1])
        targets.extend(after.label)
    y = np.array(targets)
    p = np.array(scores)
    # Illustrative 2:1 miss / false-alert cost; tune only on out-of-fold rows.
    cuts = np.unique(np.r_[0, p, 1])

    def cost(t):
        return 2 * ((p < t) & (y == 1)).sum() + ((p >= t) & (y == 0)).sum()

    threshold = min(cuts, key=cost)
    return average_precision_score(y, p), float(threshold), int(cost(threshold))


def train_models(data):
    train, test = data[data.date < HOLDOUT], data[data.date >= HOLDOUT]
    families = {
        "Prevalence": [DummyClassifier(strategy="prior")],
        "Logistic regression": [LogisticRegression(C=c) for c in (0.1, 1)],
        "Random forest": [
            RandomForestClassifier(n_estimators=80, min_samples_leaf=n, random_state=27) for n in (8, 24)
        ],
        "Gradient boosting": [
            GradientBoostingClassifier(n_estimators=60, max_depth=d, random_state=27) for d in (1, 2)
        ],
    }
    rows, details, fitted, selection = [], {}, {}, {}
    for name, candidates in families.items():
        options = []
        for candidate in candidates:
            pipeline = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), candidate)
            ap, cut, cost = tune(pipeline, train)
            options.append((ap, cut, cost, pipeline))
        ap, cut, cost, pipeline = min(options, key=lambda o: (o[2], -o[0]))
        fitted[name] = pipeline.fit(train[FEATURES], train.label)
        selection[name] = (cost, -ap)
        y = test.label
        p = pipeline.predict_proba(test[FEATURES])[:, 1]
        pred = p >= cut
        precision, recall, _ = precision_recall_curve(y, p)
        fpr, tpr, _ = roc_curve(y, p)
        observed, estimated = calibration_curve(y, p, n_bins=8, strategy="quantile")
        rows.append(
            {
                "model": name,
                "threshold": cut,
                "cv_ap": ap,
                "accuracy": accuracy_score(y, pred),
                "precision": precision_score(y, pred, zero_division=0),
                "recall": recall_score(y, pred),
                "f1": f1_score(y, pred),
                "roc_auc": roc_auc_score(y, p),
                "average_precision": average_precision_score(y, p),
                "pr_auc": auc(recall, precision),
                "brier": brier_score_loss(y, p),
            }
        )
        details[name] = {
            "fpr": fpr.tolist(),
            "tpr": tpr.tolist(),
            "recall": recall.tolist(),
            "precision": precision.tolist(),
            "observed": observed.tolist(),
            "estimated": estimated.tolist(),
            "matrix": confusion_matrix(y, pred, labels=[0, 1]).tolist(),
            "validation_cost": cost,
        }
    winner = min(selection, key=selection.get)
    importance = permutation_importance(
        fitted[winner],
        test[FEATURES],
        test.label,
        scoring="average_precision",
        n_repeats=6,
        random_state=27,
    )
    return (
        fitted[winner],
        pd.DataFrame(rows),
        {
            "winner": winner,
            "curves": details,
            "importance": dict(zip(FEATURES, importance.importances_mean.tolist(), strict=True)),
            "train_rows": len(train),
            "test_rows": len(test),
            "train_rate": train.label.mean(),
            "test_rate": test.label.mean(),
        },
    )
