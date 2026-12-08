# ADR 0004: Use pip (not uv) for the backend environment

Date: 2026-11-15
Status: Accepted

## Context

`docs/PRODUCT_SPEC.md` Prompt 1.1 says "uv or pip; pick ONE and justify". The workspace
already has a Python 3.12 `venv` managed by pip (pip 25.0.1) and no `uv`
installed. `uv` is faster and produces a lockfile, but introducing it would add a
tool install step and risk conflicting with the existing pip venv.

## Decision

Use pip with a PEP 621 `pyproject.toml` (hatchling build backend) and an editable
install (`pip install -e backend[dev]`). Pin lower bounds in `pyproject.toml`;
do not maintain a separate lockfile in the MVP (CI installs fresh from the
indexes). Re-evaluate if install reproducibility becomes a problem.

## Alternatives considered

- `uv`: faster and produces a lockfile, but requires installing a new tool and
  managing a separate environment. Rejected for now to avoid disrupting the
  existing setup; revisit if CI install time matters.

## Consequences

One standard toolchain (`pip`) across local and CI. No lockfile in the MVP means
reproducibility relies on pinned lower bounds; a future prompt may add
`pip-tools` or `uv` if drift appears.
