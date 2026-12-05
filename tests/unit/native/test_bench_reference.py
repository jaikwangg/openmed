"""Smoke tests for the pure-Python reference benchmark script.

These check structure only. They never assert a duration: shared runners vary
too much for timing thresholds to mean anything (see docs/testing.md).
"""

from __future__ import annotations

import json
import math
import socket

import pytest

from scripts.native import bench_reference

HELPERS = {
    "snap_span_to_graphemes",
    "iter_grapheme_clusters",
    "viterbi_decode",
    "normalize_unicode_with_offsets",
}


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("bench_reference must not open sockets")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def write_corpus(tmp_path, payload):
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def valid_payload():
    return json.loads(bench_reference.DEFAULT_CORPUS.read_text(encoding="utf-8"))


def test_one_repetition_prints_the_summary_shape(capsys, no_network):
    assert bench_reference.main(["--repeat", "1", "--number", "1"]) == 0

    summary = json.loads(capsys.readouterr().out)

    assert summary["schema_version"] == bench_reference.SCHEMA_VERSION
    assert set(summary) == {"schema_version", "corpus", "environment", "helpers"}
    assert set(summary["corpus"]) == {
        "name",
        "version",
        "samples",
        "code_points",
        "sha256",
    }
    assert summary["corpus"]["name"] == "bench_corpus_v1"
    assert summary["corpus"]["samples"] == 5
    assert len(summary["corpus"]["sha256"]) == 64
    assert set(summary["helpers"]) == HELPERS
    for name, entry in summary["helpers"].items():
        assert set(entry) == {"median_seconds_per_pass", "repeat", "number"}, name
        assert isinstance(entry["median_seconds_per_pass"], float), name
        assert entry["repeat"] == 1
        assert entry["number"] == 1


def test_default_corpus_is_synthetic_and_covers_every_script():
    corpus = bench_reference.load_corpus(bench_reference.DEFAULT_CORPUS)

    assert "synthetic" in corpus["header"]["note"].lower()
    assert {sample["script"] for sample in corpus["samples"]} == (
        bench_reference.REQUIRED_SCRIPTS
    )


def test_summary_carries_no_corpus_text_or_paths(capsys):
    bench_reference.main(["--repeat", "1", "--number", "1"])
    out = capsys.readouterr().out

    for sample in valid_payload()["samples"]:
        assert sample["text"] not in out
    assert str(bench_reference.REPO_ROOT) not in out


def test_every_case_calls_its_helper_on_every_sample(monkeypatch):
    texts = [sample["text"] for sample in valid_payload()["samples"]]
    cases = bench_reference.build_cases(texts)
    calls = dict.fromkeys(HELPERS, 0)

    def counting(name):
        real = getattr(bench_reference, name)

        def wrapper(*args, **kwargs):
            calls[name] += 1
            return real(*args, **kwargs)

        return wrapper

    for name in HELPERS:
        monkeypatch.setattr(bench_reference, name, counting(name))

    assert set(cases) == HELPERS
    for name, func in cases.items():
        before = dict(calls)
        func()
        assert calls[name] - before[name] >= len(texts), name


def test_synthetic_logprobs_are_deterministic_and_normalized():
    first = bench_reference.synthetic_logprobs(4, 9)

    assert first == bench_reference.synthetic_logprobs(4, 9)
    for row in first:
        assert sum(math.exp(value) for value in row) == pytest.approx(1.0)


def test_corpus_header_must_say_synthetic(tmp_path):
    payload = valid_payload()
    payload["header"]["note"] = "Sample text."

    with pytest.raises(ValueError, match="synthetic"):
        bench_reference.load_corpus(write_corpus(tmp_path, payload))


def test_corpus_must_cover_every_script(tmp_path):
    payload = valid_payload()
    payload["samples"] = [s for s in payload["samples"] if s["script"] != "Arabic"]

    with pytest.raises(ValueError, match="missing scripts: Arabic"):
        bench_reference.load_corpus(write_corpus(tmp_path, payload))


def test_corpus_samples_need_text(tmp_path):
    payload = valid_payload()
    payload["samples"][0]["text"] = ""

    with pytest.raises(ValueError, match="has no text"):
        bench_reference.load_corpus(write_corpus(tmp_path, payload))


@pytest.mark.parametrize("flag", ["--repeat", "--number"])
def test_repetition_counts_must_be_positive(flag):
    with pytest.raises(ValueError, match="at least 1"):
        bench_reference.main([flag, "0"])
