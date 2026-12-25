"""Honest evaluation: 4-fold stratified cross-validation over the hand-written seed set.

The seed set is hand written and small, so this is a sanity check on the pipeline,
not a claim about accuracy on real traffic.
"""
from sklearn.model_selection import StratifiedKFold, cross_val_score

import quotedesk as qd

texts = [t for t, _ in qd.SEEDS]
labels = [l for _, l in qd.SEEDS]
cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=7)
scores = cross_val_score(qd.build_pipeline(), texts, labels, cv=cv, scoring="accuracy")
print("seed examples: %d" % len(texts))
print("accuracy per fold: %s" % ", ".join("%.2f" % s for s in scores))
print("mean accuracy (4-fold CV): %.2f" % scores.mean())
print("NOTE: hand-written seed set, small sample. Sanity check only.")
