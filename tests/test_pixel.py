"""Visible-only inputs and reproducible, bounded pixel mixtures for #40."""

from dataclasses import replace

import numpy as np
import pytest

from trustfill import runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import DATASETS, Case
from trustfill.storage import checksum, digest, save_json

torch = pytest.importorskip("torch")
from examples import equal, pixel
from research import pixel_diagnostics as diag
from research import pixel_fit as fit
from research import pixel_report as comparison


def sample(fold=2, channel="afm_height", number=0, kind="blobs", rep=0):
    image = f"{channel}_{fold}_{number}"
    y, x = np.indices((24, 24))
    truth = (0.25 * y + np.sin(x / 2)).astype(np.float32)
    truth[:2, :3] = np.nan
    hidden = (y >= 18) | ((x == 8) & (y >= 4))
    return Case(
        f"{channel}/{image}/{kind}/{rep}",
        channel,
        image,
        f"group_{fold}_{number}",
        fold,
        kind,
        rep,
        123,
        truth,
        hidden,
    )


def inputs(case):
    x = make_input(case, {}, 152026)
    return x, {
        name: np.where(x.mask, 1 + i * 0.5, x.image).astype(np.float32)
        for i, name in enumerate(pixel.names(x.dataset))
    }


def expanded(x, means):
    base, center, scale = pixel.planes(x.image, x.mask, x.dataset, means)
    f, active = pixel.features(
        torch.from_numpy(base[None]), torch.tensor([DATASETS.index(x.dataset)])
    )
    return f.numpy()[0], active.numpy()[0], center, scale


@pytest.mark.parametrize("channel", DATASETS)
def test_features_are_visible_only_and_never_receive_ids(channel):
    case = sample(channel=channel)
    x, means = inputs(case)
    f, active, m, s = expanded(x, means)
    assert f.shape == (18, 24, 24)
    assert m == pytest.approx(np.nanmean(x.image))
    assert s == pytest.approx(np.nanstd(x.image))
    np.testing.assert_array_equal(f[10], x.mask)
    assert f[11, 23, 0] == pytest.approx(np.log1p(6) / np.log(33))
    assert f[12, 23, 0] == pytest.approx(6 / 24)
    assert f[12, 17, 0] == 0
    assert np.all(f[13 + DATASETS.index(channel)] == 1)
    assert np.all(f[13:].sum(axis=0) == 1)
    assert f[4, 23, 0] == pytest.approx(0.5 / s)
    assert active.tolist() == [True, True, True, channel == "stem"]
    if channel != "stem":
        assert not f[[3, 6, 8, 9]].any()
    # Make the original gaps and H indistinguishable by replacing both.
    changed = replace(
        x, image=np.where(x.mask, 1e5, x.image), seed=888, mask_kind="lakes"
    )
    np.testing.assert_array_equal(f, expanded(changed, means)[0])
    other = replace(
        case,
        truth=np.where(case.holdout, 1e6, case.truth),
        case_id="other",
        image_id="new",
        group_id="new",
        fold=0,
    )
    np.testing.assert_array_equal(f, expanded(make_input(other, {}, 987), means)[0])


def test_no_hidden_or_invalid_member_can_slip_through():
    x, means = inputs(sample(channel="stem"))
    with pytest.raises(ValueError, match="Expected"):
        expanded(x, {n: v for n, v in means.items() if n != "fourier"})
    with pytest.raises(ValueError, match="channel"):
        pixel.names("unknown")
    with pytest.raises(ValueError, match="visible"):
        expanded(replace(x, mask=np.ones_like(x.mask)), means)
    means["harmonic"][-1, -1] = np.nan
    with pytest.raises(ValueError, match="Invalid mean"):
        expanded(x, means)
    means["harmonic"][-1, -1] = 0
    means["patch"][6, 4] += 1
    with pytest.raises(ValueError, match="Changed observations"):
        expanded(x, means)


