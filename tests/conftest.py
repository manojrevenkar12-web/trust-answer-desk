from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def world():
    w = yaml.safe_load((ROOT / "configs/world.yml").read_text())
    return {**w, "deals_per_quarter": 4, "quarters_per_split": 1}


@pytest.fixture(scope="session")
def cfg():
    return yaml.safe_load((ROOT / "configs/platform.yml").read_text())


@pytest.fixture(scope="session")
def company(world):
    from tad.world.company import build

    return build(world, 11)
