"""janbase_queue: run the calib_ext self-tests under pytest."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "janbase_queue_test_calib_ext", Path(__file__).resolve().parents[1] / "janbase_queue" / "test_calib_ext.py"
)
_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(_mod)

for _name in dir(_mod):
    if _name.startswith("test_"):
        globals()[_name] = getattr(_mod, _name)