@pytest.mark.parametrize("kind,count", [("point", 556), ("cnn", 33092)])
@pytest.mark.parametrize("channel", ["stem", "pfm_amplitude"])
def test_convexity_prior_and_inactive_softmax(kind, count, channel):
    model = pixel.network(kind)
    assert sum(p.numel() for p in model.parameters()) == count
    x, means = inputs(sample(channel=channel))
    means["nlm"][x.mask] = 200
    mean, maps, route = pixel.mix(model, x, means)
    assert route == ("stem" if channel == "stem" else "common")
    np.testing.assert_allclose(maps[0], 6 / (5 + len(means)), rtol=1e-6)
    np.testing.assert_allclose(maps.sum(axis=0), 1, atol=1e-6)
    assert np.all(maps >= 0)
    stack = np.stack(list(means.values()))
    expected = np.average(stack, axis=0, weights=[6] + [1] * (len(means) - 1))
    np.testing.assert_allclose(mean, expected, rtol=1e-6)
    assert np.all(mean >= stack.min(axis=0)) and np.all(mean <= stack.max(axis=0))
    np.testing.assert_array_equal(mean[~x.mask], x.image[~x.mask])
    if channel != "stem":
        assert not maps[3].any()
        with torch.no_grad():
            model[-1].bias[3] = 1e7
        np.testing.assert_array_equal(pixel.mix(model, x, means)[1], maps)
    with torch.no_grad():
        model[-1].bias[1] = -torch.inf
    mean, maps, route = pixel.mix(model, x, means)
    assert route == "harmonic_fallback"
    np.testing.assert_array_equal(mean, means["harmonic"])
    assert np.all(maps[0] == 1)


def test_constant_scale_and_identical_predictions():
    case = sample()
    constant = replace(case, truth=np.full_like(case.truth, 17))
    x, means = inputs(constant)
    for mu in means.values():
        mu[x.mask] = 50
    features, _, m, s = expanded(x, means)
    assert (m, s) == (17, 1)
    assert features[0].max() == 8
    for kind in ("point", "cnn"):
        mean, _, _ = pixel.mix(pixel.network(kind), x, means)
        np.testing.assert_array_equal(mean, means["harmonic"])


def checkpoint(folder, case, model):
    path = folder / "model.pt"
    torch.save(
        {"kind": "point", "names": pixel.NAMES, "state": model.state_dict()}, path
    )
    save_json(
        folder / "training.json",
        {
            "train_images": [case.image_id],
            "architecture": "point",
            "sha256": checksum(path),
            "config_sha256": digest(pixel.settings()),
        },
    )
    return path


def test_checkpoint_and_frozen_adapter_on_new_input(tmp_path):
    trained = sample()
    path = checkpoint(tmp_path, trained, pixel.network("point"))
    method = dict(
        pixel.settings()["method"], checkpoint=str(path), params={"device": "cpu"}
    )
    with pytest.raises(ValueError, match="outside current Train"):
        runner.model_config(method, [sample(0)], 1, tmp_path, 0)
    config, _ = runner.model_config(method, [trained], 1, tmp_path, 0)
    predict = pixel.build(config)
    x = make_input(sample(0, "stem"), {}, 152026)
    p = checked_prediction(x, predict(x))
    members = equal.run_candidates(
        equal.load_candidates(pixel.settings()["candidates"]), x
    )
    expected = np.average(
        [members[n].mean for n in pixel.NAMES], axis=0, weights=[6, 1, 1, 1]
    )
    np.testing.assert_allclose(p.mean, expected, rtol=1e-6, atol=1e-6)
    assert p.metadata["route"] == "stem"
    assert p.metadata["members"] == list(pixel.NAMES)
    assert p.metadata["solver_ok"]
    path.write_bytes(b"modified")
    with pytest.raises(ValueError, match="Incompatible"):
        pixel.build(config)


