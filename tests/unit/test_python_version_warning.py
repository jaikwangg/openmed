"""Tests for the Python 3.11 end-of-support notice at import time."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

_IMPORT_SCRIPT = """
import json
import sys
import warnings

sys.version_info = tuple(json.loads(sys.argv[1]))
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    for line in json.loads(sys.argv[2]):
        exec(line)
    import openmed
    import openmed
print(json.dumps([[w.category.__name__, str(w.message), w.filename] for w in caught]))
"""


def _import_warnings(
    version: tuple[int, int, int], *filters: str
) -> list[tuple[str, str, str]]:
    """Import OpenMed in a fresh interpreter that reports ``version``."""

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            _IMPORT_SCRIPT,
            json.dumps([*version, "final", 0]),
            json.dumps(filters),
        ],
        capture_output=True,
        check=True,
        text=True,
    )
    return [tuple(item) for item in json.loads(result.stdout)]


def test_python_311_import_emits_one_future_warning() -> None:
    caught = _import_warnings((3, 11, 5))

    assert len(caught) == 1
    category, message, filename = caught[0]
    assert category == "FutureWarning"
    assert "OpenMed 6.0" in message
    assert "Python 3.12" in message
    assert "4.3 LTS" in message
    # Attributed to the importing code, not to openmed/__init__.py.
    assert filename == "<string>"


@pytest.mark.parametrize("version", [(3, 12, 0), (3, 13, 1), (3, 15, 0)])
def test_newer_python_import_emits_no_warning(version: tuple[int, int, int]) -> None:
    assert _import_warnings(version) == []


def test_standard_filter_silences_the_notice() -> None:
    documented = (
        'warnings.filterwarnings("ignore", message="OpenMed 6.0 requires", '
        "category=FutureWarning)"
    )

    assert _import_warnings((3, 11, 5), documented) == []
