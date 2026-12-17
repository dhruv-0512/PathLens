"""Session-clustered metrics for the ML robustness benchmark."""
import numpy as np

from .ml_robust_v1 import LABELS
from .ml_robust_models import ABSTAIN

PREDICTIONS = (*LABELS, ABSTAIN)
METRICS = ("accuracy", "balanced_accuracy", "macro_precision", "macro_recall",
           "macro_f1", "coverage", "abstention_rate", "selective_accuracy",
           "selective_error")


def confusion(trials, predictions):
    if len(trials) != len(predictions):
        raise ValueError("truth/prediction length mismatch")
    positions = {label: i for i, label in enumerate(PREDICTIONS)}
    by_session = {}
    for trial, prediction in zip(trials, predictions, strict=True):
        if trial.label not in LABELS or prediction not in positions:
            raise ValueError("unknown class")
        matrix = by_session.setdefault(trial.session,
                                       [[0]*len(PREDICTIONS) for _ in LABELS])
        matrix[LABELS.index(trial.label)][positions[prediction]] += 1
    if not by_session:
        raise ValueError("empty evaluation")
    return by_session


def _values(matrices):
    m = np.asarray(matrices, dtype=float)
    if m.shape[-2:] != (len(LABELS), len(PREDICTIONS)):
        raise ValueError("invalid confusion dimensions")
    support = m.sum(axis=-1)
    predicted = m[..., :, :len(LABELS)].sum(axis=-2)
    tp = np.diagonal(m[..., :, :len(LABELS)], axis1=-2, axis2=-1)
    total = support.sum(axis=-1)
    decided = total - m[..., :, -1].sum(axis=-1)
    correct = tp.sum(axis=-1)
    recall = np.divide(tp, support, out=np.zeros_like(tp), where=support > 0)
    precision = np.divide(tp, predicted, out=np.zeros_like(tp), where=predicted > 0)
    f1 = np.divide(2*tp, support+predicted,
                   out=np.zeros_like(tp), where=(support+predicted) > 0)
    accuracy = np.divide(correct, total, out=np.zeros_like(correct), where=total > 0)
    coverage = np.divide(decided, total, out=np.zeros_like(decided), where=total > 0)
    selective_accuracy = np.divide(correct, decided, out=np.zeros_like(correct), where=decided > 0)
    out = {
        "accuracy": accuracy,
        "balanced_accuracy": recall.mean(axis=-1),
        "macro_precision": precision.mean(axis=-1),
        "macro_recall": recall.mean(axis=-1),
        "macro_f1": f1.mean(axis=-1),
        "coverage": coverage,
        "abstention_rate": 1-coverage,
        "selective_accuracy": selective_accuracy,
        "selective_error": 1-selective_accuracy,
    }
    per_class = {"precision": precision, "recall": recall, "f1": f1}
    return out, per_class, support, predicted


def summarize(by_session, resamples, rng):
    session_ids = sorted(by_session)
    if not session_ids or resamples < 100:
        raise ValueError("insufficient bootstrap design")
    matrices = np.asarray([by_session[s] for s in session_ids], dtype=np.int64)
    total_matrix = matrices.sum(axis=0)
    point, classes, support, predicted = _values(total_matrix)
    index = np.asarray([[rng.randrange(len(session_ids)) for _ in session_ids]
                        for _ in range(resamples)], dtype=np.int64)
    boot_matrices = matrices[index].sum(axis=1)
    boot, boot_classes, _, _ = _values(boot_matrices)

    def interval(values):
        ordered = np.sort(np.asarray(values, dtype=float))
        return [float(ordered[int(.025*len(ordered))]),
                float(ordered[min(len(ordered)-1, int(.975*len(ordered)))])]

    metrics = {name: dict(value=float(point[name]), ci95=interval(boot[name]))
               for name in METRICS}
    per_class = {}
    for i, label in enumerate(LABELS):
        per_class[label] = dict(
            support=int(support[i]), predicted=int(predicted[i]),
            **{name: float(classes[name][i]) for name in classes},
            **{name+"_ci95": interval(boot_classes[name][:, i]) for name in classes})
    compact_sessions = [dict(session=session, confusion=by_session[session])
                        for session in session_ids]
    return dict(eligible=int(total_matrix.sum()), decisions=int(total_matrix[:, :-1].sum()),
                correct=int(np.trace(total_matrix[:, :-1])),
                abstentions=int(total_matrix[:, -1].sum()),
                confusion=total_matrix.tolist(), metrics=metrics, per_class=per_class,
                session_confusion=compact_sessions)


def paired_delta(left, right, resamples, rng):
    ids = sorted(set(left) & set(right))
    if not ids or set(ids) != set(left) or set(ids) != set(right):
        raise ValueError("paired comparison requires identical session IDs")
    a = np.asarray([left[s] for s in ids], dtype=np.int64)
    b = np.asarray([right[s] for s in ids], dtype=np.int64)
    indices = np.asarray([[rng.randrange(len(ids)) for _ in ids]
                          for _ in range(resamples)], dtype=np.int64)
    point_a, _, _, _ = _values(a.sum(axis=0))
    point_b, _, _, _ = _values(b.sum(axis=0))
    boot_a, _c, _s, _p = _values(a[indices].sum(axis=1))
    boot_b, _c, _s, _p = _values(b[indices].sum(axis=1))

    def interval(values):
        ordered = np.sort(np.asarray(values, dtype=float))
        return [float(ordered[int(.025*len(ordered))]),
                float(ordered[min(len(ordered)-1, int(.975*len(ordered)))])]

    return {name: dict(value=float(point_b[name]-point_a[name]),
                       ci95=interval(boot_b[name]-boot_a[name])) for name in METRICS}