def test_case_loss_ignores_non_targets_and_matches_original_scale():
    c = sample()
    x, means = inputs(c)
    planes, ratio = fit.example(c, means, 152026)
    batch = torch.tensor(planes)[None]
    ratio = torch.tensor([ratio], dtype=torch.float32)
    channels = torch.tensor([0])
    model = pixel.network("point")
    mean = pixel.mix(model, x, means)[0]
    h = c.holdout
    expected = np.sqrt(np.mean((mean[h] - c.truth[h]) ** 2)) / np.ptp(
        c.truth[np.isfinite(c.truth)]
    )
    assert fit.losses(model, batch, ratio, channels).item() == pytest.approx(expected)
    gradients = []
    for value in (0, 1e6, np.nan):
        model.zero_grad()
        changed = batch.clone()
        changed[0, 7, ~h] = value
        loss = fit.losses(model, changed, ratio, channels, 0.0002, training=True)
        loss.sum().backward()
        gradients.append((loss.detach(), model[-1].weight.grad.clone()))
    for result in gradients[1:]:
        torch.testing.assert_close(result, gradients[0], rtol=0, atol=0)
    changed = replace(c, truth=np.where(h, 1e5, c.truth))
    packed, new_ratio = fit.example(changed, means, 152026)
    np.testing.assert_array_equal(planes[:7], packed[:7])
    assert new_ratio < ratio.item()


def test_case_weights_and_selection_pool_by_image_then_cell():
    cases = [sample(rep=i) for i in range(5)] + [sample(number=1), sample(kind="lakes")]
    np.testing.assert_allclose(fit.case_weights(cases), [0.05] * 5 + [0.25, 0.5])
    values = np.array([0] * 5 + [0.4, 1.0])
    choices = {"point": {4: values, 2: values}, "cnn": {2: values, 4: values * 2}}
    result = fit.choose(choices, cases)
    assert result["errors"]["point"][2] == pytest.approx(0.6)
    assert result["winner"] == "point"
    assert result["epochs"] == {"point": 2, "cnn": 2}
    choices["cnn"][4] = np.full(7, 0.5)
    assert fit.choose(choices, cases)["winner"] == "cnn"
    choices["point"][4] = np.full(7, np.nan)
    with pytest.raises(ValueError, match="Incomplete"):
        fit.choose(choices, cases)


def test_one_case_one_loss_no_pixel_pooling():
    cases = [sample(), sample(number=1)]
    cases[0].holdout[4:] = False
    cases[0].holdout[8, 8] = True
    models = pixel.network("point")
    examples = []
    for c, delta in zip(cases, (1, 3), strict=True):
        x, means = inputs(c)
        for mu in means.values():
            mu[x.mask] = np.nan_to_num(c.truth[x.mask]) + delta
        examples.append(fit.example(c, means, 152026))
    batch = torch.tensor(np.stack([z for z, _ in examples]))
    ratios = torch.tensor([v for _, v in examples])
    actual = fit.losses(models, batch, ratios, torch.tensor([0, 0]))
    span = np.ptp(cases[0].truth[np.isfinite(cases[0].truth)])
    np.testing.assert_allclose(
        actual.detach().numpy(), np.array([1, 3]) / span, rtol=1e-6
    )


def test_pilot_time_rule_depends_only_on_measurements():
    spec = pixel.settings()
    timing = {"fit_s": 9.0, "held_s": 2.0}
    p = {
        "train_cases": 1500,
        "held_cases": 720,
        "cases": 2220,
        "load_s": 10,
        "timings": {kind: timing for kind in spec["architectures"]},
        "seconds": 40,
    }
    assert fit.plan(p, spec)["limit"] == 8
    costs = fit.plan(p, spec)["estimates_s"]
    for cap in (4, 2):
        assert fit.plan(p, dict(spec, time_limit_s=costs[cap]))["limit"] == cap
    with pytest.raises(TimeoutError):
        fit.plan(p, dict(spec, time_limit_s=costs[2] - 1))


class ArtificialBank:
    sha256 = "synthetic"

    def __init__(self):
        self.seen = []

    def partition(self, mode, fold, role):
        assert role == "train"
        return self

    def means(self, c):
        self.seen.append(c.fold)
        return inputs(c)[1]


