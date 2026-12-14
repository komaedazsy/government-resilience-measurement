"""Calibration and paired group evaluation on already aligned single-source policy rows."""
from collections import Counter
import math

import numpy as np
from sklearn.metrics import average_precision_score

from contract import DIMENSIONS


def _support(labels, groups):
    return [len({group for y, group in zip(labels, groups, strict=True) if y == label})
            for label in (0, 1)]


def _point(y, s, weights, threshold):
    tp = fp = fn = tn = up = un = 0
    for label, score, weight in zip(y, s, weights, strict=True):
        if score is None:
            if label:
                up += weight
            else:
                un += weight
        elif score >= threshold:
            if label:
                tp += weight
            else:
                fp += weight
        elif label:
            fn += weight
        else:
            tn += weight
    return tp, fp, fn, tn, up, un


def _ratio(a, b):
    return a / b if b else None


def _f1(tp, fp, fn):
    return _ratio(2 * tp, 2 * tp + fp + fn)


def _cut(labels, scores, groups):
    if min(_support(labels, groups)) < 2:
        return None
    best = (-1, None)
    for index in range(101):
        threshold = index / 100
        tp, fp, fn, _, up, _ = _point(labels, scores, [1] * len(labels), threshold)
        candidate = (_f1(tp, fp, fn + up), threshold)
        best = max(best, candidate)
    return best[1]


def calibration(labels, scores, groups):
    rows = [(y, s, g) for y, s, g in zip(labels, scores, groups, strict=True)
            if y is not None and s is not None]
    y, s, g = list(map(list, zip(*rows))) if rows else ([], [], [])
    threshold = _cut(y, s, g)
    leave_one_out = {}
    for omit in sorted(set(g)):
        retained = [(label, score, group) for label, score, group in rows if group != omit]
        parts = list(map(list, zip(*retained))) if retained else ([], [], [])
        leave_one_out[omit] = _cut(*parts)
    return dict(threshold=threshold, label_group_counts=_support(y, g),
                scored_explicit=len(y), leave_one_group_out=leave_one_out)


def _ap(labels, scores, groups, weights, minimum_groups=2):
    rows = [(y, s, g, w) for y, s, g, w in zip(labels, scores, groups, weights, strict=True)
            if y is not None and s is not None and w > 0]
    if not rows:
        return None
    y, s, g, w = zip(*rows)
    if min(_support(y, g)) < minimum_groups:
        return None
    return float(average_precision_score(y, s, sample_weight=w))


def metrics(labels, scores, groups, threshold, weights=None):
    if weights is None:
        weights = [1] * len(labels)
    if any(not math.isfinite(w) or w <= 0 for w in weights):
        raise ValueError("evaluation weights must be finite and positive")
    rows = [(y, s, g, w) for y, s, g, w in zip(labels, scores, groups, weights, strict=True)
            if y is not None]
    y, s, g, w = list(map(list, zip(*rows))) if rows else ([], [], [], [])
    total = sum(w)
    positive = sum(weight for label, weight in zip(y, w, strict=True) if label)
    known_groups = _support(y, g)
    mass = Counter()
    for label, group, weight in zip(y, g, w, strict=True):
        if label:
            mass[group] += weight
    result = dict(total_rows=len(labels), explicit_rows=len(rows),
                  scored_rows=sum(score is not None for score in scores),
                  scored_explicit=sum(score is not None for score in s),
                  explicit_weight=total, positive_rate=_ratio(positive, total),
                  negative_groups=known_groups[0], positive_groups=known_groups[1],
                  ap=_ap(y, s, g, w), ap_unweighted=_ap(y, s, g, [1] * len(y)),
                  maximum_positive_group_share=_ratio(max(mass.values(), default=0), positive),
                  unscored_positive=sum(weight for label, score, weight in rows_no_group(rows)
                                        if label and score is None),
                  unscored_negative=sum(weight for label, score, weight in rows_no_group(rows)
                                        if not label and score is None))
    if threshold is None:
        result["undecided"] = total
        return result
    tp, fp, fn, tn, up, un = _point(y, s, w, threshold)
    counts = dict(tp=tp, fp=fp, fn=fn, tn=tn, undecided=up + un)
    result.update(counts, counts_unweighted=dict(zip(counts, _unweighted(y, s, threshold))),
                  precision=_ratio(tp, tp + fp), recall=_ratio(tp, tp + fn + up),
                  f1=_f1(tp, fp, fn + up),
                  precision_bounds=[_ratio(tp, tp + fp + un),
                                    _ratio(tp + up, tp + fp + up)],
                  recall_bounds=[_ratio(tp, positive), _ratio(tp + up, positive)],
                  f1_bounds=[_f1(tp, fp + un, fn + up), _f1(tp + up, fp, fn)])
    return result


def rows_no_group(rows):
    return ((label, score, weight) for label, score, _, weight in rows)


def _unweighted(y, s, threshold):
    tp, fp, fn, tn, up, un = _point(y, s, [1] * len(y), threshold)
    return tp, fp, fn, tn, up + un


