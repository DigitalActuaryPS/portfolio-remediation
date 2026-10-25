import json, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def results():
    f = ROOT / "outputs/reports/key_results.json"
    if not f.exists():
        pytest.skip("run `make all` first")
    return json.loads(f.read_text())


@pytest.fixture(scope="session")
def root():
    return ROOT
