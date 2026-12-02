"""Offline, content-free coverage for the synthetic waveform report example."""

from __future__ import annotations

import ast
import builtins
import importlib.util
import io
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from openmed.multimodal.aecg import AECG_NOTICE
from openmed.multimodal.edf import EDF_NOTICE
from openmed.multimodal.wfdb import WFDB_NOTICE

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "examples" / "multimodal" / "waveform_reports.py"
DOCS = ROOT / "docs" / "multimodal" / "edf-reader.md"
SENTINELS = (
    "SYNTHETIC_PATIENT",
    "Jane Example",
    "SYNTHETIC_RECORDING",
    "SYNTHETIC_ANNOTATION",
    "ECG II",
    "SYNTHETIC_RECORD_NAME",
    "/synthetic/private",
    "SYNTHETIC_COMMENT_NAME",
    "SYNTHETIC_AUXILIARY_TEXT",
    "SYNTHETIC-ID-0001",
    "SYNTHETIC Patient",
    "19000101",
    "20000101",
    "SYNTHETIC-NOTE",
    "patient@example.invalid",
)
ALLOWED_TEXT = {
    EDF_NOTICE,
    WFDB_NOTICE,
    AECG_NOTICE,
    "EDF+C",
    "not_verified",
    "rhythm",
    "edf_review_required",
}


def _load_example():
    spec = importlib.util.spec_from_file_location("waveform_reports", EXAMPLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _leaves(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from _leaves(child)
    elif isinstance(value, list):
        for child in value:
            yield from _leaves(child)
    else:
        yield value


def _run_example() -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EXAMPLE)],
        cwd=ROOT,
        input=b"EXTERNAL_INPUT_MUST_NOT_BE_READ\n",
        capture_output=True,
        timeout=30,
        check=True,
    )


def test_example_prints_stable_content_free_json():
    first, second = _run_example(), _run_example()
    assert first.stderr == b""
    assert first.stdout == second.stdout
    output = first.stdout.decode("utf-8")
    for sentinel in SENTINELS:
        assert sentinel not in output
    for leaf in _leaves(json.loads(output)):
        if isinstance(leaf, str) and leaf not in ALLOWED_TEXT:
            assert re.fullmatch(r"[0-9a-f]{64}", leaf), leaf
        else:
            assert isinstance(leaf, (bool, int, str)), leaf


def test_example_inputs_carry_the_withheld_sentinels():
    example = _load_example()
    header, signal, annotations = example.synthetic_wfdb()
    inputs = b"".join(
        (example.synthetic_edf(), header, signal, annotations, example.synthetic_aecg())
    )
    for sentinel in SENTINELS:
        assert sentinel.encode("utf-8") in inputs, sentinel


def test_example_reports_counts_and_review_gate():
    reports = _load_example().build_reports()
    assert reports["edf"] | {"notice": None} == {
        "format": "EDF+C",
        "signal_count": 1,
        "record_count": 2,
        "window_record_count": 2,
        "annotation_count": 2,
        "gap_count": 0,
        "patient": {"present": True, "anonymization_status": "not_verified"},
        "recording": {"present": True, "anonymization_status": "not_verified"},
        "notice": None,
        "review_required": True,
    }
    assert reports["edf_review"] == {
        "unconfirmed_refusal": "edf_review_required",
        "review_required": False,
        "notice": EDF_NOTICE,
    }
    wfdb = reports["wfdb"]
    assert (wfdb["signal_count"], wfdb["total_samples"]) == (2, 3)
    assert (wfdb["checksums_verified"], wfdb["annotation_count"]) == (2, 2)
    assert wfdb["annotation_text_present"] and wfdb["comments_present"]
    assert wfdb["notice"] == WFDB_NOTICE
    aecg = reports["aecg"]
    assert aecg["series"] == [{"kind": "rhythm", "lead_count": 2, "sample_count": 3}]
    assert aecg["demographics_present"] and aecg["annotations_present"]
    assert aecg["notice"] == AECG_NOTICE


def test_example_reads_and_writes_no_files_or_network(monkeypatch, capsys):
    example = _load_example()
    expected = _run_example().stdout.decode("utf-8")

    def refuse(*args, **kwargs):
        raise AssertionError("waveform example attempted I/O")

    for target, name in (
        (builtins, "open"),
        (io, "open"),
        (os, "open"),
        (socket, "create_connection"),
        (socket.socket, "connect"),
    ):
        monkeypatch.setattr(target, name, refuse)
    example.main()
    assert capsys.readouterr() == (expected, "")


def test_example_imports_only_openmed_and_stdlib():
    tree = ast.parse(EXAMPLE.read_text(encoding="utf-8"))
    roots = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert roots <= {"json", "struct", "openmed"}


@pytest.mark.parametrize(
    "snippet",
    (
        "(https://github.com/maziyarpanahi/openmed/blob/master/"
        "examples/multimodal/waveform_reports.py)",
        ".venv/bin/python examples/multimodal/waveform_reports.py",
    ),
)
def test_edf_reader_docs_link_the_example(snippet):
    assert snippet in DOCS.read_text(encoding="utf-8")
