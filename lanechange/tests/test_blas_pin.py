"""OpenBLAS 커널·스레드 고정(lanechange/__init__.py, DESIGN_IMPROVED_V3.md §6) 확인."""
import os
import subprocess
import sys


def test_package_pins_openblas_before_numpy():
    import lanechange  # noqa: F401
    assert os.environ["OPENBLAS_CORETYPE"]
    assert os.environ["OPENBLAS_NUM_THREADS"]


def test_pin_applies_in_fresh_process():
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENBLAS_")}
    code = "import lanechange, os, numpy; print(os.environ['OPENBLAS_CORETYPE'], os.environ['OPENBLAS_NUM_THREADS'])"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout.split()
    assert out == ["Haswell", "1"]


def test_existing_setting_is_respected():
    env = dict(os.environ, OPENBLAS_CORETYPE="Zen")
    code = "import lanechange, os; print(os.environ['OPENBLAS_CORETYPE'])"
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout.strip()
    assert out == "Zen"
