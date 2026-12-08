# Assessment content workflow

The four draft modules contain 72 items across 12 skills. F03 reviewed every item
and corrected 11 prompts, answer keys, or explanations. No items were added,
removed, or replaced. All stable item IDs remain intact. They are deliberately
`status: draft` and `review: pending`; the API and importer expose only reviewed,
active items. Automated structural validation is not an owner review or a
psychometric validation.

From `backend/`, run `python -m nexgauge.content validate` to validate item ids,
skill/level alignment, option and answer-key shapes, unique stems, the three-item
group counts, and the one-single-choice maximum. `exact` answers use bounded,
case-folded, whitespace-normalized string matching; regular expressions are not
accepted. Explanations are only returned after submission.

Each module covers three skills with three items per skill at each of two
levels. The bank consists of short exact-answer items. It has limited coverage
of intermediate reasoning, no calibrated difficulty, and no equivalent retake
pool. Verify that plausible short answers receive credit in addition to
reviewing the explanations. See [HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
and the [Dockerfile reference](https://docs.docker.com/reference/dockerfile/).

## Owner review gate

Review every item and key in `docs/content-review/{pf,be,db,se}.md`. Confirm the
answer is correct and unambiguous, the scenario tests application rather than
trivia, the rationale explains the likely misconception, and no item rewards
pattern matching over understanding. Mark each approved row `review: reviewed`
and `status: active` in its module YAML. After the entire bank is approved, change
the root `version` and each item's `bank_version` from `1.1-draft` to the new
immutable version `1.1`, then run:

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
