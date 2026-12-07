"""Post-hoc safety components fitted on the VALIDATION set only.

* Temperature scaling: makes the sigmoid output behave like a probability.
* Operating threshold: chosen for a pre-specified sensitivity target.
* Abstention band: scores too close to the decision boundary return "unable to assess".
* Out-of-distribution detector: Mahalanobis distance in the network's feature space.
"""
from __future__ import annotations

import numpy as np

from .metrics import confusion_at, threshold_metrics


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.asarray(x, dtype=np.float64)))


# --- Temperature scaling ------------------------------------------------------
def _nll(logits: np.ndarray, y: np.ndarray, temperature: float) -> float:
    p = np.clip(sigmoid(logits / temperature), 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_temperature(logits: np.ndarray, y_true: np.ndarray) -> float:
    """Single scalar T > 0 minimising validation negative log-likelihood (golden-section search on log T)."""
    z = np.asarray(logits, dtype=np.float64)
    y = np.asarray(y_true, dtype=np.float64)
    lo, hi = np.log(0.05), np.log(20.0)
    phi = (np.sqrt(5) - 1) / 2
    a, b = lo + (1 - phi) * (hi - lo), lo + phi * (hi - lo)
    fa, fb = _nll(z, y, np.exp(a)), _nll(z, y, np.exp(b))
    for _ in range(80):
        if fa < fb:
            hi, b, fb = b, a, fa
            a = lo + (1 - phi) * (hi - lo)
            fa = _nll(z, y, np.exp(a))
        else:
            lo, a, fa = a, b, fb
            b = lo + phi * (hi - lo)
            fb = _nll(z, y, np.exp(b))
    return float(np.exp((lo + hi) / 2))


# --- Threshold and abstention -------------------------------------------------
def threshold_for_sensitivity(y_true: np.ndarray, probs: np.ndarray, target: float) -> float:
    """Highest threshold whose sensitivity is still >= target (maximises specificity subject to the target)."""
    y = np.asarray(y_true).astype(int)
    p = np.asarray(probs, dtype=np.float64)
    pos = np.sort(p[y == 1])
    if len(pos) == 0:
        raise ValueError("No positive cases to set a sensitivity threshold.")
    k = int(np.floor((1 - target) * len(pos)))  # positives we are allowed to miss
    return float(pos[min(k, len(pos) - 1)])


def threshold_for_specificity(y_true: np.ndarray, probs: np.ndarray, target: float) -> float:
    """Lowest threshold whose specificity is >= target."""
    y = np.asarray(y_true).astype(int)
    p = np.asarray(probs, dtype=np.float64)
    neg = np.sort(p[y == 0])
    if len(neg) == 0:
        raise ValueError("No negative cases to set a specificity threshold.")
    k = int(np.ceil(target * len(neg))) - 1
    return float(np.nextafter(neg[min(max(k, 0), len(neg) - 1)], 1.0))


def fit_abstention_band(
    y_true: np.ndarray,
    probs: np.ndarray,
    threshold: float,
    confident_sensitivity: float,
    confident_specificity: float,
    max_abstention: float,
) -> dict:
    """Band [low, high) around the threshold.

    Below `low` the model is confident enough to report the negative class, at or above `high` the positive
    class; in between it returns "unable to assess". If the band would exceed `max_abstention` of the
    validation set, it is shrunk symmetrically (in rank) toward the threshold and the shrink is recorded.
    """
    y = np.asarray(y_true).astype(int)
    p = np.asarray(probs, dtype=np.float64)
    low = min(threshold_for_sensitivity(y, p, confident_sensitivity), threshold)
    high = max(threshold_for_specificity(y, p, confident_specificity), threshold)
    shrunk = False
    for _ in range(200):
        rate = float(((p >= low) & (p < high)).mean())
        if rate <= max_abstention:
            break
        shrunk = True
        low = low + 0.1 * (threshold - low)
        high = high - 0.1 * (high - threshold)
    in_band = (p >= low) & (p < high)
    kept = ~in_band
    kept_metrics = threshold_metrics(confusion_at(y[kept], p[kept], threshold)) if kept.any() else {}
    return {
        "low": float(low),
        "high": float(high),
        "abstention_rate": float(in_band.mean()),
        "shrunk_to_cap": shrunk,
        "metrics_on_assessed": kept_metrics,
    }


# --- Out-of-distribution: class-conditional Mahalanobis -----------------------
def fit_mahalanobis(features: np.ndarray, labels: np.ndarray, shrinkage: float = 0.05) -> dict[str, np.ndarray]:
    x = np.asarray(features, dtype=np.float64)
    y = np.asarray(labels).astype(int)
    means = np.stack([x[y == c].mean(axis=0) for c in (0, 1)])
    centred = np.concatenate([x[y == c] - means[c] for c in (0, 1)])
    cov = np.cov(centred, rowvar=False)
    cov = (1 - shrinkage) * cov + shrinkage * np.eye(cov.shape[0]) * np.trace(cov) / cov.shape[0]
    return {"means": means.astype(np.float32), "precision": np.linalg.inv(cov).astype(np.float32)}


def mahalanobis_distance(features: np.ndarray, stats: dict[str, np.ndarray]) -> np.ndarray:
    x = np.asarray(features, dtype=np.float64)
    prec = np.asarray(stats["precision"], dtype=np.float64)
    d = []
    for mean in np.asarray(stats["means"], dtype=np.float64):
        diff = x - mean
        d.append(np.einsum("ij,jk,ik->i", diff, prec, diff))
    return np.sqrt(np.min(np.stack(d), axis=0))
