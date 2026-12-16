"""Aggregate saved offline case metrics and compare against a fixed reference."""

import csv
from collections import defaultdict
from itertools import product
from math import fsum, isclose, isfinite
from pathlib import Path
from statistics import mean

from .api import DATASETS, MASKS
from .metrics import METRICS

_COVERAGE = ("coverage_50", "coverage_80", "coverage_95")
_RAW = METRICS + _COVERAGE
_BY_METHOD = ("method", "ranking_scope")
_COUNTS = (
    "n_cases_expected",
    "n_cases_ok",
    "n_cases_missing",
    "n_cases_error",
    "n_cases_empty",
    "n_image_masks",
    "n_ssim_windows",
    "n_pairs",
)
_DELTAS = tuple(f"delta_{metric}" for metric in METRICS)
_RANKINGS = ("reconstruction", "probabilistic")
_RANK_FIELDS = ("status", "primary", "rank", "score", "weighted_rank")
_RANK_COLUMNS = tuple(f"{name}_{field}" for name in _RANKINGS for field in _RANK_FIELDS)
_COLUMNS = _BY_METHOD + _COUNTS + _RAW + ("coverage_90_gap",) + _DELTAS + _RANK_COLUMNS
_GROUPS = tuple(product(DATASETS, MASKS))
_COMMON_NA = {
    "ssim": "no_full_reference_window",
    "pearson": "fewer_than_two_pixels",
    "unc_err_corr": "fewer_than_two_pixels",
}
_DIRECTIONS = {
    "identity": "lower",
    "one_minus_half": "higher",
    "ceiling_gap": "higher",
    "target_gap": "target",
}


