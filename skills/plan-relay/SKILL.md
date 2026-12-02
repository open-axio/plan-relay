---
name: plan-relay
description: >-
  Plan work that another agent, model or fresh session will execute, so nothing the planner learned is lost in the handoff. Use when the user asks for a plan, a task breakdown, or a handoff to another agent (Cursor, Codex, a subagent, a later session), or when work will cross context compaction. Runs a self-answering grilling pass, then writes a small verifiable `.plan-dossier/` with excluded approaches, scoped task cards, executable acceptance checks and an executor contract that works even if the executor never installed this skill.
---

# Plan Relay

A plan fails in handoff for four reasons, and each part of this skill closes one:

| Failure | What closes it |
|---|---|
| The planner never surfaced a hidden decision | **Grill** — walk the decision tree until no branch is silently assumed |
| The executor repeats an approach that was already tried and broke | **Excluded approaches** — with the reason and a way to detect the regression |
| The executor "finishes" something nobody can check | **Executable checks** — every acceptance item names a command or evidence to produce |
| The executor wanders outside the task, and the planner can't tell what changed | **Scope + mandatory handoff** — each card lists what it may touch; each finished card leaves a four-section handoff |

Write the dossier in the user's language. Keep this file's rules; load references only when the stage needs them.

## Stage 0 — Pick the form (one line, no question)

State the choice and the reason in one line, then go:

- **Full**: execution happens in another agent/session, several executors, or the work will outlive one context window.
- **Minimal**: one task card, same rules, no DAG beyond one node.
- **Plain text**: research or a tiny change with no handoff. Write the plan in the reply; no directory.

Ask only when the scope itself is unclear. If the user named a form, use it.

## Stage 1 — Grill (load `references/grilling.md`)

Build the design tree and resolve it in rounds of "frontier" questions. Sort each node:

- **Fact** — answer it yourself: read code, run the app, look at the reference product, read logs and past handoffs. Never ask the user a fact.
- **Decision** — decide it yourself unless it is on the escalation list in grilling.md (money, accounts/credentials, irreversible actions, deviating from the stated goal or reference, pure taste with no reference, scope change). Escalate those in **one batch**, each with a recommended answer, worded so "yes" accepts all.

Also **mine past failures** (handoff logs, reverted commits, user complaints, bug reports) into excluded approaches before writing anything. This is the cheapest anti-regression measure there is.

Grilling ends when the frontier is empty. Record every resolved node in the dossier; nothing stays only in the chat.

## Stage 2 — Write the dossier (load `references/dossier-format.md` and `references/checks.md`)

```
.plan-dossier/
  EXECUTOR.md        copied from templates/ — the contract any executor reads first
  bin/dossier.py     copied from scripts/ — validate / check / runs / scope / packet / render
  plan.yaml          L0, frozen: objective, constraints, decisions, excluded, checks, dag, risks, gaps
  tasks/NN_*.yaml    L1, frozen with L0: one card per DAG node, with touch-scope and stop_if
  ledger.jsonl       L2, append-only: where things are and what was concluded (never source text)
  handoff/NN.md      L3, written by the executor after each card: Outputs, Checks, Deviations, State
  runs/              check results, one JSON per `check` run, each with a fingerprint of the code it ran on
  refs/              reference evidence (screenshots, recordings, sample outputs) that checks compare against
  views/             rendered, disposable
```

Order of work:

1. Fix the boundary: the verifiable deliverable, the hard constraints, the dependency order.
2. Append ledger entries for anything expensive to find again while you explore.
3. Write `checks` first, then `acceptance` that points at them. Run every command check once now and record that it currently fails (or passes, for regression guards) — a check you never ran is `trust: unverified`.
4. Write `plan.yaml`, then the task cards. Every card needs `touch`, `acceptance` (with check ids) and `stop_if`. **Slice vertically**: each card, once done, must change something the user can see or try (a screen, a command, a response). Layer-by-layer cards ("storage, then controller, then UI") leave nothing to try until the last one, so every intake before it has to be a code review, which costs about as much as writing the code.
5. Copy `templates/EXECUTOR.md` to `.plan-dossier/EXECUTOR.md` and `scripts/dossier.py` to `.plan-dossier/bin/dossier.py`.
6. Run `python .plan-dossier/bin/dossier.py validate` until clean, then `render` for a human view if a person will approve it. Walk `references/checklist.md`.
7. Freeze. Changes after this go through a version bump (archive `plan.yaml` as `plan.vN.yaml`), never in-place edits.