@pytest.mark.parametrize("outer", range(5))
def test_group_split_and_exact_train_membership(outer):
    pytest.importorskip("sklearn")
    cases = [sample(k, ch) for k in range(5) for ch in ("afm_height", "stem")]
    rows, splits = fit.train_cases(cases, "full", outer)
    assert len(splits) == 3
    assert {c.fold for c, _ in rows} == set(range(5)) - {outer, (outer + 1) % 5}
    assert sorted(i for _, held in splits for _, i in held) == list(range(len(rows)))
    for train, held in splits:
        assert not {c.group_id for c, _ in train} & {c.group_id for c, _ in held}
    cases[0] = replace(cases[0], group_id=cases[-1].group_id)
    with pytest.raises(ValueError, match="leaking|Leaking"):
        fit.train_cases(cases, "full", outer)


def test_end_to_end_artificial_train_refit_and_provenance(tmp_path):
    pytest.importorskip("sklearn")
    cases = [sample(k, ch) for k in range(5) for ch in ("afm_height", "stem")]
    bank = ArtificialBank()
    spec = pixel.settings()
    info = fit.fit_outer(
        tmp_path, bank, cases, "full", 0, spec, [2], float("inf"), "cpu"
    )
    assert set(bank.seen) == {2, 3, 4}
    folder = fit.directory(tmp_path, "standard", 0)
    for kind in spec["architectures"]:
        for seed in spec["seeds"]:
            path = fit.model_path(folder, kind, seed)
            model = pixel.load_model(path, "cpu")
            assert all(torch.isfinite(p).all() for p in model.parameters())
            assert torch.count_nonzero(model[-1].weight)
            meta = fit.oof.read(path.with_name("training.json"))
            assert meta["train_folds"] == [2, 3, 4]
            assert meta["inner_sha256"] == checksum(folder / "inner.json")
            assert meta["epochs"] == 2 and meta["seed"] == seed
    winner = fit.model_path(folder, info["winner"], spec["seeds"][0])
    assert checksum(winner) == checksum(folder / "model.pt")
    assert checksum(winner.with_name("training.json")) == checksum(
        folder / "training.json"
    )
    standard = fit.experiment(tmp_path, "standard")["methods"]["pixel"]
    full = fit.experiment(tmp_path, "full")["methods"]["pixel"]
    assert standard["checkpoint"] == full["checkpoint"]
    assert str(folder / "training.json") in standard["sources"]
    assert len(full["sources"]) == len(standard["sources"]) + 4
    assert set(pixel.settings()["candidates"].values()) <= set(full["sources"])
    save_json(tmp_path / "pixel" / "pilot.json", {"limit": 2})
    models, winner = comparison.checked_models(
        tmp_path, bank, cases, "standard", 0, "cpu"
    )
    assert len(models) == 6 and winner == info["winner"]
    inner = fit.oof.read(folder / "inner.json")
    inner["winner"] = "cnn" if winner == "point" else "point"
    save_json(folder / "inner.json", inner)
    with pytest.raises(ValueError, match="Incorrect inner model"):
        comparison.checked_models(tmp_path, bank, cases, "standard", 0, "cpu")
    table = fit.Table([(c, i) for i, c in enumerate(cases[4:])], bank, 152026, "cpu")
    with pytest.raises(TimeoutError):
        fit.fit(table, [(cases[4], 0)], [], "point", 11, spec, [2], 0)


