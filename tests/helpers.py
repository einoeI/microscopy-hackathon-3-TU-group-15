"""Shared checks and synthetic inputs for the offline tests."""

import json
from dataclasses import replace
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Case, Input, Prediction, Reconstructor
from trustfill.storage import checksum, digest, encode, save_json


def assert_masked_prediction(
    predict: Reconstructor,
    x: Input,
    *,
    hidden=1e30,
    repeat_seed=None,
    metadata_keys=None,
) -> Prediction:
    """Compare raw predictions before the runner can restore measured pixels."""
    image, mask = x.image.copy(), x.mask.copy()
    payload = np.where(mask, hidden, image)
    seed = x.seed if repeat_seed is None else repeat_seed
    altered = replace(x, image=payload.copy(), seed=seed)

    p = predict(x)
    repeat = predict(altered)
    np.testing.assert_array_equal(x.image, image)
    np.testing.assert_array_equal(x.mask, mask)
    np.testing.assert_array_equal(altered.image, payload)
    np.testing.assert_array_equal(p.mean[~mask], image[~mask])
    np.testing.assert_array_equal(p.mean, repeat.mean)
    if metadata_keys is None:
        np.testing.assert_equal(p.metadata, repeat.metadata)
    else:  # Timed solvers only promise deterministic decisions, not timings.
        for key in metadata_keys:
            np.testing.assert_equal(p.metadata[key], repeat.metadata[key])
    json.dumps(p.metadata, allow_nan=False)
    assert np.isfinite(checked_prediction(x, p).mean).all()
    return p


def write_cutoff_source(source, *, noise_seed=None):
    """Five images per channel, with the last three scan lines missing."""
    source.mkdir()
    rng = np.random.default_rng(noise_seed) if noise_seed is not None else None
    for channel in DATASETS:
        meta, arrays = [], {}
        for i in range(5):
            name = f"{channel}_{i:04d}"
            if rng is None:
                truth = np.arange(400, dtype=np.float32).reshape(20, 20) + i
            else:
                truth = rng.normal(size=(24, 25)).astype(np.float32)
            truth[-3:] = np.nan
            arrays[name + "__masked"] = truth
            arrays[name + "__mask"] = np.isnan(truth)
            meta.append({"id": name, "mask_kind": "cutoff"})
        np.savez(source / f"{channel}.npz", **arrays)
        (source / f"{channel}_manifest.json").write_text(json.dumps(meta))


def assert_rejects_bad_pairs(run, report):
    """Alter one property of a valid set of saved predictions at a time."""
    path = run / "results.json"
    original = path.read_bytes()
    rows = json.loads(original)
    first, *rest = rows
    prediction = Path(first["prediction"])
    original_prediction = prediction.read_bytes()
    try:
        for bad, reason in [
            (rest, "Missing validation"),
            (rows + [first], "Invalid pair"),
            ([dict(first, fold=(first["fold"] + 1) % 5), *rest], "Invalid pair"),
            ([dict(first, calibration_id="wrong"), *rest], "Invalid pair"),
            ([dict(first, inference_s=first["inference_s"] + 1), *rest], "unpaired"),
        ]:
            path.write_text(json.dumps(bad))
            with pytest.raises(ValueError, match=reason):
                report(run)

        # Both rows agree. Only the seed derived from the case can expose the error.
        wrong_seed = dict(first, seed=first["seed"] ^ 1)
        path.write_text(json.dumps([wrong_seed, *rest]))
        with np.load(prediction, allow_pickle=False) as archive:
            arrays = dict(archive)
        arrays["row"] = encode(wrong_seed)
        np.savez(prediction, **arrays)
        with pytest.raises(ValueError, match="unpaired"):
            report(run)
    finally:
        path.write_bytes(original)
        prediction.write_bytes(original_prediction)


def bank_case(fold, rep=0):
    dataset = "stem" if fold % 2 else "topography"
    image = f"{dataset}-{fold}"
    key = f"{dataset}/{image}/blobs/{rep}"
    truth = np.arange(100, dtype=np.float32).reshape(10, 10)
    truth[0, 0] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[2:4, 4 + rep] = True
    return Case(key, dataset, image, image, fold, "blobs", rep, 34, truth, h)


def prediction_bank(root):
    """Two repeats per fold, with the original bank and its extra #69 columns."""
    from research import finalmix_generate as extra_models
    from research import finalmix_oof, lookup_oof, strongweight_generate
    from research import strongweight_oof as bank
    from trustfill import data

    cases = [bank_case(f, r) for f in range(data.FOLDS) for r in (0, 1)]
    info = strongweight_generate.provenance()
    catalog = lookup_oof.catalog() | info["catalog"]
    assert digest(catalog) == bank.CATALOG_SHA256
    extra = {n: extra_models.candidate(n) for n in extra_models.COMMITS}

    def partitions(folder, columns):
        hashes = {}
        for fold in range(data.FOLDS):
            part = folder / f"{fold}.json"
            rows = {}
            for c in cases:
                if c.fold != fold:
                    continue
                members = {
                    n: {"path": n, "sha256": "abc", "nrmse": 0.1}
                    for n in columns
                    if n not in ("fourier", "cs") or c.dataset == "stem"
                }
                rows[c.case_id] = dict(
                    bank._identity(c, info["seed"]),
                    members=members,
                    input_sha256=data._input_hash(c.truth, c.holdout),
                )
            save_json(part, rows)
            hashes[str(fold)] = checksum(part)
        return hashes

    old, new = root / finalmix_oof.BASE / bank.FOLDER, root / finalmix_oof.FOLDER
    base = dict(
        info,
        catalog=catalog,
        split_id=bank._split_id(cases),
        parts=partitions(old, catalog),
    )
    save_json(old / "index.json", base)
    extension = dict(
        base,
        catalog=catalog | extra,
        base_sha256=digest(base),
        parts=partitions(new, extra),
    )
    save_json(new / "index.json", extension)
    return cases


