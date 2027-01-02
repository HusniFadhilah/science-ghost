"""Small, pre-specified hyper-parameter grids for the CPU classifiers."""
from __future__ import annotations

import lightgbm as lgb
import xgboost as xgb
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .common import SEED


def classifiers() -> dict:
    return {
        "logistic": [({"C": c}, lambda c=c: make_pipeline(StandardScaler(), LogisticRegression(C=c, max_iter=3000))) for c in (0.01, 0.1, 1.0)],
        "random_forest": [({"min_samples_leaf": m}, lambda m=m: RandomForestClassifier(300, min_samples_leaf=m, max_features="sqrt", n_jobs=2, random_state=SEED)) for m in (5, 20)],
        "xgboost": [({"max_depth": d, "n_estimators": n}, lambda d=d, n=n: xgb.XGBClassifier(max_depth=d, n_estimators=n, learning_rate=0.03, subsample=0.8, colsample_bytree=0.8, reg_lambda=2.0, n_jobs=2, random_state=SEED, eval_metric="logloss")) for d in (2, 4) for n in (100, 300)],
        "lightgbm": [({"num_leaves": l, "n_estimators": n}, lambda l=l, n=n: lgb.LGBMClassifier(num_leaves=l, n_estimators=n, learning_rate=0.03, min_child_samples=30, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=2.0, n_jobs=2, random_state=SEED, verbose=-1)) for l in (7, 31) for n in (100, 300)],
    }