def test_seams_switches_and_missing_edges_are_paired(tmp_path):
    c = replace(
        sample(),
        truth=np.array([[0, 1, 2, np.nan]], dtype=np.float32),
        holdout=np.array([[False, True, True, False]]),
    )
    means = {k: np.array([[0, 1, 2, 1e5]]) for k in diag.EDGE_METHODS}
    means["pixel"] = np.array([[0, 2, 1, -999]])
    maps = np.zeros((4, 1, 4))
    maps[0, :, :2] = 1
    maps[1, :, 2:] = 1
    result = diag.edges(c, means, maps)
    assert result["seam"]["edges"] == result["switch"]["edges"] == 1
    assert result["inside"]["edges"] == 1
    assert result["seam"]["pixel"] == 0.5
    assert result["inside"]["pixel"] == result["switch"]["pixel"] == 1
    assert result["seam"]["axes"] == result["inside"]["axes"] == 0
    assert result["inside"]["half_l1"] == 1
    assert result["inside"]["switch_rate"] == 1
    assert diag.edge_summary([(c, result)])["seam"]["pixel"] == 0.5
    maps[:] = 0.25
    assert "switch" not in diag.edges(c, means, maps)
    mask = c.holdout | np.isnan(c.truth)
    diag.save_maps(tmp_path, c, mask, maps)
    with np.load(
        tmp_path / "weights" / f"{c.case_id}.npz", allow_pickle=False
    ) as archive:
        np.testing.assert_array_equal(archive["weights"], maps)
        np.testing.assert_array_equal(archive["mask"], mask)


def test_same_candidate_set_and_oracle_not_a_gate_input():
    c = sample()
    x, means = inputs(c)
    models = {k: pixel.network(k) for k in ("point", "cnn")}
    with torch.no_grad():
        models["point"][-1].weight.uniform_(-0.2, 0.2)
    raw = means.copy()
    maps, _, _ = comparison.replay(x, means, models, "point")
    np.testing.assert_array_equal(
        means["equal"],
        np.mean(list(raw.values()), axis=0, dtype=float).astype(np.float32),
    )
    w = maps[:, x.mask].mean(axis=1, dtype=float)
    np.testing.assert_array_equal(
        means["image"], pixel.combine(x, raw, w[:, None, None])
    )
    assert np.any(means["image"][x.mask] != means["pixel"][x.mask])
    # Only the unattainable hard selection can see the substituted targets.
    for name in pixel.names(c.dataset):
        changed = replace(c, truth=np.where(c.holdout, means[name], c.truth))
        assert comparison.oracle(changed, means) == name
        new = raw.copy()
        changed_x = make_input(changed, {}, 152026)
        comparison.replay(changed_x, new, models, "point")
        np.testing.assert_array_equal(new["pixel"], means["pixel"])
    with pytest.raises(ValueError, match="Missing selected"):
        comparison.replay(x, raw, {}, "point")


def test_synthetic_live_runner_and_calibration_match_replayed_gates(tmp_path):
    """Run the actual four adapters, calibrated runner and the OOF replay on CPU."""
    cases = [
        sample(fold=k, channel=d) for k in range(5) for d in ("stem", "afm_height")
    ]
    folder = fit.directory(tmp_path, "full", 0)
    folder.mkdir(parents=True)
    checkpoint(folder, cases[4], pixel.network("point"))
    cfg = fit.experiment(tmp_path, "standard")
    cfg["methods"]["pixel"]["params"]["device"] = "cpu"
    roles = runner.split(cases, cfg, 0)
    pairs = {}
    for name, method in cfg["methods"].items():
        rows = runner.rotation(
            name,
            method,
            roles,
            tmp_path,
            tmp_path / "cache" / name,
            152026,
            0,
            "standard",
        )
        for row in rows:
            assert row["status"] == "ok", row
            pairs.setdefault(row["case_id"], {})[name] = row

    class Live:
        def __init__(self):
            self.seen = []

        def read(self, case):
            self.seen.append(case.fold)
            x = make_input(case, {}, 152026)
            specs = {
                **pixel.settings()["candidates"],
                "axes": "configs/lookup_candidates.json",
                "patch_smooth": "configs/lookup_candidates.json",
            }
            if x.dataset != "stem":
                del specs["fourier"]
            result = equal.run_candidates(equal.load_candidates(specs), x)
            return (
                {k: p.mean for k, p in result.items()},
                {k: p.metadata for k, p in result.items()},
                {},
            )

    bank = Live()
    models = {
        "point": pixel.load_model(folder / "model.pt", "cpu"),
        "cnn": pixel.network("cnn"),
    }
    cal = comparison.calibrate(tmp_path, bank, cases, "standard", 0, models, "point")
    assert set(bank.seen) == {1}
    for c in roles["validation"]:
        x, means, _, routes, _, meta, _, _ = comparison.predict(
            c, bank, models, "point"
        )
        rows, arrays = comparison.check_scores(
            c, x, tmp_path, pairs[c.case_id], {}, means, cal, "point", routes
        )
        assert rows["pixel"]["nrmse"] == rows["point"]["nrmse"]
        assert rows["oracle"]["nrmse"] <= min(
            rows[n]["nrmse"] for n in pixel.names(c.dataset)
        )
        paths = list(diag.paths(c, arrays, meta, routes["point"], "point", [0.1] * 4))
        for name in ("patch", "nlm"):
            assert (
                sum(n for k, n, _ in paths if k.startswith(f"pixels/{name}/"))
                == c.holdout.sum()
            )
    save_json(tmp_path / "pixel" / "0" / "calibration.json", {})
    with pytest.raises(ValueError, match="Calibration differs"):
        comparison.calibrate(tmp_path, bank, cases, "standard", 0, models, "point")