## Stage 3 — Hand off

Give the executor one instruction: **"Read `.plan-dossier/EXECUTOR.md` and do task sN."** If the executor cannot read files (a chat window), paste the output of `dossier.py packet sN` instead.

Do not paraphrase the plan into the prompt. A second copy drifts from the first.

Then end the planning session. The dossier is the memory: whoever takes the work back reads it, not this conversation (see "Cost" below).

## Stage 4 — Take it back

Use the `relay-intake` skill: validate, rerun checks, compare the diff against `touch`, read handoffs, then accept, fix, or re-plan, and fold what went wrong into `excluded` for the next version.

## Cost

The point of handing work off is to spend less of the planner's budget, and a planner's cost is roughly *number of steps × length of the conversation*, because every step re-reads the whole context. So:

- **One session per phase.** Plan in one session, take back in a fresh one. The dossier, the handoffs and the repo carry the state; the old chat does not need to.
- **Cheapest source first.** For facts about a reference, read static material before driving anything live: docs, the reference's own strings and constants, decompiled or published code (grep for a known string or name, read only around the hit). Screenshots and recordings are for what only pixels show, captured once into `refs/` and reused.
- **Batch live interactions.** Driving a device or GUI one tap and one screenshot at a time is the most expensive thing a planner can do. Write the whole sequence as one script that saves its results to files, and run it once — or hand it to the executor, who usually has a real terminal on that machine.
- **Light intake when the slice is visible.** If the user can try the result and the checks are executable, intake is: run the mechanical checks once, read the handoff, look at the evidence, read code only where a check failed, where scope was crossed, or where the change touches a dangerous path.

- **Delegate by checkability.** Logic whose acceptance is unit tests hands off well: the executor iterates against the tests and intake is mostly reading results. "Match the reference" UI hands off well only when the card carries the measured shape model *and* the executor can run the evidence loop itself on the machine that has the device. If either is missing, the loop comes back to the planner one device round at a time, and the handoff costs more than doing it.
- **The device loop belongs to whoever has the device.** An executor working on the machine the phone is plugged into can capture, compare and fix without anyone ferrying screenshots. Make the capture tools reliable enough for it to do that (checks.md, rules 8–11). If the planner cannot reach the device, it must not become the loop through the user: every "you run it, I look" round costs the user a context switch and the planner a full compare on an ever-longer conversation.
- **Set the fidelity bar from the objective, at freeze.** If the goal is "usable internally", visual acceptance is a generous geometry tolerance plus a person's glance, and the checks go to function (does the edit land, does undo work). Pixel parity with a reference is the most expensive loop there is; plan it only when the objective asks for it. Exempt identity differences (logo, product name, brand colors) in the check itself with masks, or the check can never pass and every round re-argues it.

Handing off pays when tasks are big relative to the plan, checks are executable by the executor, and slices are visible. For a small invisible change, or a visual change whose shape you haven't measured yet, doing it yourself is cheaper.

## Invariants

- One source of truth. A list (keys, enums, ids) is written once and referenced by id elsewhere.
- Frozen means frozen: L0 and cards change only by version bump; ledger lines change only by appending a `supersedes` line.
- `excluded`, `gaps`, `checks` always exist (`[]` allowed, omission not).
- Every acceptance item points at a check. A check is `command` (exit code / output), `evidence` (an artifact plus a comparison command) or `manual` (a person must look). `manual` needs a one-line reason why it cannot be automated.
- The ledger stores locations and conclusions, never copied source.
- An independent reviewer gets only the original request, the diff and the acceptance list — not the plan, ledger or exclusions.
- Size targets (not caps): plan.yaml ≈ 2K tokens, each card ≈ 1K. On overflow, tell the user and offer to move detail into the ledger. Never trim `excluded`, `constraints`, `checks`, `gaps` to fit.

## Files

| Stage | Load |
|---|---|
| Plain text | nothing else |
| Grill | `references/grilling.md` |
| Write / bump | `references/dossier-format.md` + `references/checks.md` |
| Before freezing | `references/checklist.md` |
| Templates | `templates/EXECUTOR.md`, `templates/plan.yaml`, `templates/task.yaml`, `templates/handoff.md` |
| Tools | `scripts/dossier.py` (copy into the dossier), `scripts/image_diff.py` (copy when a check compares images) |
