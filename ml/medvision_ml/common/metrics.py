"""Evaluation metrics implemented in NumPy so every formula is visible and testable.

Conventions: y_true is 0/1 (1 = positive class, e.g. Parasitized), scores are
probabilities or monotone scores where larger means "more positive".
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


@dataclass
class Confusion:
    tp: int
    fp: int
    tn: int
    fn: int

    @property
    def n(self) -> int:
        return self.tp + self.fp + self.tn + self.fn


def confusion_at(y_true: np.ndarray, scores: np.ndarray, threshold: float) -> Confusion:
    y = np.asarray(y_true).astype(int)
    pred = (np.asarray(scores) >= threshold).astype(int)
    return Confusion(
        tp=int(((pred == 1) & (y == 1)).sum()),
        fp=int(((pred == 1) & (y == 0)).sum()),
        tn=int(((pred == 0) & (y == 0)).sum()),
        fn=int(((pred == 0) & (y == 1)).sum()),
    )


def _ratio(num: float, den: float) -> float:
    return float(num / den) if den else float("nan")


def threshold_metrics(c: Confusion) -> dict[str, float]:
    sens = _ratio(c.tp, c.tp + c.fn)
    spec = _ratio(c.tn, c.tn + c.fp)
    ppv = _ratio(c.tp, c.tp + c.fp)
    npv = _ratio(c.tn, c.tn + c.fn)
    return {
        "sensitivity": sens,
        "specificity": spec,
        "ppv": ppv,
        "npv": npv,
        "accuracy": _ratio(c.tp + c.tn, c.n),
        "f1": _ratio(2 * c.tp, 2 * c.tp + c.fp + c.fn),
        "balanced_accuracy": float(np.nanmean([sens, spec])),
    }


def auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Area under the ROC curve via the Mann-Whitney U statistic (ties count one half)."""
    y = np.asarray(y_true).astype(int)
    s = np.asarray(scores, dtype=np.float64)
    n_pos, n_neg = int(y.sum()), int((1 - y).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(len(s), dtype=np.float64)
    sorted_s = s[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and sorted_s[j + 1] == sorted_s[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    u = ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2.0
    return float(u / (n_pos * n_neg))


def average_precision(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Area under the precision-recall curve (step-wise average precision)."""
    y = np.asarray(y_true).astype(int)
    if y.sum() == 0:
        return float("nan")
    order = np.argsort(-np.asarray(scores, dtype=np.float64), kind="mergesort")
    y_sorted = y[order]
    tp = np.cumsum(y_sorted)
    precision = tp / np.arange(1, len(y) + 1)
    return float((precision * y_sorted).sum() / y.sum())


def expected_calibration_error(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 15) -> float:
    y = np.asarray(y_true, dtype=np.float64)
    p = np.clip(np.asarray(probs, dtype=np.float64), 0, 1)
    edges = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=True), 0, n_bins - 1)
    ece = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(ece)


def reliability_table(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> list[dict]:
    y = np.asarray(y_true, dtype=np.float64)
    p = np.asarray(probs, dtype=np.float64)
    edges = np.linspace(0, 1, n_bins + 1)
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & ((p < hi) if hi < 1 else (p <= hi))
        rows.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": int(m.sum()),
                     "mean_predicted": float(p[m].mean()) if m.any() else None,
                     "observed_rate": float(y[m].mean()) if m.any() else None})
    return rows


def brier(y_true: np.ndarray, probs: np.ndarray) -> float:
    return float(np.mean((np.asarray(probs, dtype=np.float64) - np.asarray(y_true, dtype=np.float64)) ** 2))


def prevalence_adjusted_predictive_values(sensitivity: float, specificity: float, prevalence: float) -> dict[str, float]:
    """PPV/NPV at a different prevalence (Bayes). The NIH dataset is artificially balanced (50%)."""
    p = prevalence
    ppv_den = sensitivity * p + (1 - specificity) * (1 - p)
    npv_den = (1 - sensitivity) * p + specificity * (1 - p)
    return {"prevalence": p, "ppv": _ratio(sensitivity * p, ppv_den), "npv": _ratio(specificity * (1 - p), npv_den)}


def summary(y_true: np.ndarray, probs: np.ndarray, threshold: float) -> dict:
    c = confusion_at(y_true, probs, threshold)
    return {
        "n": c.n,
        "threshold": threshold,
        "confusion": asdict(c),
        **threshold_metrics(c),
        "auroc": auroc(y_true, probs),
        "auprc": average_precision(y_true, probs),
        "ece": expected_calibration_error(y_true, probs),
        "brier": brier(y_true, probs),
    }


def cluster_bootstrap_ci(
    y_true: np.ndarray,
    probs: np.ndarray,
    groups: np.ndarray,
    threshold: float,
    n_boot: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, tuple[float, float]]:
    """95% CIs by resampling whole patients (images from one patient are not independent)."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y_true)
    p = np.asarray(probs)
    g = np.asarray(groups)
    unique = np.unique(g)
    index_by_group = {k: np.flatnonzero(g == k) for k in unique}
    keys = ["sensitivity", "specificity", "ppv", "npv", "accuracy", "auroc", "auprc", "ece"]
    samples: dict[str, list[float]] = {k: [] for k in keys}
    for _ in range(n_boot):
        chosen = rng.choice(unique, size=len(unique), replace=True)
        idx = np.concatenate([index_by_group[k] for k in chosen])
        yy, pp = y[idx], p[idx]
        m = threshold_metrics(confusion_at(yy, pp, threshold))
        m["auroc"] = auroc(yy, pp)
        m["auprc"] = average_precision(yy, pp)
        m["ece"] = expected_calibration_error(yy, pp)
        for k in keys:
            samples[k].append(m[k])
    out = {}
    for k, vals in samples.items():
        arr = np.asarray(vals, dtype=np.float64)
        arr = arr[~np.isnan(arr)]
        out[k] = (float(np.quantile(arr, alpha / 2)), float(np.quantile(arr, 1 - alpha / 2))) if len(arr) else (float("nan"),) * 2
    return out
