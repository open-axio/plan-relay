---
name: relay-intake
description: >-
  Take work back from another agent or session that executed a plan — check what it really did before building on it. Use when the user says another agent (Cursor, Codex, a subagent, a colleague) has finished or broken something and asks you to take over, review, continue, or "接回" the work; especially when a `.plan-dossier/` exists. Validates the dossier, reruns checks, compares the diff with each card's scope, reads the handoffs, and turns what went wrong into excluded approaches for the next round.
---

# Relay intake

Do this in a fresh session where possible: read the dossier and the handoffs, not the planning conversation.

**Depth.** Default to a light intake: mechanical checks once, the handoffs, the evidence, and code only where a check failed, scope was crossed, a `stop_if` should have fired, or the change touches a dangerous path (writes to user data, money, security). Read everything only when the slice is invisible or the checks are weak — and then note in the next plan that the slicing or the checks need fixing.

The executor's report is a claim. Intake turns it into facts before you build on it. Work in this order and keep notes in `.plan-dossier/intake/<date>.md` (or in the reply, if there is no dossier).

## 1. Freeze the evidence

Before touching anything, record where things stand: `git status`, `git log --oneline <base.commit>..HEAD`, uncommitted changes. If there are uncommitted changes, preserve them (`git stash` or a WIP commit on a side branch) so nothing the executor did is lost while you investigate.

## 2. Mechanical checks

```
python .plan-dossier/bin/dossier.py validate
python .plan-dossier/bin/dossier.py scope            # files changed outside every card's touch
python .plan-dossier/bin/dossier.py runs             # executor's recorded check runs: MATCH / STALE against this code
python .plan-dossier/bin/dossier.py check --ids …    # rerun what is STALE, missing, or what you doubt
```

`runs` compares the code fingerprint stored with each run to the code now. A `MATCH` run is the executor's result on exactly this code; rerun it only if you doubt it (a suspiciously fast suite, a check that would pass on an empty filter). Rerunning everything costs the most when your environment has to be rebuilt first (toolchains, SDKs, copying the repo across machines); reuse is the cheapest intake there is.

A green exit code is not proof the tests ran. Where the runner writes reports (JUnit XML, pytest junit), confirm the new test suites appear with a non-zero test count.

If the executor's checks needed evidence (screenshots, recordings) and the evidence is missing or old, produce it again yourself. Do not accept "passed" for an evidence check you cannot see.

**Read the comparison's numbers before any picture.** The comparison command already says which feature is off and by how many pixels. Open an image only when the numbers cannot explain a failure, and then a small crop of the region at reduced scale, not the full screenshot: every image stays in the conversation and is paid for on every later step.

Without a dossier: run the project's own tests and build, diff against the last commit you trust, and ask what each changed file was for.

### Sort failures before judging the card

A red check has four possible owners, and only one of them counts against the card:

| Owner | Examples | What to do |
|---|---|---|
| The environment | full local quota or journal, backend busy, logged out, flaky test that passes alone | Clear it or note it; rerun; record it in the ledger and the capture script's preconditions |
| The planner's tooling | capture script that only works from the state the planner left the device in, a check that measures fonts, a state probe fooled by a look-alike pixel | Fix the tool first and test the fix offline on saved screenshots (checks.md rule 10), then judge the card |
| A pre-existing bug | behaviour the card never touched (check `git log` for who last changed that code) | Note it as a gap or a new card; don't fix it inside this intake unless it blocks a check |
| The card's work | the change does not do what the acceptance says | Fix or re-plan (step 4) |

## 3. Read the handoffs against reality

For each card, compare its handoff with what you just measured:

| Handoff says | You found | Meaning |
|---|---|---|
| check passed | check fails | regression after the run, or a false report |
| not run | — | still open; decide who runs it |
| no deviations | scope lists files | unreported deviation — read those diffs first |
| done | `stop_if` condition holds | the executor improvised past a stop |

Read the diff of every out-of-scope file and every file touched by a failed check. Those are where breakage hides.

## 4. Verdict per card

- **Accept** — checks pass, deviations are understood and acceptable.
- **Fix** — small, clear problems: fix them yourself, then rerun its checks.
- **Re-plan** — the card's premise was wrong, or the fix would change constraints or scope: bump the plan version.

When verification needs a person (they run a script, plug in a device), **batch every fix you can make before asking for the next round**. Each round costs them a context switch and costs you a full compare. Put everything the round must capture — states, logs, diagnostics for side issues — into one script that saves to files.

Tell the user in a few lines: what was accepted, what you fixed, what needs a decision. Lead with anything that changes what they should expect.

## 5. Teach the next round

Every problem you found becomes durable knowledge before the next handoff:

- An approach that broke something → `excluded` entry, kind `approach`, with the observed consequence and a `detect` check that would have caught it.
- A location or fact you had to rediscover → ledger line.
- A check that passed while the thing was broken → a better check (the old one was measuring the wrong thing).
- A `stop_if` that should have fired but didn't exist → add it to the card template you use for this area.
- The executor guessed because the card lacked numbers (a shape, a timing, a color) → the next card in this area carries the measured model.
- **You ended up doing most of the card yourself** → say so to the user, with the reason (spec gap, broken tooling, the task needed a device loop only you ran). Next time, either close that reason before handing off, or keep that kind of task. Delegation only saves the planner's budget when the executor can verify its own work.

These go into the next version of the dossier, so the next executor cannot repeat them silently.

## Independent review (optional)

If the user wants a second opinion uninfluenced by the plan, give a fresh reviewer only: the original request, the diff (with full before/after of changed files), and the acceptance list. Not the plan, the ledger, the exclusions or the handoffs.
