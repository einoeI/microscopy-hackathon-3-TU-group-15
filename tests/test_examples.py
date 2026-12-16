import numpy as np

from examples import free, probabilistic
from trustfill.api import Input


def test_templates():
    image = np.array([[1.0, np.nan], [3.0, 5.0]])
    x = Input(image, np.isnan(image), "stem", "blobs", {}, 41)
    assert free.predict(x).mean[0, 1] == 3
    a = probabilistic.predict(x)
    np.testing.assert_array_equal(a.samples, probabilistic.predict(x).samples)
    np.testing.assert_allclose(a.samples.mean(axis=0), a.mean)
    np.testing.assert_array_equal(a.mean[~x.mask], x.image[~x.mask])
