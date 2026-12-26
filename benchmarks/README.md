# Offline screening benchmark

Run from the checkout with Python 3.10+ and no dependencies.

```sh
python -m benchmarks.relevance
python -m benchmarks.relevance --split dev
python -m benchmarks.relevance --predictions
```

All 64 records in [synthetic.tsv](synthetic.tsv) are invented for this repository
and covered by its MIT license. No paper text, identifiers, search results or
third-party data were imported. Each row is an intent paired with a fictional
title, publication year and optional short abstract. The final two fields are
a judgment and its reason, never inputs to the screener.

The same author wrote and labeled these scenarios before running the baseline,
independently of model outputs. There was no second annotator or blind human review.
The five development intents include two directional questions, age constraints,
terminology shared across fields, date limits and partial matches. Three additional
intents (anxiety, sleep quality and crops) are held out as whole groups for
regression testing. No random sampling, relative dates or generated examples
are involved. Keep these records fixed when comparing revisions.

## Judgment rubric

* **in_scope** requires evidence for the requested topic, population and outcome.
  Either field can establish relevance. Synonyms, mixed cohorts with a qualifying
  group, and studies reporting null results qualify. For directional questions,
  look for the proposed exposure preceding or predicting the outcome, or a test
  of that effect. This measures relevance, not proof of causation.
* **adjacent** covers related work with an unconfirmed or different population,
  missing endpoint, background mention, or unclear direction (including purely
  cross-sectional associations).
* **out_of_scope** covers unrelated work, wrong discipline or organ, incompatible
  disease subtype, a clearly reversed relationship or a publication outside the
  inclusive year window. A shared population alone is insufficient.

The runner exercises the public `screen_only` pipeline on each record at the
default 0.70 minimum coverage, with an explicit Settings object, no cache, LLM
or access resolution. It blocks socket connections and name lookups. This isolates
lexical screening from search, ranking quality, metadata enrichment and access.
Fixed fixtures deliberately include difficult contrasts and are mostly biomedical.
These results cannot estimate live search precision or real-world recall.

## Metrics and baseline

The matrix counts gold rows by predicted columns, both in the order in scope,
adjacent, out of scope. Exact matches count all three labels. Micro precision,
recall and F1 treat only in scope as positive, so accepting an adjacent paper
counts as a false positive. A zero denominator gives zero.

[baseline.tsv](baseline.tsv) stores the raw predictions on
`ee67f56d9d22b8ad3ea719fa6b6adbd95d36f008` before screening changes.
To reproduce them with Git and a POSIX shell from the current checkout, run
the same driver against an isolated copy of the old package.

```sh
base=$(mktemp -d)
git archive ee67f56d9d22b8ad3ea719fa6b6adbd95d36f008 papersplease | tar -x -C "$base"
cp -R benchmarks "$base/"
(cd "$base" && python -m benchmarks.relevance --predictions) | diff -u benchmarks/baseline.tsv -
```

## Results

Same corpus and settings before and after the age and directional evidence checks.
The development baseline produced nine false positives. Three were association
or cross-sectional reports and three had missing or misleading age evidence.
Those six motivated the changes. Held-out predictions were inspected only after
choosing the rules. These cases are now public regression tests.

| Split | Rules | Precision | Recall | F1 | False positives | Exact | Matrix |
|---|---|---:|---:|---:|---:|---:|---|
| Dev | baseline | .625 | 1.000 | .769 | 9 | 31/40 | 15,0,0 / 8,6,0 / 1,0,10 |
| Dev | revised | .833 | 1.000 | .909 | 3 | 37/40 | 15,0,0 / 2,12,0 / 1,0,10 |
| Held out | baseline | .643 | 1.000 | .783 | 5 | 16/24 | 9,0,0 / 5,2,1 / 0,2,5 |
| Held out | revised | 1.000 | 1.000 | 1.000 | 0 | 21/24 | 9,0,0 / 0,7,1 / 0,2,5 |
| All | baseline | .632 | 1.000 | .774 | 14 | 47/64 | 24,0,0 / 13,8,1 / 1,2,15 |
| All | revised | .889 | 1.000 | .941 | 3 | 58/64 | 24,0,0 / 2,19,1 / 1,2,15 |

The screener still accepts prognosis with incidental diagnosis (p4), an electrical
transformer (p5) and training without the requested growth outcome (h6). It rejects
an exercise-only lead (a7) and keeps two unrelated records as adjacent (g8, r7).
The held-out sample has only nine positives and shares failure patterns with
development. Broader independent annotation would be needed to estimate recall
loss from e.g. diverse age descriptions or direction implied by study design.
