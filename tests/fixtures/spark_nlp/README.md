# Spark NLP annotation offset fixtures

`annotations.jsonl` pins the offsets a Spark NLP annotation must carry for
tricky synthetic text, so the Spark NLP serializer can be checked against
known answers. All rows are synthetic; none contain real patient text.

## Offset conventions

OpenMed spans are half-open Unicode code point ranges: `start` is inclusive
and `end` is exclusive (see "Entity offsets are half-open" in
`docs/interop/annotation-interchange.md`).

Spark NLP annotations count UTF-16 code units, and their `end` is inclusive:

```python
def utf16(text: str, index: int) -> int:
    return len(text[:index].encode("utf-16-le")) // 2

begin = utf16(text, start)
end = utf16(text, stop) - 1
```

A character outside the Basic Multilingual Plane (most emoji, CJK Extension B)
is one code point but two UTF-16 code units, so every offset after it shifts by
one. A combining mark is its own code point and its own code unit; offsets are
never collapsed to grapheme clusters.

## Row fields

- `case_id`: stable row identifier
- `case`: what the row covers: `ascii`, `accented_latin`, `cjk`,
  `emoji_before`, `emoji_after` or `combining_mark`
- `synthetic`: always `true`
- `text`: synthetic source text
- `entity`: the annotated text, equal to `text[start:end]`
- `label`: entity label
- `start`, `end`: half-open code point span
- `spark_begin`, `spark_end`: expected Spark NLP `begin` and inclusive `end`
  in UTF-16 code units

## Validation

```bash
.venv/bin/python -m pytest tests/unit/interop/test_spark_nlp_fixtures.py -q
```

The test recomputes every row's Spark offsets from `text`, cross-checks them
against `convert_record_offsets()`, and checks that wrong offsets (code point
`begin`, exclusive `end`) are reported.
