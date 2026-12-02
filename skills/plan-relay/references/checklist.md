# Before freezing

## Mechanical — `python .plan-dossier/bin/dossier.py validate` must be clean

It checks: DAG files exist, dependencies exist and are acyclic, cards match their DAG nodes, cites resolve, ledger lines are valid, ids are unique, every acceptance item points at existing checks, risks point at existing acceptance ids, trust grading is complete, `excluded`/`gaps`/`checks` exist, excluded `detect` points at a check, handoffs (if any) have all four sections.

## Judgment — walk these yourself

1. **Grill done.** Is there a decision the executor will hit that the plan does not mention? If yes, it is a gap or an open question; write it down.
2. **Past failures mined.** Every known past regression on this area is an `excluded` approach, ideally with a `detect` check.
3. **Checks ran.** Every `command` check was run once; the ones for new behaviour fail now, the guards pass. Every `excluded[].detect` check passes now (`dossier.py check --ids <the detect ids>`), and every new-behaviour check fails for the right reason, not because a runner silently matched nothing.
   Every `evidence` check produced its artifact once against the current build from a cold start (target app restarted), and you looked at it. A capture that only worked because of the state you happened to leave the device in will fail for the executor.
4. **Reference specs are models.** Visual cards give the measured shape model and colors (see checks.md, "Matching a reference visually"), and you rendered those numbers over the reference once. Gesture cards have a driven-input check that includes holding still.
5. **Manual checks justified.** Each has a real `why_manual`. Count them; if more than a quarter of checks are manual, look again for automation.
6. **Slices are visible.** After each card the user can see or try something new. If a card only changes internals, merge it with the card that makes it visible.
7. **Scope is tight.** `touch` covers what the card needs and no more. Shared files that two cards both touch are a sign the split is wrong.
8. **Stop conditions exist.** Each card names at least one situation where the executor should stop rather than improvise.
9. **Executor can start cold.** Reading only EXECUTOR.md, plan.yaml, its card and the cited ledger lines, could a capable engineer who has never seen this project start? If they would need to ask "where is X" or "which command", add it.
10. **One source of truth.** No list is written out twice.
11. **Size.** plan.yaml ≈ 2K tokens, cards ≈ 1K. If over, tell the user and offer to move detail into the ledger.
12. **Escalations sent.** Every decision that is the user's was asked (or, if unattended, is in `open_questions`).

## Common mistakes

- Plan as long prose. Every executor pays for it at every handoff.
- "How" without "why not the other way". The executor regresses the first time the chosen way gets hard.
- Acceptance as adjectives ("smooth", "matches the design") with no check behind them.
- "Match the reference" with only bounding boxes. The executor fits the box with the wrong shape, and the planner ends up measuring the shape at intake anyway.
- Handoff as checkboxes. A tick carries no outputs, no deviations, no stale entries.
- Giving an independent reviewer the plan. It anchors them on the planner's conclusions.
