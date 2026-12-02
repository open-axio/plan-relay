# Executor contract

You were given a task from this dossier. This file is everything you need to know about how to use it. You do not need any skill or plugin installed.

## Read, in this order

1. `.plan-dossier/plan.yaml` — the objective, constraints, decisions, **excluded**, checks, and `base.env`.
2. Your card: `.plan-dossier/tasks/NN_*.yaml` for the task id you were given. Not the other cards.
3. The ledger lines your card `cites`: `grep '"id":"L-0007"' .plan-dossier/ledger.jsonl`. Each gives a location or a fact. Read the source at that location; the line is a pointer, not the code.
4. Upstream handoffs: `.plan-dossier/handoff/` files for the tasks in your card's `depends_on`. Their **State** section overrides the ledger where they disagree.

## While working

- **Writing your handoff (`handoff/NN.md`) and appending to `ledger.jsonl` are always allowed**; they are not edits outside `touch`.
- **Stay inside `touch`.** Changing a file outside your card's `touch` globs is a deviation. Do it only when the task cannot be done otherwise, and record it.
- **Respect `excluded`.** `kind: path` — don't read or edit it. `kind: approach` — don't do it, even if it looks like the easy way out; the `reason` says what happened last time. If you believe an exclusion is wrong, stop and say so in the handoff instead of working around it.
- **Constraints and decisions are settled.** Don't relitigate them in code. If one proves impossible, that is a `stop_if` situation.
- **Stop when a `stop_if` condition holds**, or when you would have to guess at something the plan says nothing about and the guess is expensive to undo. Write the handoff with status `stopped` and what you found. Stopping early with a clear reason is a good outcome; improvising past the plan is not.
- **Don't edit the plan or the cards.** They are frozen. You may append to `ledger.jsonl` (new lines only; to correct a line, append one with `"supersedes": "<old id>"`).

## Before saying you are done

1. Run every check your card's acceptance points at, plus any `excluded[].detect` checks:
   `python .plan-dossier/bin/dossier.py check --task sN`
   For `evidence` checks, first produce the artifact described in `produce`, at the path it names, and look at it. If the capture itself could not reach the state (the app was on another screen, a quota was full, the service refused), the check is `not run: capture failed — <where it stopped>`, not `failed`, and keep whatever the capture saved. Don't rewrite the planner's capture tools to get past it; report it. For `manual` checks, you cannot pass them yourself: leave them `not run` and say what a person should look at.
   Run the checks **after your last code edit**, on the code you hand over: the run record stores a fingerprint of that code, and whoever takes the work back reuses results whose fingerprint still matches instead of running everything again.
2. See what you changed outside scope: `python .plan-dossier/bin/dossier.py scope --task sN`
3. Write `.plan-dossier/handoff/NN.md` (NN = your card number) with exactly these four sections:

```markdown
# sN — done | stopped | partial

## Outputs
- path (new|changed): what it is now

## Checks
| check | result | evidence / reason |
|---|---|---|
| k1 | passed / failed / not run | command output summary, evidence path, or why not run |

## Deviations
- anything you did that the card did not say, including edits outside `touch`; "none" if none

## State
- what the next task must know: stale ledger ids, new symbols, environment changes, unfinished bits
```

"Done" means every non-manual check passed. If any check failed or was not run, the status is `partial` and the table says why. Do not round up.
