import os
import sys

import numpy as np
import pytest

CHALLENGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CHALLENGE not in sys.path:
    sys.path.insert(0, CHALLENGE)

import common as C  # noqa: E402


def _have_data():
    return all(os.path.exists(os.path.join(C.DEFAULT_DATA_DIR, f"{d}.npz")) for d in C.DATASETS)


@pytest.fixture(scope="session")
def real_samples():
    """All 122 masked challenge images (skips if challenge/data/ has not been downloaded)."""
    if not _have_data():
        pytest.skip("challenge/data/ not downloaded")
    return C.load_samples(C.DATASETS)


@pytest.fixture
def rng():
    return np.random.default_rng(1234)