def paired_bootstrap(labels, a, b, groups, weights, group_draws):
    """Consume shared group multiplicities produced by the frozen sampling design."""
    common = [x is not None and y is not None for x, y in zip(a, b, strict=True)]
    for scores in (a, b):
        if len(scores) != len(labels):
            raise ValueError("paired predictions differ in length")
    joined = [(y, x, z, g, w) for y, x, z, g, w, keep in
              zip(labels, a, b, groups, weights, common, strict=True) if keep and y is not None]
    y, x, z, g, w = list(map(list, zip(*joined))) if joined else ([], [], [], [], [])

    def difference(draw_weights, minimum_groups=2):
        ap_a = _ap(y, x, g, draw_weights, minimum_groups)
        ap_b = _ap(y, z, g, draw_weights, minimum_groups)
        return None if ap_a is None or ap_b is None else ap_a - ap_b

    point = difference(w)
    values, unsupported = [], 0
    draws = 0
    for draw in group_draws:
        draws += 1
        weighted = [weight * draw.get(group, 0) for group, weight in zip(g, w, strict=True)]
        value = None if point is None else difference(weighted, minimum_groups=1)
        if value is None:
            unsupported += 1
        else:
            values.append(value)
    leave_one_out = {omit: difference([0 if group == omit else weight for group, weight
                                       in zip(g, w, strict=True)]) for omit in sorted(set(g))}
    return dict(difference=point, common_explicit_rows=len(y),
                common_ap_a=_ap(y, x, g, w), common_ap_b=_ap(y, z, g, w),
                interval=None if not values else np.quantile(values, [.025, .975]).tolist(),
                unsupported_draws=unsupported, unsupported_proportion=_ratio(unsupported, draws),
                leave_one_group_out=leave_one_out)


def validate_prediction_ids(ids, by_id):
    if len(set(ids)) != len(ids) or set(ids) != set(by_id):
        raise ValueError("reference and prediction ID sets differ")
    scores = [by_id[id_] for id_ in ids]
    if any(score is not None and (type(score) not in (int, float) or not 0 <= score <= 1)
           for score in scores):
        raise ValueError("working scores must be null or finite values in [0, 1]")
    return scores


def design_weight(group_probability, conditional_target_probability):
    probabilities = (group_probability, conditional_target_probability)
    if not all(type(p) in (int, float) and 0 < p <= 1 for p in probabilities):
        raise ValueError("both inclusion probabilities must be in (0, 1]")
    return 1 / math.prod(probabilities)


def _normalize_dim_aps(ap_by_dim):
    if isinstance(ap_by_dim, dict):
        if set(ap_by_dim) != set(DIMENSIONS):
            raise ValueError("policy macro AP requires exact R/C/A/E keys")
        return {dim: ap_by_dim[dim] for dim in DIMENSIONS}
    values = list(ap_by_dim)
    if len(values) != len(DIMENSIONS):
        raise ValueError("policy macro AP requires four R/C/A/E values")
    return dict(zip(DIMENSIONS, values, strict=True))


def policy_macro_ap(ap_by_dim):
    """Strict 4-dimension policy macro AP; returns None if any dimension lacks support."""
    normalized = _normalize_dim_aps(ap_by_dim)
    values = [normalized[dim] for dim in DIMENSIONS]
    return None if None in values else sum(values) / len(values)


def policy_macro_ap_summary(ap_by_dim):
    """Report strict 4-dim macro AP alongside explicit NA dimensions and descriptive subset mean."""
    normalized = _normalize_dim_aps(ap_by_dim)
    estimable = [dim for dim in DIMENSIONS if normalized[dim] is not None]
    na_dims = [dim for dim in DIMENSIONS if normalized[dim] is None]
    strict = policy_macro_ap(normalized)
    descriptive = (sum(normalized[dim] for dim in estimable) / len(estimable)
                   if estimable else None)
    return dict(strict_macro_ap=strict, denominator=len(DIMENSIONS),
                estimable_dimensions=estimable, na_dimensions=na_dims,
                estimable_mean_descriptive=descriptive)


def policy_primary_and_macro_ap_summary(ap_by_dim, primary_dim="R"):
    """Side-by-side summary for POLICY-STUDY/1.1: primary R AP (denom=1) and strict 4-dim macro AP."""
    if primary_dim not in DIMENSIONS:
        raise ValueError(f"unknown primary dimension: {primary_dim}")
    normalized = _normalize_dim_aps(ap_by_dim)
    exploratory = [dim for dim in DIMENSIONS if dim != primary_dim]
    return dict(
        primary_dimension=primary_dim,
        primary_macro_ap=normalized[primary_dim],
        primary_denominator=1,
        exploratory_dimensions=exploratory,
        exploratory_aps={dim: normalized[dim] for dim in exploratory},
        strict_4dim_macro_ap=policy_macro_ap(normalized),
        strict_4dim_summary=policy_macro_ap_summary(normalized),
    )


def evaluate_cell(references, predictions, threshold, representative):
    """Score one dimension on the custodian side using already frozen predictions."""
    ids = [row["opaque_eval_id"] for row in references]
    scores = validate_prediction_ids(ids, predictions)
    groups = [row["group_id"] for row in references]
    labels = [row["label"] for row in references]
    if any(label is not None and (type(label) is not int or label not in (0, 1)) for label in labels):
        raise ValueError("reference labels must be 0/1/null")
    weights = ([design_weight(row["group_probability"], row["conditional_target_probability"])
                for row in references] if representative else [1] * len(ids))
    return metrics(labels, scores, groups, threshold, weights)
