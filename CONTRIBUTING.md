# Contributing

NexGauge 2.0 follows the prompt-by-prompt build in `AI_AGENT_PROMPTS.md`.

## Branching and commits

- Branch from `main`: `phase-N/prompt-N.M-slug`
  (e.g. `phase-1/prompt-1.1-app-skeleton`).
- Each prompt produces 1–3 focused commits using Conventional Commits:
  - `feat(engine): ...`
  - `feat(db): ...`
  - `fix(security): ...`
  - `docs: ...`
  - `test: ...`
  - `chore: ...`
- Do not commit to `main` directly in the legacy flow; work lands through a
  pull request unless running autonomously with explicit approval.
- Never force-push, rewrite history, or discard uncommitted work.

## Review expectations

- Review the plan, not just the code. Check against `MVP_PLAN.md`. Ask: is
  anything added that is not in scope? Any new dependency? Any silent deviation?
- Verify test results yourself; re-run verification commands. Do not trust a
  pasted summary.
- Inspect the diff (`git diff`, every file) before committing. Read the tests:
  could they fail if the code were wrong?
- Keep commits focused. Update docs when behavior changes, in the same commit.
- Never accept code merely because tests pass.
- Record architectural decisions when they change in `docs/adr/` and in the AI
  collaboration log in `ENGINEERING_DECISIONS.md`.

## When things go wrong

- Tests fail: diagnose the root cause before changing anything. State the
  hypothesis, then fix the code or the test and say which and why. Never delete
  or weaken a test without a written reason.
- A proposed change conflicts with the plan: write an ADR first, update
  `MVP_PLAN.md`, then continue — or keep the plan.
- Output is incomplete (stubs, TODOs): reject and require implementation or a
  written out-of-scope reason.
- A claim has no command output: require it to be run and shown.
- Files outside scope were touched: revert them and re-prompt with the
  exclusion stated.
- A new library is wanted: default answer is no; require the specific
  requirement it solves.
