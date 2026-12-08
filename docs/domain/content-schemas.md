# NexGauge 2.0 — Content schemas

Source of truth: `docs/PRODUCT_SPEC.md §15`, §17, §18, §24. These are the machine-readable
shapes of the versioned YAML content under `content/`. The validating loaders
are implemented in Prompt 4.1 (taxonomy) and 4.3 (bank); the sketches here are
documentation form only (no code yet). Pydantic v2 model sketches are shown.

## File layout

```
content/
  taxonomy/1.0/{skills,directions}.yaml      # 12 skills, 2 directions, targets
  question_bank/1.0/<module>.yaml             # 18 items per module (PF/BE/DB/SE)
  question_bank/dev-fixtures/                 # test-only items (NOT for release)
  rubrics/project-1.0.yaml                    # PRJ-* criteria
  rules/ruleset-1.0.yaml                       # thresholds + freshness windows
  rules/signal-map-1.0.yaml                    # GitHub signal -> skill mapping
  recommendations/1.0/templates.yaml           # per (skill,type,from,to) templates
  explanations/1.0/templates.yaml              # per rule id R1-R9, G1-G4
```

## Taxonomy

```python
class SkillSchema(BaseModel):
    key: str                       # e.g. "BE.api_design"; never reused
    dimension_key: str             # PF | BE | DB | SE
    dimension_label: str
    label: str
    description: str
    introduced_in: str             # "1.0"
    retired_in: str | None = None
    assessable: bool = True
    artifact_ceiling: int          # 2 or 3 (proficient only for SE.vc/testing/delivery)

class DirectionTarget(BaseModel):
    skill_key: str
    target_level: int              # 1 or 2 (MVP targets never exceed 2)
    criticality: Literal["core", "supporting"]

class DirectionSchema(BaseModel):
    key: str                        # backend | general_software
    label: str
    description: str
    introduced_in: str
    targets: list[DirectionTarget]

class TaxonomySchema(BaseModel):
    version: str                    # "1.0"
    skills: list[SkillSchema]
    directions: list[DirectionSchema]
    skill_mappings: list[...] = []  # empty at 1.0
```

Validation: 12 skills, 4 dimensions for 1.0; every target references an existing
skill and a level in {1,2}; key never reused; targets never exceed the skill's
artifact ceiling where stated.

## Question bank item

```python
class ItemOption(BaseModel):
    id: str            # "a".."e"
    text: str

class AnswerKeySingle(BaseModel):
    correct: str       # option id

class AnswerKeyMulti(BaseModel):
    correct: list[str] # option ids; all-or-nothing

class AnswerKeyExact(BaseModel):
    accept: list[str]  # normalized accepted strings or regex (flagged)

class AssessmentItem(BaseModel):
    id: str            # stable, e.g. "PF.core_constructs-L1-001"
    bank_version: str
    module_key: str    # PF | BE | DB | SE (dimension)
    skill_key: str     # references a taxonomy skill
    level: Literal[1, 2]
    kind: Literal["single", "multi", "exact"]
    stem: str          # unique across the bank
    options: list[ItemOption] | None = None  # required for single/multi; 4 (single) or 5 (multi)
    answer_key: dict    # shape per kind
    explanation: str    # why right AND why best distractor is wrong
    status: Literal["active", "draft", "retired"] = "active"
    review: Literal["pending", "reviewed"] = "pending"
    replaces_id: str | None = None
```

Bank validation (§17.1): exactly 3 items per skill-level group; at most **1**
`single` per group (guess probability: 2-of-3 correct with one single ≈ 1%);
every skill in a module has both levels 1 and 2; answer_key shape matches kind;
explanation required; no duplicate stems; item ids stable. Keys and
explanations never appear in any API response before submission.

## Rubric (project)

```python
class Criterion(BaseModel):
    key: str            # "PRJ-VC-2"
    skill_key: str
    level: Literal[2, 3]
    method: Literal["D", "H"]      # deterministic | heuristic
    description: str
    needs_pointer: bool            # whether the student supplies a path
    check: dict                    # check type + parameters

class ProjectRubric(BaseModel):
    version: str        # "1.0"
    criteria: list[Criterion]
```

Criteria (§17.5): PRJ-VC-2/3 (SE.version_control, D), PRJ-CI-2/3 (SE.delivery, D),
PRJ-TEST-2 (H) / PRJ-TEST-3 (D) (SE.testing), PRJ-DB-2 (DB.modeling, H),
PRJ-TXN-2 (DB.transactions_integrity, H), PRJ-API-2 (BE.api_design, H). Level-3
attestation only from D criteria → `proficient` reachable only for
SE.version_control, SE.testing, SE.delivery.

## Ruleset constants

```python
class RulesetThresholds(BaseModel):
    version: str
    l1_pass: int = 2          # level 1 met when l1_correct >= 2 of 3
    l2_pass: int = 2          # level 2 met when l1 met and l2_correct >= 2
    min_answered_per_level: int = 3
    freshness_days_observed_signal: int = 30
    freshness_days_assessed: int = 180
    freshness_days_evaluated_artifact: int = 90
    assessment_cooldown_hours: int = 24
    sync_cooldown_minutes: int = 15
```

Single source of truth; docstring "proposed, unvalidated".

## Recommendation templates

```python
class CompletionRule(BaseModel):  # discriminated union
    kind: Literal[
        "attempt_establishes_skill",   # {module, skill}
        "skill_level_at_least",        # {skill, level, requires_new_evidence: True}
        "new_fresh_strong_evidence",    # {skill}
    ]

class RecommendationTemplate(BaseModel):
    key: tuple[str, str, str | None, int | None]  # (skill_key, type, from_state, to_level)
    problem: str
    action: str
    expected_outcome: str
    completion_rule: CompletionRule
    effort_hint: str
    review: Literal["pending", "reviewed"] = "pending"
```

Validation: every referenced skill exists; every `close_gap` template targets a
level ≤ the skill's ceiling; banned-word check (no "predict", "placement",
"score", "chance", "likely to be hired"); only `reviewed` templates may publish.

## Explanation templates

```python
class ExplanationTemplate(BaseModel):
    rule_id: str            # R1..R9, G1..G4
    template: str           # placeholders from a whitelist only
```

Placeholder whitelist: `skill_label`, `level_name`, `target_name`,
`direction_label`, `date`, `count`. Validator rejects unknown placeholders and
any template missing for a rule id. Banned-word check over all templates.