def _finite(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


def _validate_config(config):
    if (
        "version" not in config
        or not isinstance(config.get("reference"), str)
        or not config["reference"]
    ):
        raise ValueError(
            "ranking configuration requires version and a non-empty reference"
        )
    if config.get("scaling") != "relative_loss":
        raise ValueError("ranking scaling must be relative_loss")
    metrics = config.get("metrics", {})
    if set(metrics) != set(METRICS):
        raise ValueError(
            f"unknown or missing ranking metrics: {sorted(set(metrics) ^ set(METRICS))}"
        )
    for metric, spec in metrics.items():
        loss = spec.get("loss")
        if loss not in _DIRECTIONS or spec.get("direction") != _DIRECTIONS[loss]:
            raise ValueError(f"{metric}: incompatible loss and direction")
        for transform, parameter in (
            ("ceiling_gap", "ceiling"),
            ("target_gap", "target"),
        ):
            if loss == transform and not _finite(spec.get(parameter)):
                raise ValueError(f"{metric}: {parameter} must be finite")
    rankings = config.get("rankings", {})
    if set(rankings) != set(_RANKINGS):
        raise ValueError("provide reconstruction and probabilistic rankings")
    for name, spec in rankings.items():
        weights = spec.get("weights", {})
        unknown = (set(weights) | {spec.get("primary")}) - set(METRICS)
        if unknown:
            raise ValueError(f"{name}: unknown weighted or primary metric: {unknown}")
        if any(not _finite(weight) or weight < 0 for weight in weights.values()):
            raise ValueError(f"{name}: weights must be finite and nonnegative")
        if any(weight > 1 for weight in weights.values()) or not isclose(
            fsum(weights.values()),
            1.0,
            rel_tol=0,
            abs_tol=1e-12,
        ):
            raise ValueError(f"{name}: weights must sum to one")


def _value(row, metric):
    value = row.get(metric)
    return value if _finite(value) else None


def _average(values):
    available = [value for value in values if value is not None]
    return mean(available) if available else None


def _aggregate(rows, fields):
    return {field: _average(row.get(field) for row in rows) for field in fields}


def _image_fields(rows, fields):
    by_image = defaultdict(list)
    for row in rows:
        by_image[row["image_id"]].append(row)
    return {
        image_id: _aggregate(members, fields) for image_id, members in by_image.items()
    }


def _fields_with_coverage(row):
    coverage = row["coverage_90"]
    row["coverage_90_gap"] = abs(coverage - 0.9) if coverage is not None else None
    return row


def _index(rows):
    expected = defaultdict(dict)
    indexed = defaultdict(dict)
    case_metadata = {}
    for row in rows:
        group = row["dataset"], row["mask_kind"]
        if group not in _GROUPS:
            raise ValueError(f"unknown dataset or mask kind: {group}")
        key = row["fold"], row["case_id"]
        identity = (*group, row["image_id"], row["replicate"])
        if case_metadata.setdefault(key, identity) != identity:
            raise ValueError(f"inconsistent metadata for case {key}")
        cases = indexed[row["method"], group]
        if key in cases:
            raise ValueError(f"duplicate result for {row['method']} on case {key}")
        cases[key] = row
        expected[group][key] = row
    return indexed, expected


def _ok(cases):
    return {key: cases[key] for key in sorted(cases) if cases[key]["status"] == "ok"}


def _valid_reason(row, metric):
    reason = row.get(f"{metric}_na_reason")
    return reason == "empty_holdout" or (
        metric in _COMMON_NA and reason == _COMMON_NA[metric]
    )


def _reference_availability(reference, n_expected, metric):
    if not n_expected:
        return "no_cases"
    if len(reference) != n_expected:
        return "reference_incomplete"
    values = [_value(row, metric) for row in reference.values()]
    if any(
        value is None and not _valid_reason(row, metric)
        for value, row in zip(values, reference.values())
    ):
        return "reference_metric_missing"
    return (
        "active"
        if any(value is not None for value in values)
        else "geometrically_unavailable"
    )


def _effective_weights(reference, n_expected, spec):
    availability = {
        metric: _reference_availability(reference, n_expected, metric)
        for metric in set(spec["weights"]) | {spec["primary"]}
    }
    active = {
        metric: weight
        for metric, weight in spec["weights"].items()
        if weight and availability[metric] == "active"
    }
    total = fsum(active.values())
    return {metric: weight / total for metric, weight in active.items()}, availability


def _loss(value, spec):
    match spec["loss"]:
        case "identity":
            return value
        case "one_minus_half":
            return (1 - value) / 2
        case "ceiling_gap":
            return spec["ceiling"] - value
        case "target_gap":
            return abs(spec["target"] - value)


def _group_rank(
    result, cases, reference, reference_avg, config, name, effective, availability
):
    n_expected = result["n_cases_expected"]
    spec = config["rankings"][name]
    primary = spec["primary"]
    required = {metric for metric, weight in spec["weights"].items() if weight} | {
        primary
    }
    if not n_expected:
        status = "no_cases"
    elif len(cases) != n_expected:
        status = "incomplete_cases"
    elif len(reference) != n_expected:
        status = "reference_incomplete"
    elif any(availability[metric] == "reference_metric_missing" for metric in required):
        status = "reference_metric_missing"
    elif any(
        (_value(cases[key], metric) is None) != (_value(row, metric) is None)
        or (_value(row, metric) is None and not _valid_reason(cases[key], metric))
        for key, row in reference.items()
        for metric in required
    ):
        status = "method_metric_missing_or_inconsistent"
    elif availability[primary] != "active":
        status = "primary_unavailable"
    else:
        status = "complete"
    result[f"{name}_status"] = status
    if status != "complete":
        return
    result[f"{name}_primary"] = result[primary]
    if not effective:
        return
    terms = []
    for metric, weight in effective.items():
        metric_spec = config["metrics"][metric]
        base_loss = _loss(reference_avg[metric], metric_spec)
        loss = _loss(result[metric], metric_spec)
        terms.append(
            weight * (base_loss - loss) / (base_loss + loss)
            if base_loss or loss
            else 0.0
        )
    result[f"{name}_score"] = fsum(terms)


def _pair_images(method, reference_name, group, cases, reference):
    images = defaultdict(list)
    for key in sorted(cases.keys() & reference.keys()):
        row, baseline = cases[key], reference[key]
        delta = {}
        for metric, field in zip(METRICS, _DELTAS):
            value, ref_value = _value(row, metric), _value(baseline, metric)
            delta[field] = (
                value - ref_value
                if value is not None and ref_value is not None
                else None
            )
        images[row["image_id"]].append(delta)
    for image_id, rows in sorted(images.items()):
        yield dict(
            method=method,
            reference=reference_name,
            dataset=group[0],
            mask_kind=group[1],
            image_id=image_id,
            n_pairs=len(rows),
            **_aggregate(rows, _DELTAS),
            **{
                f"n_pairs_{metric}": sum(row[field] is not None for row in rows)
                for metric, field in zip(METRICS, _DELTAS)
            },
        )


def _group_result(
    method, group, all_cases, expected, ranking_scope, reference, reference_name
):
    cases = _ok(all_cases)
    metrics = [
        dict(image_id=row["image_id"], **{field: _value(row, field) for field in _RAW})
        for row in cases.values()
    ]
    images = _image_fields(metrics, _RAW)
    pairs = list(_pair_images(method, reference_name, group, cases, reference))
    result = dict(
        method=method,
        dataset=group[0],
        mask_kind=group[1],
        ranking_scope=ranking_scope,
        n_cases_expected=len(expected),
        n_cases_ok=len(cases),
        n_cases_missing=len(expected) - len(all_cases),
        n_cases_error=len(all_cases) - len(cases),
        n_cases_empty=sum(
            row.get("nrmse_na_reason") == "empty_holdout" for row in cases.values()
        ),
        n_image_masks=len(images),
        n_ssim_windows=sum(row.get("ssim_windows", 0) for row in cases.values()),
        n_pairs=sum(pair["n_pairs"] for pair in pairs),
        **_aggregate(list(images.values()), _RAW),
        **_aggregate(pairs, _DELTAS),
    )
    for metric in METRICS:
        result[f"n_cases_{metric}"] = sum(row[metric] is not None for row in metrics)
        reasons = {
            row.get(f"{metric}_na_reason") or "metric_missing"
            for row in cases.values()
            if _value(row, metric) is None
        }
        if result["n_cases_error"]:
            reasons.add("case_error")
        if result["n_cases_missing"]:
            reasons.add("case_missing")
        if not expected:
            reasons.add("no_cases")
        result[f"{metric}_na_reason"] = "|".join(sorted(reasons)) or None
    return _fields_with_coverage(result), cases, pairs


def _summarize(groups, **scope):
    result = dict(
        **scope,
        n_groups_expected=len(groups),
        n_groups_scored=sum(group["nrmse"] is not None for group in groups),
        **{field: sum(group[field] for group in groups) for field in _COUNTS},
        **_aggregate(groups, _RAW + _DELTAS),
        **{
            f"n_groups_{metric}": sum(group[metric] is not None for group in groups)
            for metric in METRICS
        },
    )
    for name in _RANKINGS:
        complete = sum(group[f"{name}_status"] == "complete" for group in groups)
        result[f"{name}_n_groups_complete"] = complete
        result[f"{name}_status"] = (
            "complete" if complete == len(groups) else "incomplete_groups"
        )
        if complete == len(groups):
            result[f"{name}_primary"] = mean(
                group[f"{name}_primary"] for group in groups
            )
            scores = [group.get(f"{name}_score") for group in groups]
            if all(score is not None for score in scores):
                result[f"{name}_score"] = mean(scores)
    return _fields_with_coverage(result)


def _rank(rows, config):
    for name in _RANKINGS:
        eligible = [row for row in rows if row[f"{name}_status"] == "complete"]
        primary = config["rankings"][name]["primary"]
        spec = config["metrics"][primary]
        for source, target, key in (
            ("primary", "rank", lambda value, spec=spec: _loss(value, spec)),
            ("score", "weighted_rank", lambda value: -value),
        ):
            field = f"{name}_{source}"
            last = None
            available = [row for row in eligible if row.get(field) is not None]
            for position, row in enumerate(
                sorted(available, key=lambda row: key(row[field])), 1
            ):
                current = key(row[field])
                if last is None or not isclose(
                    current, last, abs_tol=1e-12, rel_tol=1e-12
                ):
                    rank = position
                    last = current
                row[f"{name}_{target}"] = rank


def _csv(directory, name, fields, rows):
    with (directory / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    field: row[field] if row.get(field) is not None else "NA"
                    for field in fields
                }
            )


