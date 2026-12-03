# Assessment content workflow

The four version 1.0 banks contain 72 original draft items. They are deliberately
`status: draft` and `review: pending`; the API and importer expose only reviewed,
active items. Automated structural validation is not an owner review or a
psychometric validation.

From `backend/`, run `python -m nexgauge.content validate` to validate item ids,
skill/level alignment, option and answer-key shapes, unique stems, the three-item
group counts, and the one-single-choice maximum. `exact` answers use bounded,
case-folded, whitespace-normalized string matching; regular expressions are not
accepted. Explanations are only returned after submission.

## Owner review gate

Review every item and key in `docs/content-review/{pf,be,db,se}.md`. Confirm the
answer is correct and unambiguous, the scenario tests application rather than
trivia, the rationale explains the likely misconception, and no item rewards
pattern matching over understanding. Mark each approved row `review: reviewed`
and `status: active` in its module YAML. After the entire bank is approved, change
the root `version` and each item's `bank_version` from `1.0-draft` to the new
immutable version `1.0`, then run:

```powershell
python -m nexgauge.content validate
python -m nexgauge.content sync --module PF
python -m nexgauge.content sync --module BE
python -m nexgauge.content sync --module DB
python -m nexgauge.content sync --module SE
```

The importer rejects pending/draft content and refuses to mutate an imported
version. To revise a published bank, add a new bank version and review it as a
new immutable set. Test fixtures are not production content.
