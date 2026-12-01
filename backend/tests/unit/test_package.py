import importlib

import campopt

SUBPACKAGES = ["sim", "lake", "model", "policy", "llm", "evaluation", "db", "api", "worker"]


def test_version() -> None:
    assert campopt.__version__ == "0.1.0"


def test_subpackages_import() -> None:
    for name in SUBPACKAGES:
        importlib.import_module(f"campopt.{name}")