def test_subsets_and_seed_spread_keep_identical_support():
    def record(n, with_fourier):
        scores = {name: [n, 2 * n] for name in (*comparison.COMPETITORS, "oracle")}
        scores["pixel_152027"] = [n + 1, 2 * n + 2]
        scores["pixel_152028"] = [n + 2, 2 * n + 4]
        if with_fourier:
            scores["fourier"] = [9, 10]
        return {
            "pixels": 1,
            "scores": scores,
            "inference_s": {"pixel": 0.1},
            "weights": [0.5, 0.25, 0.25, 0.0],
        }

    c = sample(0, "stem", kind="cutoff")
    assert set(comparison.subsets(c)) == {"all", "stem", "stem_cutoff"}
    mixed = [
        (c, record(1, True)),
        (sample(), record(2, False)),
        (sample(rep=1), record(4, False)),
    ]
    s = comparison.summarize(mixed)
    assert s["cases"] == 3 and s["groups"] == 2
    assert s["pixel"] == [2, 4]
    assert s["pixel_mean"] == [3, 6]
    assert s["pixel_sd"] == [1, 2]
    assert s["inference_s"]["pixel"] == pytest.approx(0.3)
    assert "fourier" not in s
    assert comparison.summarize(mixed[:1])["fourier"] == [9, 10]


def test_frozen_configs_reject_trained_base_and_corrupt_model(tmp_path):
    cfg = pixel.settings()
    specs = cfg["candidates"].copy()
    spec = fit.oof.read(specs["harmonic"])
    spec["methods"]["harmonic"]["checkpoint"] = "trained.pt"
    filename = tmp_path / "harmonic.json"
    save_json(filename, spec)
    specs["harmonic"] = str(filename)
    with pytest.raises(ValueError, match="training-free"):
        equal.load_candidates(specs)
    model = pixel.network("point")
    with torch.no_grad():
        model[-1].bias[0] = torch.nan
    corrupt = checkpoint(tmp_path, sample(), model)
    with pytest.raises(ValueError, match="Nonfinite"):
        pixel.load_model(corrupt, "cpu")


def test_changing_inner_holdout_labels_changes_scores_only():
    """An inner group's targets may measure progress, never update the network."""
    cases = [sample(k, "stem") for k in (3, 4, 2)]
    rows = [(c, i) for i, c in enumerate(cases)]
    table = fit.Table(rows, ArtificialBank(), 152026, "cpu")
    args = (
        table,
        rows[:2],
        rows[2:],
        "cnn",
        152026,
        pixel.settings(),
        [1, 2],
        float("inf"),
    )
    trained, scores, _ = fit.fit(*args)
    table.values[2, 7] += 100
    changed, later, _ = fit.fit(*args)
    assert later[1][0] > scores[1][0] and later[2][0] > scores[2][0]
    for a, b in zip(trained.parameters(), changed.parameters(), strict=True):
        torch.testing.assert_close(a, b, atol=0, rtol=0)


