"""Aligned predictions, including unresolved cases."""
from .models import LABELS, ABSTAIN


def ratio(a, b):
    return a / b if b else None


def metrics(truth, predictions):
    matrix = {y: dict.fromkeys((*LABELS, ABSTAIN), 0) for y in LABELS}
    for y, p in zip(truth, predictions, strict=True):
        if y not in matrix or p not in matrix[y]:
            raise ValueError("unknown class")
        matrix[y][p] += 1
    classes = {}
    for y, row in matrix.items():
        support = sum(row.values())
        predicted = sum(r[y] for r in matrix.values())
        classes[y] = dict(support=support, predicted=predicted,
                          precision=ratio(row[y], predicted),
                          recall=ratio(row[y], support),
                          f1=ratio(2*row[y], support+predicted) or 0.)
    n = sum(c["support"] for c in classes.values())
    d = n - sum(r[ABSTAIN] for r in matrix.values())
    hits = sum(matrix[y][y] for y in LABELS)
    return dict(confusion=matrix, per_class=classes, eligible=n, decisions=d,
                abstentions=n-d, coverage=ratio(d, n), correct=hits,
                accuracy=ratio(hits, n), selective_accuracy=ratio(hits, d),
                wrong_decisions=d-hits, selective_error=ratio(d-hits, d),
                macro_f1=ratio(sum(c["f1"] for c in classes.values()), len(classes))
                if n else None)


def common_decisions(truth, left, right):
    pairs = list(zip(truth, left, right, strict=True))
    common = [(y, a, b) for y, a, b in pairs if ABSTAIN not in (a, b)]
    return dict(eligible=len(pairs), common=len(common),
                left=metrics([y for y, _, _ in common], [a for _, a, _ in common]),
                right=metrics([y for y, _, _ in common], [b for _, _, b in common]))
