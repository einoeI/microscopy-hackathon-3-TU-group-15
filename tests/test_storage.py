import importlib
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from trustfill.api import Prediction
from trustfill.storage import (
    checksum,
    encode,
    fingerprint,
    load_prediction,
    save_prediction,
)


@pytest.fixture
def adapter_package(tmp_path, monkeypatch):
    package = tmp_path / "cache_test_adapters"
    package.mkdir()
    (package / "__init__.py").write_text("")
    monkeypatch.syspath_prepend(str(tmp_path))
    yield package
    for name in list(sys.modules):
        if name == package.name or name.startswith(package.name + "."):
            sys.modules.pop(name)


def hashed(result, path):
    return result["files"][os.path.relpath(path)]


def test_fingerprint_keeps_evaluator_files_and_structure():
    result = fingerprint({}, [0])
    expected = {
        str(path)
        for path in Path("trustfill").glob("*.py")
        if path.stem not in {"report", "outputs", "__main__", "pretraining"}
    }
    assert set(result) == {"files", "checkpoints"}
    assert set(result["files"]) == expected
    assert list(result["files"]) == sorted(result["files"])
    assert result["checkpoints"] == {}


@pytest.mark.parametrize("entry", ["predict", "train", "factory"])
def test_fingerprint_tracks_configured_module(adapter_package, entry):
    source = adapter_package / "simple.py"
    source.write_text("def predict(x):\n    return x\n")
    method = {entry: "cache_test_adapters.simple:predict"}
    before = fingerprint(method, [0])
    assert hashed(before, source) == checksum(source)
    source.write_text("def predict(x):\n    return x + 1\n")
    assert fingerprint(method, [0]) != before


def test_fingerprint_tracks_decorated_module_and_wrapper(adapter_package):
    wrapper = adapter_package / "decorators.py"
    wrapper.write_text(
        "from functools import wraps\n"
        "def decorate(function):\n"
        "    @wraps(function)\n"
        "    def wrapper(x):\n"
        "        return function(x)\n"
        "    return wrapper\n"
    )
    source = adapter_package / "decorated.py"
    code = (
        "from .decorators import decorate\n@decorate\ndef predict(x):\n    return x\n"
    )
    source.write_text(code)
    method = {"predict": "cache_test_adapters.decorated:predict"}
    before = fingerprint(method, [0])
    assert hashed(before, source) == checksum(source)
    assert hashed(before, wrapper) == checksum(wrapper)
    source.write_text(code + "# changed adapter\n")
    assert fingerprint(method, [0]) != before
    source.write_text(code)
    wrapper.write_text(wrapper.read_text() + "# changed wrapper\n")
    assert fingerprint(method, [0]) != before


def test_fingerprint_tracks_callable_instance(adapter_package):
    source = adapter_package / "callable.py"
    source.write_text(
        "class Adapter:\n"
        "    def __call__(self, x):\n"
        "        return x\n"
        "predict = Adapter()\n"
    )
    method = {"predict": "cache_test_adapters.callable:predict"}
    before = fingerprint(method, [0])
    assert hashed(before, source) == checksum(source)
    source.write_text(source.read_text() + "# changed class\n")
    assert fingerprint(method, [0]) != before


def test_fingerprint_tracks_transitive_and_lazy_helpers(adapter_package):
    helpers = adapter_package / "helpers"
    helpers.mkdir()
    initializer = helpers / "__init__.py"
    initializer.write_text("")
    constants = helpers / "constants.py"
    constants.write_text("VALUE = 1\n")
    ops = helpers / "ops.py"
    ops.write_text("from .constants import VALUE\ndef restore(x): return x + VALUE\n")
    lazy = helpers / "lazy.py"
    lazy.write_text("raise RuntimeError('lazy helper must not be executed')\n")
    source = adapter_package / "helpers_adapter.py"
    source.write_text(
        "from .helpers import ops\n"
        "def predict(x):\n"
        "    from .helpers.lazy import restore\n"
        "    return restore(ops.restore(x))\n"
    )
    method = {"predict": "cache_test_adapters.helpers_adapter:predict"}
    before = fingerprint(method, [0])
    for path in (source, initializer, constants, ops, lazy):
        assert hashed(before, path) == checksum(path)
        original = path.read_text()
        path.write_text(original + "# dependency changed\n")
        assert fingerprint(method, [0]) != before
        path.write_text(original)
    assert "cache_test_adapters.helpers.lazy" not in sys.modules
    assert fingerprint(method, [0]) == before