def test_raw_bank_reads_means_only_and_rejects_replaced_arrays(tmp_path):
    from research import pixel_bank

    mean = np.arange(64, dtype=np.float32).reshape(8, 8)
    expected = fit.oof.mean_hash(mean)
    path = tmp_path / "member.npz"
    # Object arrays would fail on access with allow_pickle=False.
    unused = np.array([None], dtype=object)
    np.savez(path, mean=mean, metadata=unused, std=unused, row=unused)
    np.testing.assert_array_equal(pixel_bank.checked_mean(path, expected), mean)
    np.savez(path, mean=mean + 1, metadata="{}", inference_s=0.1)
    for with_metadata in (False, True):
        with pytest.raises(ValueError, match="OOF"):
            pixel_bank.checked_mean(path, expected, with_metadata)
    catalog = pixel_bank.catalog()
    assert catalog["harmonic"]["commit"].startswith("f0fd88e")
    assert set(catalog) == {*pixel.NAMES, "axes", "patch_smooth"}
    assert all(not spec["model"]["checkpoints"] for spec in catalog.values())


def test_bank_restricts_access_by_role_case_and_member(tmp_path):
    from research import pixel_bank

    c = sample()
    _, means = inputs(c)
    members = {}
    for n in (*pixel.names(c.dataset), "axes", "patch_smooth"):
        key = "harmonic" if n == "harmonic" else "lookup"
        path = (
            tmp_path
            / "strongweight/sources"
            / key
            / "full-run"
            / n
            / str(c.fold)
            / f"{c.case_id}.npz"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        mu = means.get(n, means["patch"])
        np.savez(path, mean=mu, metadata="{}", inference_s=0.1)
        members[n] = {
            "path": str(path.relative_to(tmp_path)),
            "sha256": fit.oof.mean_hash(mu),
            "nrmse": 1e4,
        }
    train = pixel_bank.Partition(tmp_path, [(c, members)], "train")
    assert set(train.means(c)) == set(means)
    assert all(len(entry) == 2 for entry in train.files[c.case_id].values())
    with pytest.raises(KeyError):
        train.means(sample(0))
    with pytest.raises(ValueError, match="evaluation partition"):
        train.read(c)
    held = pixel_bank.Partition(tmp_path, [(c, members)], "validation")
    assert set(held.read(c)[0]) == set(members)
    with pytest.raises(ValueError, match="Train partition"):
        held.means(c)
    for wrong in (
        "../escape.npz",
        members["patch"]["path"],
        members["nlm"]["path"].replace("/2/", "/3/"),
    ):
        with pytest.raises(ValueError, match="another case"):
            pixel_bank.member_path(tmp_path, c, "nlm", {"path": wrong})
    (tmp_path / "pixel").mkdir()
    (tmp_path / "pixel/strongweight_oof.py").write_text(
        "raise RuntimeError('must never run')"
    )
    with pytest.raises(ValueError, match="reader"):
        pixel_bank.reader(tmp_path)


def test_group_sensitivity_omits_whole_groups_and_retains_all_cells():
    rows = []
    for c, value in (
        (sample(), 1),
        (sample(rep=1), 1),
        (sample(number=1), 5),
        (sample(number=2, channel="kpfm"), 0),
    ):
        values = {k: [0, 0] for k in ("harmonic", "selector", "image")}
        values["pixel"] = [value, value * 2]
        rows.append((c, {"scores": values}))
    result = comparison.group_sensitivity(rows)
    assert result["origins"] == 3 and result["comparable"] == 2
    assert result["ranges"]["harmonic"] == {"min": [0.5, 1.0], "max": [2.5, 5.0]}
    assert comparison.group_sensitivity(rows[:1])["ranges"] == {}
