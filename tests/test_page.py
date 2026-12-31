import json
import shutil
import subprocess
from pathlib import Path

import pytest

from chess_opening_analysis.page import main, pool

ROOT = Path(__file__).parent.parent


def test_pooling_weighs_by_precision_and_widens_when_periods_disagree() -> None:
    assert pool([(1.0, 0.0, 2.0)]) == pytest.approx((1, 0, 2))
    mean, low, high = pool([(1.0, 0.0, 2.0), (1.0, 0.0, 2.0)])
    assert (mean, high - low) == pytest.approx((1, 2 / 2**0.5))
    mean, low, high = pool([(1.0, 0.9, 1.1), (3.0, 2.8, 3.2)])
    assert mean == pytest.approx(1.4)
    assert high - low > 1


def test_data_is_up_to_date(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr("sys.argv", ["page", "--out", str(tmp_path / "data.json")])
    main()
    fresh = json.loads((tmp_path / "data.json").read_text())
    assert fresh == json.loads((ROOT / "docs/data.json").read_text())
    first = fresh["positions"][0]["moves"]
    # The one rare move that May confirmed, and only for specialists.
    assert first["b4"]["specialist"]["listed"] and not first["b4"]["new"]["listed"]
    assert first["e4"]["new"]["edge"] == [0, 0, 0]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_report_logic() -> None:
    result = subprocess.run(
        ["node", "--test", str(ROOT / "tests/report.test.mjs")], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout
