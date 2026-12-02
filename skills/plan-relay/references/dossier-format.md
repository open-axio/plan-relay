# Dossier format

Derived from plan-dossier by Halonnnnn (MIT). Layers are split by how they go stale: the plan is frozen, the ledger only grows, handoffs carry what changed. `bin/dossier.py validate` enforces everything marked **(validated)**.

## L0 `plan.yaml`

```yaml
task_id: csv-export
version: 1
language: en                      # language the dossier is written in
base:
  repo: acme/shop
  branch: feat/csv-export
  commit: 3f2a9c1                 # what the planner looked at
  env:                            # facts that would cost the executor trial and error
    - "Run `make dev` first; tests need the local Postgres it starts"
    - "test_legacy_tax fails on main already; ignore it"
objective: "Orders page gets an Export CSV button that downloads the filtered orders"

constraints:
  - id: c1
    text: "Do not change the public /api/orders response shape"
    why: "The mobile app parses it and ships on its own schedule"
    trust: checked
    assertion: {replay: "pytest tests/api/test_orders_contract.py", expects: "exit 0"}
  - id: c2
    text: "Exports run in the request; no background job system"
    why: "Max 5k rows per shop; the job queue is being replaced next quarter"
    trust: unverified
    by: {who: planner, at: "2026-11-30"}
    rederive_cost: medium

decisions:
  - id: d1
    text: "Reuse the page's current filters as export parameters"
    why: "Matches the reference (Shopify admin) and needs no new UI"
    decided_by: planner          # planner | user | reference
    trust: unverified
    by: {who: planner, at: "2026-11-30"}

excluded:
  - id: x1
    kind: path                   # path: don't read or edit this
    locator: "src/legacy/reports/**"
    reason: "Old PDF reports; not on the order page's call chain"
  - id: x2
    kind: approach               # approach: don't do it this way
    text: "Building the CSV in the browser from the table rows"
    reason: "Tried in PR #812: the table is paginated, so it exported 50 rows only"
    detect: k3                   # a check that fails if this comes back (optional, preferred)

checks:                          # single source; acceptance items point here (validated)
  - id: k1
    kind: command
    run: "pytest tests/orders/test_export.py"
    expects: "exit 0"
  - id: k2
    kind: evidence
    produce: "Screenshot of the orders page header at 1440px wide -> .plan-dossier/evidence/header.png"
    run: "python .plan-dossier/bin/image_diff.py .plan-dossier/refs/header.png .plan-dossier/evidence/header.png --tol 6"
    expects: "exit 0"
  - id: k3
    kind: command
    run: "! grep -rn 'Blob(\\[rows' src/"
    expects: "exit 0"
  - id: k4
    kind: manual
    text: "Open the downloaded file in Excel; Chinese product names are not garbled"
    why_manual: "Needs Excel on Windows"

acceptance:                      # global; each points at checks (validated)
  - {id: a1, text: "Export downloads exactly the filtered rows", checks: [k1]}
  - {id: a2, text: "Header matches the design", checks: [k2]}

dag:                             # (validated: files exist, deps exist, acyclic)
  - {id: s1, task: tasks/01_export_endpoint.yaml, depends_on: []}
  - {id: s2, task: tasks/02_export_button.yaml, depends_on: [s1]}

risks:
  - {id: r1, text: "Large shops time out", mitigated_by: [s1.a2]}   # ids of acceptance items (validated)

gaps:                            # dimensions deliberately not covered; executor judges
  - "Column order beyond the first five columns"

open_questions: []               # pending answers or rulings (incl. unconfirmed planner decisions)
```

Rules:

- **(validated)** `excluded`, `gaps`, `checks` exist; ids are unique across the whole dossier.
- **(validated)** `trust: checked` needs `assertion.replay`, and the planner actually ran it. `trust: unverified` needs `by`; constraints also need `rederive_cost` (low / medium / high).
- **(validated)** `excluded` of kind `path` needs `locator`; kind `approach` needs `text` and `reason`; `detect`, if present, names a check.
- `gaps` are known uncovered dimensions that need no answer. `open_questions` need an answer. Do not mix them.
- No search narrative, no source quotes. Those belong in the ledger, or nowhere.

## L1 `tasks/NN_<summary>.yaml`

```yaml
id: s1
action: "Add GET /orders/export.csv that streams the filtered orders"
depends_on: []                   # must equal the dag node's (validated)
cites: [L-0003, L-0007]          # ledger ids (validated)
touch:                           # globs (`**`, `*`, `?`, `{a,b}`) the executor may change; anything else is a deviation
  - "src/orders/**"
  - "tests/orders/**"
outputs:
  - "src/orders/export.py"
acceptance:                      # (validated: non-empty, each with checks)
  - {id: s1.a1, text: "Filtered rows only", checks: [k1]}
  - {id: s1.a2, text: "5k rows in under 3 s locally", checks: [k5]}
stop_if:                         # stop and write a handoff instead of improvising
  - "The filter state is not available server-side"
  - "Any check in `excluded.detect` fails"
notes: "Mirror the filter parsing in orders/views.py (see L-0003)"   # optional, short
```

- Acceptance ids are `sN.aM`, so risks and handoffs can point at them.
- `touch` is the scope guard. `dossier.py scope` compares it with `git diff`.
- `stop_if` lists the situations where the planner would rather be asked than surprised.

## L2 `ledger.jsonl`

One JSON object per line, append-only:

```json
{"id":"L-0003","locator":{"path":"src/orders/views.py","span":[40,92]},"verdict":"relevant","intent":"Where the page's filters are parsed","by":{"who":"planner","at":"2026-11-30"}}
{"id":"L-0004","fact":"Max rows per shop in prod is 4,812 (query run 2026-11-30)","verdict":"relevant","intent":"Sizing the export","by":{"who":"planner","at":"2026-11-30"}}
{"id":"L-0009","locator":{"path":"src/orders/views.py","span":[40,98]},"verdict":"relevant","intent":"Filter parsing moved","supersedes":"L-0003","by":{"who":"executor","at":"2026-12-01"}}
```

- **(validated)** valid JSON per line, unique `id`, `locator` or `fact` present, `verdict` in relevant / excluded / unknown, `supersedes` points at an earlier id.
- Record by reacquisition cost: a location found after many searches, a module ruled out, a measurement. Don't record a path anyone can open directly.
- Optional `invalidation`: concrete conditions under which the conclusion stops holding ("views.py is split", "the filter param is renamed").

## L3 `handoff/NN.md`

Written by the executor when a card is done or stopped. Four sections, all required **(validated when present)**:

```markdown
# s1 — done            (done | stopped | partial)

## Outputs
- src/orders/export.py (new): streams CSV, 5 columns

## Checks
| check | result | evidence / reason |
|---|---|---|
| k1 | passed | `pytest tests/orders/test_export.py` 6 passed |
| k5 | not run | no 5k-row fixture locally; seeded 500 rows, 0.4 s |

## Deviations
- touch: also edited src/common/csv.py (shared escaping helper had a bug) — outside scope
- none other

## State
- L-0003 stale: filter parsing moved to views.py:40-98 (see L-0009)
- s2 can call `export_url(filters)` from src/orders/export.py
```

Results are `passed`, `failed`, `not run` (with reason). "Looks right" is not a result.

## Version bumps

- Archive `plan.yaml` as `plan.vN.yaml` and replaced cards under `archive/vN/`.
- New version: increment `version`; mark unchanged DAG nodes `carryover: true` (same card, same deps, same upstream outputs, same cited conclusions).
- Fold what the last round taught into `excluded` and the ledger.
