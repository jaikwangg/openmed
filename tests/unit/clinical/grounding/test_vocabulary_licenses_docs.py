"""Acceptance checks for the vocabulary license page.

The page documents current behaviour, so these checks pin both the page and the
behaviour it describes: every listed module exists, restricted vocabularies stay
out of process, and the RxNorm loader does not filter on ``SAB``.
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path

import pytest
import yaml

from openmed.clinical.grounding import (
    AthenaResolver,
    RestrictedVocabularyError,
    RestrictedVocabularyLoaderError,
    RxNormLoader,
    UserKeyVocabularyLoader,
    ground,
    validate_vocabulary_loader,
)

ROOT = Path(__file__).resolve().parents[4]
DOCS = ROOT / "docs"
PAGE = DOCS / "clinical" / "vocabulary-licenses.md"
PAGE_ROUTE = "clinical/vocabulary-licenses.md"
VOCABULARIES = (
    "ICD-10-CM",
    "ICD-11",
    "LOINC",
    "RxNorm",
    "HPO",
    "OncoTree",
    "OMOP vocabularies (Athena)",
    "SNOMED CT",
    "UMLS",
    "CPT",
)
# Distinctive sentences from publisher notices that must be linked, not copied.
COPIED_LICENSE_TEXT = (
    "This material contains content from LOINC",
    "LOINC is copyright",
    "This product uses publicly available data courtesy",
    "Attribution-NoDerivs 3.0 IGO",
)
_LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
_MODULE_RE = re.compile(r"`(openmed/[a-z0-9_/]+\.py)`(?: \(`([A-Za-z_]+)`\))?")


def _text() -> str:
    return PAGE.read_text(encoding="utf-8")


def _flat_text() -> str:
    return " ".join(_text().split())


def _matrix_rows() -> dict[str, str]:
    rows: dict[str, str] = {}
    for line in _text().splitlines():
        if not line.startswith("| ") or line.startswith(("| Vocabulary", "| ---")):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows[cells[0]] = line
    return rows


def _publication() -> dict:
    return yaml.safe_load(
        (DOCS / "brand" / "system" / "publication.yml").read_text(encoding="utf-8")
    )


def _conso_row(rxcui: str, sab: str, tty: str, term: str, suppress: str = "N"):
    fields = [""] * 18
    fields[0] = rxcui
    fields[1] = "ENG"
    fields[6] = "Y"
    fields[11] = sab
    fields[12] = tty
    fields[13] = rxcui
    fields[14] = term
    fields[16] = suppress
    return "|".join(fields) + "|"


def test_matrix_has_one_row_per_vocabulary_with_an_official_link() -> None:
    rows = _matrix_rows()

    assert tuple(rows) == VOCABULARIES
    for name, row in rows.items():
        links = [link for link in _LINK_RE.findall(row) if link.startswith("https")]
        assert links, name


def test_page_links_license_terms_instead_of_copying_them() -> None:
    text = _flat_text()

    for sentence in COPIED_LICENSE_TEXT:
        assert sentence not in text, sentence


def test_cited_modules_and_classes_exist() -> None:
    cited = _MODULE_RE.findall(_text())

    assert len({path for path, _ in cited}) >= 12
    for path, name in cited:
        assert (ROOT / path).is_file(), path
        if name:
            module = importlib.import_module(path.removesuffix(".py").replace("/", "."))
            assert hasattr(module, name), f"{path} has no {name}"


def test_rxnorm_loader_does_not_filter_on_sab(tmp_path: Path) -> None:
    release = tmp_path / "rxnorm"
    release.mkdir()
    (release / "RXNCONSO.RRF").write_text(
        "\n".join(
            [
                _conso_row("100", "RXNORM", "IN", "synthetic ingredient"),
                _conso_row("200", "MTHSPL", "SU", "synthetic source term"),
                _conso_row("300", "RXNORM", "IN", "synthetic obsolete", "O"),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    loader = RxNormLoader(release)

    assert loader.resolve_one("synthetic ingredient") is not None
    # A non-RXNORM source row is indexed too, which is the documented caveat.
    assert loader.resolve_one("synthetic source term") is not None
    assert loader.resolve_one("synthetic obsolete") is None
    assert "does not filter on `SAB`" in _flat_text()


def test_cpt_stays_out_of_process() -> None:
    with pytest.raises(RestrictedVocabularyError):
        ground("example finding", systems=["cpt"])

    default = AthenaResolver.__init__.__kwdefaults__
    assert default == {"include_cpt4": False}
    assert '`ground(..., systems=["cpt"])` raises' in _flat_text()


def test_restricted_loader_is_refused_by_the_registry(tmp_path: Path) -> None:
    table = tmp_path / "aliases.tsv"
    table.write_text(
        "code\tpreferred_term\nSYN-1\tsynthetic finding\n", encoding="utf-8"
    )
    loader = UserKeyVocabularyLoader("snomed", table, license_key="synthetic")

    assert loader.restricted_license is True
    with pytest.raises(RestrictedVocabularyLoaderError):
        validate_vocabulary_loader(loader)


def test_restricted_loader_requires_a_license_key(tmp_path: Path) -> None:
    table = tmp_path / "aliases.tsv"
    table.write_text("code\tpreferred_term\nSYN-1\tsynthetic\n", encoding="utf-8")

    with pytest.raises(RestrictedVocabularyError):
        UserKeyVocabularyLoader("umls", table, license_key=" ")


def test_local_links_resolve_to_published_pages() -> None:
    publication = _publication()
    published = set(publication["classification"]["navigated"]) | set(
        publication["classification"]["link_only"]
    )
    links = [
        link
        for link in _LINK_RE.findall(_text())
        if not link.startswith(("http://", "https://", "#"))
    ]

    assert "../grounding.md" in links
    for link in links:
        target = (PAGE.parent / link.split("#", 1)[0]).resolve()
        assert target.is_file(), link
        assert target.relative_to(DOCS.resolve()).as_posix() in published, link


def test_page_is_in_the_navigation_and_linked_from_grounding() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    grounding = (DOCS / "grounding.md").read_text(encoding="utf-8")

    assert f"Vocabulary Licenses: {PAGE_ROUTE}" in nav
    assert PAGE_ROUTE in _publication()["classification"]["navigated"]
    assert f"]({PAGE_ROUTE})" in grounding
