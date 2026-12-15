# Vocabulary licenses and bring-your-own-license

OpenMed reads clinical vocabularies, but it does not ship their release files.
This page lists every vocabulary that OpenMed reads today, who publishes it,
which terms apply, and how OpenMed gets the data. It links to each publisher's
own license page and does not reproduce any license text. It is not legal
advice: OpenMed makes no licensing determination for you, and the publisher's
current terms always win over this summary.

The terms below were checked against the linked publisher pages in December
2026.

## License matrix

| Vocabulary | Publisher | License or terms | How OpenMed gets the data | OpenMed module |
| --- | --- | --- | --- | --- |
| ICD-10-CM | CDC National Center for Health Statistics ([ICD-10-CM](https://www.cdc.gov/nchs/icd/icd-10-cm/index.html)); CMS publishes the annual [code files](https://www.cms.gov/medicare/coding-billing/icd-10-codes) | Public domain, as recorded in `ICD10CM_LICENSE_NOTE` | Release files you supply | `openmed/clinical/grounding/loaders/icd10cm_loader.py` (`Icd10cmLoader`) |
| ICD-11 | World Health Organization | [CC BY-ND 3.0 IGO](https://icd.who.int/docs/icd-api/license/) and the [ICD-11 license agreement](https://icd.who.int/en/docs/icd11-license.pdf) | A snapshot you build from the WHO ICD-API with your own API client | `openmed/interop/icd11_api.py` |
| LOINC | Regenstrief Institute | [LOINC License](https://loinc.org/kb/license/), free of charge | Release files you supply | `openmed/clinical/grounding/loaders/loinc_loader.py` (`LoincLoader`) |
| RxNorm | U.S. National Library of Medicine | [RxNorm Terms of Service](https://www.nlm.nih.gov/research/umls/rxnorm/docs/termsofservice.html); see the [SAB caveat](#rxnorm-sab-caveat) | Release files you supply | `openmed/clinical/grounding/loaders/rxnorm_loader.py` (`RxNormLoader`) |
| HPO | Human Phenotype Ontology Consortium | [HPO license](https://human-phenotype-ontology.github.io/license.html) | Release files you supply | `openmed/clinical/grounding/loaders/hpo_loader.py` (`HPOVocabularyLoader`) |
| OncoTree | Memorial Sloan Kettering Cancer Center | [CC BY 4.0](https://github.com/cBioPortal/oncotree#license) | A JSON snapshot you supply (`OPENMED_ONCOTREE_PATH`) | `openmed/clinical/oncotree.py` (`load_oncotree`) |
| OMOP vocabularies (Athena) | OHDSI | [Athena](https://athena.ohdsi.org/): each vocabulary in a download keeps its own publisher's terms | An Athena export you download with your own account | `openmed/clinical/grounding/athena.py` (`AthenaResolver`) |
| SNOMED CT | SNOMED International | [Get SNOMED CT](https://www.snomed.org/get-snomed): free in Member territories, an affiliate license elsewhere | A normalized alias table you build under your license, or a terminology server you run | `openmed/clinical/grounding/restricted.py`, `openmed/interop/bridges/snomed_terminology_bridge.py` |
| UMLS | U.S. National Library of Medicine | [UMLS Metathesaurus License Agreement](https://www.nlm.nih.gov/research/umls/knowledge_sources/metathesaurus/release/license_agreement.html) | A normalized alias table or local `MRCONSO`/`MRMAP` files you supply | `openmed/clinical/grounding/restricted.py`, `openmed/clinical/grounding/crosswalk.py`, `openmed/interop/scispacy_linker.py`, `openmed/interop/quickumls.py` |
| CPT | American Medical Association | [CPT licensing FAQ](https://www.ama-assn.org/practice-management/cpt/cpt-licensing-frequently-asked-questions-faqs): any use needs a license from the AMA or an authorized distributor | Not read by the grounding API; Athena `CPT4` rows only on explicit opt-in | `openmed/clinical/grounding/api.py`, `openmed/clinical/grounding/athena.py` |

## What OpenMed bundles

The repository contains no terminology release data. Apart from synthetic test
and evaluation fixtures, the only vocabulary files in the `openmed` package are
the small CC0-1.0 starter crosswalks and alias tables in
`openmed/clinical/grounding/data/`. OpenMed maintains them itself, and each
file declares its license and a `redistributable` flag.

CPT, SNOMED CT and UMLS are never bundled or downloaded.
`UserKeyVocabularyLoader` is flagged `restricted_license = True`, and the
process-wide vocabulary registry refuses to register any loader with that
flag.

`VocabLoader` can fetch the free vocabularies in its registry (RxNorm,
ICD-10-CM, LOINC, HPO and MeSH) from their publishers. A fetch happens only
when local-only mode is off and you pin the expected SHA-256 or a checksum URL;
a checksum-free download is refused. With `local_only=True` or
`OPENMED_OFFLINE=1`, every vocabulary is read from local files only.
[Offline terminology grounding](../grounding.md) shows how to import and pin a
release.

## Publisher terms to know

### RxNorm SAB caveat

The NLM-created RxNorm names and codes are public domain, but the full RxNorm
release also carries rows from other terminology providers. Each
`RXNCONSO.RRF` row names its source in the `SAB` column. Rows with
`SAB=RXNORM` are NLM's normalized names and codes; rows from other sources keep
their own Source Restriction Level under section 12 of the UMLS license. NLM
asks for a free UMLS license to download the full monthly and weekly releases,
and publishes a Current Prescribable Content subset that does not require one.

`RxNormLoader` keeps English rows and drops suppressed (`O`) rows, but it does
not filter on `SAB`. If you pass the full release, it indexes rows from every
source in the file. To stay with NLM-created content, pass the prescribable
subset or filter `RXNCONSO.RRF` to `SAB=RXNORM` before loading. NLM also asks
products that use RxNorm data to acknowledge NLM; the wording is on the terms
page.

### LOINC notice and no-alteration rule

The LOINC License asks any product or document that includes LOINC content to
carry the notice from section 10 of the license, and says where that notice
must appear for printed, stored and web distributions. Copy the notice from the
license page itself rather than from a third-party source.

The license also forbids changing the name or contents of any field in the
LOINC Table and the other Group 1 artifacts, and the contents of fields in
Group 3 artifacts such as the Part and Answer files. `LoincLoader` only reads
the release you pass. If you build a smaller CSV or JSONL projection for
OpenMed, keep the LOINC field values unchanged.

### HPO, ICD-11 and OncoTree attribution

The HPO license page asks you to cite the HPO, to show the release date or
version when you display HPO files publicly, and not to alter the content or
its relationships. `HPO_LICENSE_NOTE` in the loader names CC BY 4.0; check the
publisher page above against the release you load.

ICD-11 attribution requirements are covered in
[ICD-11 offline grounding](../icd11-grounding.md#license-and-attribution).
OncoTree is attributed to Memorial Sloan Kettering Cancer Center under
CC BY 4.0.

## Bring your own license

For CPT, SNOMED CT and UMLS, and for any Athena vocabulary marked
"License required", OpenMed assumes that you hold the license and keep the data
inside your licensed environment:

1. Obtain the license from the publisher linked in the matrix. For SNOMED CT in
   a non-Member territory this is an affiliate license through SNOMED
   International's Member Licensing and Distribution Service; UMLS licensees
   also get SNOMED CT under appendix 2 of the UMLS license.
2. Download the release yourself and keep it in storage you control.
3. Give OpenMed only the rows it needs:
    - `UserKeyVocabularyLoader` reads a local CSV, TSV or JSONL alias table
      with `code`, `preferred_term` and optional `synonyms`. It does not parse
      vendor release dumps, so normalize them inside your environment.
    - `UMLSCrosswalk` reads local `MRCONSO` and `MRMAP` files for
      [ICD-10-CM and SNOMED CT crosswalks](code-crosswalk.md).
    - `SNOMEDTerminologyBridge` calls a FHIR terminology server that you
      operate; see the [SNOMED CT terminology bridge](../interop/snomed-terminology-bridge.md).
4. Pass an explicit license key. It is validated and discarded at once: it is
   not stored, logged, serialized, read from the environment or sent anywhere.

```python
from openmed.clinical.grounding import UserKeyVocabularyLoader, ground

snomed = UserKeyVocabularyLoader(
    "snomed",
    "/licensed/local/snomed_aliases.tsv",
    license_key="caller-supplied-proof",
)
grounded = ground(
    [{"text": "example finding", "start": 0, "end": 15}],
    systems=["snomed"],
    restricted_loaders={"snomed": snomed},
)
```

CPT stays out of process. `ground(..., systems=["cpt"])` raises
`RestrictedVocabularyError`, and `AthenaResolver` drops `CPT4` rows unless you
pass `include_cpt4=True` for a bundle you are licensed to use. See
[Concept grounding](concept-grounding.md) for the Athena and restricted
vocabulary APIs.
