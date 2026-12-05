#!/usr/bin/env python3
"""Time the pure-Python offset and decoding helpers on a synthetic corpus.

The numbers are a baseline for comparing a future native core with the Python
reference it replaces. The script measures only; it gates nothing and makes no
network calls. Output is a JSON summary of per-pass medians on stdout.

Usage::

    python scripts/native/bench_reference.py [--repeat 5] [--number 20]

Each helper is timed with ``timeit`` over one pass of the corpus: ``number``
passes per sample, ``repeat`` samples, and the median sample divided by
``number`` is reported as ``median_seconds_per_pass``. The summary names the
corpus by name, version and SHA-256 only; it never echoes the corpus text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import timeit
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from openmed.core.decoding.spans import (
    iter_grapheme_clusters,
    snap_span_to_graphemes,
)
from openmed.core.decoding.viterbi import build_label_info, viterbi_decode
from openmed.core.text_normalize import normalize_unicode_with_offsets

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_VERSION = 1
DEFAULT_CORPUS = REPO_ROOT / "tests" / "fixtures" / "native" / "bench_corpus_v1.json"
DEFAULT_REPEAT = 5
DEFAULT_NUMBER = 20
REQUIRED_SCRIPTS = frozenset({"Latin", "CJK", "Devanagari", "Arabic", "Emoji"})
SNAP_STRIDE = 5
SNAP_WIDTH = 2
BENCH_ID2LABEL = {
    0: "O",
    1: "B-NAME",
    2: "I-NAME",
    3: "E-NAME",
    4: "S-NAME",
    5: "B-DATE",
    6: "I-DATE",
    7: "E-DATE",
    8: "S-DATE",
}


def load_corpus(path: Path) -> dict[str, Any]:
    """Load and validate the synthetic benchmark corpus."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    header = payload.get("header")
    if (
        not isinstance(header, dict)
        or "synthetic" not in str(header.get("note", "")).lower()
    ):
        raise ValueError(f"{path.name} header must document the corpus as synthetic")
    samples = payload.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError(f"{path.name} must contain a non-empty samples list")
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError(f"{path.name} samples must be objects")
        text = sample.get("text")
        if not isinstance(text, str) or not text:
            raise ValueError(f"{path.name} sample {sample.get('id')!r} has no text")
    missing = REQUIRED_SCRIPTS - {sample.get("script") for sample in samples}
    if missing:
        raise ValueError(
            f"{path.name} is missing scripts: {', '.join(sorted(missing))}"
        )
    return payload


def corpus_digest(texts: Sequence[str]) -> str:
    """Return a SHA-256 digest of the corpus texts, in order."""
    digest = hashlib.sha256()
    for text in texts:
        encoded = text.encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    return digest.hexdigest()


def synthetic_logprobs(token_count: int, class_count: int) -> list[list[float]]:
    """Return deterministic, normalized log-probabilities for ``token_count``."""
    rows: list[list[float]] = []
    for token in range(token_count):
        scores = [float((token * 7 + label * 3) % 11) for label in range(class_count)]
        peak = max(scores)
        log_total = peak + math.log(sum(math.exp(s - peak) for s in scores))
        rows.append([score - log_total for score in scores])
    return rows


def build_cases(texts: Sequence[str]) -> dict[str, Callable[[], object]]:
    """Return one callable per helper; each call is one pass over ``texts``."""
    snap_spans = [
        [
            (start, min(start + SNAP_WIDTH, len(text)))
            for start in range(0, len(text), SNAP_STRIDE)
        ]
        for text in texts
    ]
    label_info = build_label_info(BENCH_ID2LABEL)
    emissions = [
        synthetic_logprobs(
            sum(1 for _ in iter_grapheme_clusters(text)), len(BENCH_ID2LABEL)
        )
        for text in texts
    ]

    def snap() -> None:
        for text, spans in zip(texts, snap_spans):
            for start, end in spans:
                snap_span_to_graphemes(start, end, text)

    def clusters() -> None:
        for text in texts:
            for _ in iter_grapheme_clusters(text):
                pass

    def viterbi() -> None:
        for rows in emissions:
            viterbi_decode(rows, label_info=label_info, biases={})

    def normalize() -> None:
        for text in texts:
            normalize_unicode_with_offsets(text)

    return {
        "snap_span_to_graphemes": snap,
        "iter_grapheme_clusters": clusters,
        "viterbi_decode": viterbi,
        "normalize_unicode_with_offsets": normalize,
    }


def run_benchmark(corpus: dict[str, Any], *, repeat: int, number: int) -> dict:
    """Time every helper and return the JSON-ready summary."""
    if repeat < 1:
        raise ValueError("repeat must be at least 1")
    if number < 1:
        raise ValueError("number must be at least 1")
    texts = [sample["text"] for sample in corpus["samples"]]
    results: dict[str, dict[str, Any]] = {}
    for name, func in build_cases(texts).items():
        totals = timeit.Timer(func).repeat(repeat=repeat, number=number)
        results[name] = {
            "median_seconds_per_pass": statistics.median(totals) / number,
            "repeat": repeat,
            "number": number,
        }
    return {
        "schema_version": SCHEMA_VERSION,
        "corpus": {
            "name": corpus["header"].get("name"),
            "version": corpus["header"].get("version"),
            "samples": len(texts),
            "code_points": sum(len(text) for text in texts),
            "sha256": corpus_digest(texts),
        },
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
        },
        "helpers": results,
    }


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
    parser.add_argument("--number", type=int, default=DEFAULT_NUMBER)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    summary = run_benchmark(
        load_corpus(args.corpus), repeat=args.repeat, number=args.number
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