def test_fingerprint_tracks_absolute_imports(adapter_package):
    helper = adapter_package.parent / "cache_test_helper.py"
    helper.write_text("def restore(x): return x\n")
    source = adapter_package / "absolute.py"
    source.write_text(
        "def predict(x):\n"
        "    import cache_test_helper\n"
        "    return cache_test_helper.restore(x)\n"
    )
    method = {"predict": "cache_test_adapters.absolute:predict"}
    before = fingerprint(method, [0])
    assert hashed(before, helper) == checksum(helper)
    assert "cache_test_helper" not in sys.modules
    helper.write_text("def restore(x): return x + 1\n")
    assert fingerprint(method, [0]) != before


def test_other_loaded_methods_do_not_change_reference_fingerprint(adapter_package):
    source = adapter_package / "other.py"
    source.write_text("def predict(x): return x\n")
    reference = {"predict": "trustfill.reference:axes"}
    before = fingerprint(reference, [0])
    importlib.import_module("cache_test_adapters.other")
    fingerprint({"predict": "cache_test_adapters.other:predict"}, [0])
    source.write_text("def predict(x): return x + 1\n")
    assert fingerprint(reference, [0]) == before
    assert os.path.relpath(source) not in before["files"]


def test_fingerprint_tracks_resources_without_scanning_directories(tmp_path):
    explicit = tmp_path / "model.weights"
    param_file = tmp_path / "settings.json"
    directory = tmp_path / ".agents" / "private"
    directory.mkdir(parents=True)
    private = directory / "notes.txt"
    for path in (explicit, param_file, private):
        path.write_text("original")
    method = {
        "sources": [str(explicit)],
        "params": {
            "nested": {"settings": [str(param_file)]},
            "directory": str(directory),
            "device": "cpu",
        },
    }
    before = fingerprint(method, [0])
    assert hashed(before, explicit) == checksum(explicit)
    assert hashed(before, param_file) == checksum(param_file)
    assert os.path.relpath(private) not in before["files"]
    for path in (explicit, param_file):
        path.write_text("changed")
        assert fingerprint(method, [0]) != before
        path.write_text("original")
    private.write_text("private change")
    assert fingerprint(method, [0]) == before


def test_explicit_missing_sources_fail_closed(tmp_path):
    with pytest.raises(FileNotFoundError):
        fingerprint({"sources": [str(tmp_path / "missing.py")]}, [0])


def test_numpy_metadata_round_trip_without_pickle(tmp_path):
    metadata = {
        "iterations": np.int64(4),
        "nested": {"ready": np.bool_(True), "weights": [np.float32(0.5)]},
        "precise": np.longdouble(0.25),
    }
    prediction = Prediction(np.ones((2, 2), dtype=np.float32), metadata=metadata)
    path = tmp_path / "prediction.npz"
    save_prediction(path, prediction, 0.125)
    restored, seconds = load_prediction(path)
    assert restored.metadata == {
        "iterations": 4,
        "nested": {"ready": True, "weights": [0.5]},
        "precise": 0.25,
    }
    assert isinstance(metadata["iterations"], np.int64)
    np.testing.assert_array_equal(restored.mean, prediction.mean)
    assert seconds == 0.125


@pytest.mark.parametrize("value", [np.float32(np.nan), np.float32(np.inf)])
def test_numpy_metadata_still_rejects_nonfinite_values(value):
    with pytest.raises(ValueError):
        encode({"value": value})


def test_numpy_metadata_does_not_silently_stringify_unsupported_values():
    with pytest.raises(TypeError):
        encode({"array": np.ones(2)})