def probe_members(parent, names, values):
    """Constant candidates that reject leaked or changed measurements on every probe."""
    from examples.equal import Candidate

    def predict(child):
        assert child.mask[parent.mask].all()
        assert np.isnan(child.image[child.mask]).all()
        visible = ~child.mask
        assert np.isfinite(child.image[visible]).all()
        np.testing.assert_array_equal(child.image[visible], parent.image[visible])
        return Prediction(np.where(child.mask, child.config["value"], child.image))

    return {
        name: Candidate(predict, {"value": value}, DATASETS, MASKS)
        for name, value in zip(names, values, strict=True)
    }


def mixture_policy(names, include_tv=False, **active):
    """Populate every cell, keeping the eligible zero-weight columns."""
    cells = {}
    for d in DATASETS:
        weights = dict.fromkeys(names(d, include_tv), 0.0) | active
        cells[d] = {m: {"route": "channel", "weights": weights.copy()} for m in MASKS}
    return {"tv": include_tv, "cells": cells}


def fixed_model(tv=False):
    from examples import fixedweight

    return mixture_policy(fixedweight.names, tv, harmonic=0.7, axes=0.3)


def edge_case():
    """Two held pixels next to one original gap."""
    truth = np.array([[np.nan, 2, 4], [1, 2, 3]], dtype=np.float32)
    holdout = np.array([[0, 1, 1], [0, 0, 0]], dtype=bool)
    return Case("key", "stem", "tile", "group", 1, "blobs", 0, 42, truth, holdout)


def grouped_cells(repeats, datasets=DATASETS):
    """One image per group in each channel. Repeat counts can differ by group."""
    base = edge_case()
    for dataset, mask in product(datasets, MASKS):
        for i, count in enumerate(repeats):
            image = f"{dataset}-{i}"
            for rep in range(count):
                yield (
                    i,
                    replace(
                        base,
                        dataset=dataset,
                        mask_kind=mask,
                        image_id=image,
                        group_id=f"g{i}",
                        replicate=rep,
                        case_id=f"{image}/{mask}/{rep}",
                    ),
                )


def winning_scopes(gain=0.002):
    """Independent scopes for #32. Without STEM only the sign must survive."""

    def row(n, groups, width):
        return dict(
            cases=n,
            groups=groups,
            omissions=groups,
            delta=[-gain, 0],
            high=[-gain / 2, 0],
            width=[width, 0],
        )

    return {"all": row(3660, 94, gain / 2), "without_stem": row(3090, 75, 1.5 * gain)}


def winning_pairs(names):
    return {name: {"all": winning_scopes()} for name in names}


def selection_rows(scores):
    """Mean multiplier one only after averaging repeats, then images, then cells.

    Two images in the first cell average to two. The next cell scores zero.
    The rest have one image each with multiplier one.
    """
    special = {0: ((0, 0, 0, 0, 5), (3,)), 1: ((0,),)}
    rows = []
    for i, (d, mask) in enumerate(product(DATASETS, MASKS)):
        for image, repeats in enumerate(special.get(i, ((1,),))):
            for rep, factor in enumerate(repeats):
                key = f"{d}/{mask}/{image}/{rep}"
                c = SimpleNamespace(
                    dataset=d, mask_kind=mask, image_id=str(image), case_id=key
                )
                rows.append((c, {n: v * factor for n, v in scores.items()}))
    return rows


def region_cell(n=2):
    weights = [1 / n] * n
    return dict(
        cell=weights,
        regions=[weights.copy() for _ in range(3)],
        route="cell",
        routes=["region"] * 3,
    )


def region_model(choice, panels=None):
    if panels is None:
        common = ("gmrf_aniso", "harmonic", "wavelet", "nlm")
        panels = {
            d: sorted((*common, "fourier" if d == "stem" else "patch"))
            for d in DATASETS
        }
    cells = {
        d: {m: region_cell(len(names)) for m in MASKS} for d, names in panels.items()
    }
    return dict(choice=dict(choice), panels=panels, cells=cells)


def choice_file(root, spec, methods):
    doc = dict(manifest=spec["manifest"], catalog_sha256=digest(spec), methods=methods)
    path = root / f"calibration-{digest(doc)}.json"
    save_json(path, doc)
    return path
