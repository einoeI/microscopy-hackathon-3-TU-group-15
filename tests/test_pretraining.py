import numpy as np
import pytest

from trustfill.pretraining import WARWICK, load_pretraining


def test_native_shapes_groups_and_visible_scaling(tmp_path):
    path = tmp_path / "warwick.npz"
    images = np.arange(3 * 96 * 96, dtype=np.float32).reshape(3, 96, 96)
    np.savez(
        path,
        images=images,
        sample_ids=["a", "b", "a"],
        source="synthetic",
        license="test",
    )
    d = load_pretraining(path)
    assert d.groups == {"a": [0, 2], "b": [1]}
    for kind in WARWICK:
        sample = d.example(0, "stem", kind, 3, lambda image, rng: image[:48, :72])
        x = sample.x
        assert x.image.shape == (48, 72)
        assert np.isnan(x.image[x.mask]).all()
        assert np.isnan(sample.target[~x.mask]).all()
        np.testing.assert_allclose(
            [np.nanmean(x.image), np.nanstd(x.image)], [0, 1], atol=1e-6
        )
        visible = images[0, :48, :72][~x.mask].astype(float)
        np.testing.assert_allclose(
            sample.target[x.mask],
            (images[0, :48, :72][x.mask] - visible.mean()) / visible.std(),
            rtol=1e-6,
        )
    for kind in ("cutoff", "lakes"):
        with pytest.raises(ValueError):
            d.example(0, "stem", kind, 1)


def test_cutoff_horizons_vary_reproducibly(tmp_path):
    path = tmp_path / "mos2.npz"
    np.savez(
        path,
        images=np.ones((1, 64, 64), dtype=np.float32),
        sample_ids=["a"],
        source="test",
        license="test",
    )
    d = load_pretraining(path)

    def starts():
        return [
            np.nonzero(d.example(0, "afm_height", "cutoff", s).holdout)[0].min()
            for s in range(40)
        ]

    assert len(set(starts())) == 5
    assert starts() == starts()
