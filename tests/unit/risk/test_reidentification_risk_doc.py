"""Guards for the references and thresholds in the re-identification guide."""

from __future__ import annotations

import re
from pathlib import Path

from openmed.risk.population import assess_population_risk

PAGE = Path(__file__).resolve().parents[3] / "docs" / "reidentification-risk.md"
_OFFICIAL_URL_RE = re.compile(
    r"\]\(https://(?:doi\.org/10\.|www\.iso\.org/|www\.ema\.europa\.eu/)[^)\s]+\)"
)


def _section(heading: str) -> str:
    text = PAGE.read_text(encoding="utf-8")
    assert f"\n{heading}\n" in text, f"missing section: {heading}"
    level = len(heading.split(" ", 1)[0])
    body = text.split(f"\n{heading}\n", 1)[1]
    return re.split(rf"\n#{{1,{level}}} ", body, maxsplit=1)[0]


def test_every_reference_has_a_title_year_and_official_url() -> None:
    entries = [
        " ".join(entry.split())
        for entry in re.split(r"^- ", _section("## References"), flags=re.M)[1:]
    ]

    assert len(entries) == 9
    for entry in entries:
        assert re.search(r"\*[^*]+\*", entry), entry
        assert re.search(r"\((?:19|20)\d{2}\)|:20\d{2}\.", entry), entry
        assert _OFFICIAL_URL_RE.search(entry), entry


def test_thresholds_paragraph_names_its_source_and_stays_advisory() -> None:
    text = " ".join(_section("### Thresholds").split())

    assert "sets no number" in text
    assert "0.09" in text
    assert "EMA/90915/2016" in text
    assert "advisory" in text


def test_singleton_rate_matches_its_documented_definition() -> None:
    text = " ".join(_section("### Exact reference-population assessment").split())
    assert "`population_singleton_rate`, the share of sample units" in text
    assert "Units with no match (\\(F = 0\\)) are not included" in text

    # Reference frequencies: a -> 1, b -> 2, c -> 0.
    assessment = assess_population_risk(
        [{"region": "a"}, {"region": "b"}, {"region": "b"}, {"region": "c"}],
        [{"region": "a"}, {"region": "b"}, {"region": "b"}],
        ("region",),
        target_k_map=1,
        max_delta_presence=1.0,
    )

    assert assessment.population_singleton_count == 1
    assert assessment.population_singleton_rate == 0.25
    assert assessment.unmatched_sample_unit_count == 1