def report(
    rows: list[dict],
    config: dict,
    directory: Path,
    *,
    comparison_unit: str | None = None,
    calibration: str | None = None,
) -> None:
    """Write 5×6 group summaries and diagnostic or comparative rankings."""
    _validate_config(config)
    indexed, expected = _index(rows)
    directory.mkdir(parents=True, exist_ok=True)
    methods = sorted({row["method"] for row in rows})
    ranking_scope = (
        "diagnostic"
        if any(
            row.get("mode") in ("quick", "exploratory") or row.get("exploratory")
            for row in rows
        )
        else "comparison"
    )
    groups, paired, weights, datasets, overall = [], [], [], [], []
    by_method = defaultdict(dict)
    reference_name = config["reference"]
    for group in _GROUPS:
        reference = _ok(indexed[reference_name, group])
        members = []
        for method in methods:
            result, cases, pairs = _group_result(
                method,
                group,
                indexed[method, group],
                expected[group],
                ranking_scope,
                reference,
                reference_name,
            )
            members.append((result, cases))
            paired.extend(pairs)
            by_method[method][group] = result
        reference_avg = by_method[reference_name].get(group, {})
        for name, spec in config["rankings"].items():
            effective, availability = _effective_weights(
                reference, len(expected[group]), spec
            )
            for metric, weight in spec["weights"].items():
                weights.append(
                    {
                        "dataset": group[0],
                        "mask_kind": group[1],
                        "ranking": name,
                        "metric": metric,
                        "configured_weight": weight,
                        "effective_weight": effective.get(metric, 0.0),
                        "status": availability[metric] if weight else "configured_zero",
                    }
                )
            for result, cases in members:
                _group_rank(
                    result,
                    cases,
                    reference,
                    reference_avg,
                    config,
                    name,
                    effective,
                    availability,
                )
        group_rows = [result for result, _ in members]
        _rank(group_rows, config)
        groups.extend(group_rows)

    for dataset in DATASETS:
        subset = [
            _summarize(
                [by_method[method][dataset, kind] for kind in MASKS],
                method=method,
                dataset=dataset,
                ranking_scope=ranking_scope,
            )
            for method in methods
        ]
        _rank(subset, config)
        datasets.extend(subset)
    for method in methods:
        overall.append(
            _summarize(
                list(by_method[method].values()),
                method=method,
                ranking_scope=ranking_scope,
            )
        )
    _rank(overall, config)

    context = {}
    if comparison_unit is not None:
        context["comparison_unit"] = comparison_unit
    if calibration is not None:
        context["calibration"] = calibration

    def write(name, fields, rows):
        _csv(
            directory,
            name,
            tuple(context) + fields,
            [dict(row, **context) for row in rows],
        )

    group_fields = tuple(f"{metric}_na_reason" for metric in METRICS) + tuple(
        f"n_cases_{metric}" for metric in METRICS
    )
    summary_fields = (
        ("n_groups_expected", "n_groups_scored")
        + tuple(f"{name}_n_groups_complete" for name in _RANKINGS)
        + tuple(f"n_groups_{metric}" for metric in METRICS)
    )
    write("groups", ("dataset", "mask_kind") + _COLUMNS + group_fields, groups)
    write("datasets", ("dataset",) + _COLUMNS + summary_fields, datasets)
    write("overall", _COLUMNS + summary_fields, overall)
    write(
        "paired_differences",
        ("method", "reference", "dataset", "mask_kind", "image_id", "n_pairs")
        + _DELTAS
        + tuple(f"n_pairs_{metric}" for metric in METRICS),
        paired,
    )
    write(
        "effective_weights",
        (
            "dataset",
            "mask_kind",
            "ranking",
            "metric",
            "configured_weight",
            "effective_weight",
            "status",
        ),
        weights,
    )
    for metric in ("nrmse", "crps"):
        matrix = [
            dict(
                method=method,
                dataset=dataset,
                **{kind: by_method[method][dataset, kind][metric] for kind in MASKS},
            )
            for method, dataset in product(methods, DATASETS)
        ]
        write(f"matrix_{metric}", ("method", "dataset") + MASKS, matrix)

    incomplete = [
        dict(row, scope=scope, ranking=name, status=row[f"{name}_status"])
        for scope, summary in (
            ("group", groups),
            ("dataset", datasets),
            ("overall", overall),
        )
        for row in summary
        for name in _RANKINGS
        if row[f"{name}_status"] != "complete"
    ]
    write(
        "incomplete",
        ("scope", "method", "dataset", "mask_kind", "ranking", "status") + _COUNTS,
        incomplete,
    )
