import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
# so tests can exercise the experiment entry points directly
sys.path.insert(0, str(ROOT / "experiments"))


@pytest.fixture(scope="session")
def dataset():
    """The authoritative reference_v2 delivery (read-only)."""
    from data_loader import Dataset
    ds = Dataset()
    assert len(ds.samples) >= 1, f"no samples loadable from {ds.root}: {ds.errors}"
    return ds


@pytest.fixture(scope="session")
def sample(dataset):
    return dataset.samples[0]


@pytest.fixture(scope="session")
def square():
    import numpy as np
    return np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]])


@pytest.fixture(scope="session")
def circle_factory():
    import numpy as np

    def make(radius=100.0, centre=(0.0, 0.0), n=4096, start_angle=0.0):
        th = start_angle + np.linspace(0.0, 2 * np.pi, int(n), endpoint=False)
        return np.column_stack([centre[0] + radius * np.cos(th),
                                centre[1] + radius * np.sin(th)])
    return make
