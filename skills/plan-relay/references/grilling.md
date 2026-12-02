# Grilling

Adapted from Matt Pocock's `grilling` skill (MIT). The original interviews the user until the design tree is resolved. This version answers everything it can by itself and asks the user only what is genuinely theirs to decide, because the user who hands work to agents usually wants to be asked as little as possible.

## The tree

Write the work down as a design tree: each decision branches into the decisions that depend on it. The **frontier** is every open node whose prerequisites are settled. Work the frontier in rounds; a node that depends on another open node in the same round waits for the next round.

Keep the tree in a scratch file while you work (`.plan-dossier/.grill.md`, deleted at freeze) so a long session survives compaction.

## Sort every frontier node

**Fact** — something the world can answer. You answer it. Sources, cheapest first:

1. The codebase, its history (`git log -S`, blame, reverted commits), its tests.
2. Past handoffs, logs, issue trackers, the user's earlier messages and complaints.
3. The reference the work must match (a competitor app, a design file, a spec, an API). Read its static material first — strings, constants, decompiled or published code (grep for a known string or name; read only around the hit). Run it, screenshot it or record it only for what pixels alone can show, and then batch the whole interaction into one script that saves its results, instead of one tap and one screenshot per step.
4. Documentation and the web.

Dispatch a subagent with a fresh context for a broad search, and keep working the rest of the frontier meanwhile; only nodes downstream of the search wait. Record expensive findings in the ledger.

**Decision** — something someone has to choose. Default owner is you. Decide, write the reason, move on. Escalate to the user only when the decision:

- spends money or needs an account, credential or signup;
- is irreversible or touches production data, customers or other people;
- deviates from the user's stated goal or from the reference the work must match;
- is pure taste with no reference to measure against;
- changes the scope the user asked for;
- or the user's instructions say they want to decide this kind of thing.

If the user's standing instructions say "decide everything yourself except X", that list replaces the one above.

## Asking the user

Ask all escalated decisions of a round in one message, not one at a time:

```
Q1 — <title>: <context in two or three lines, options if there are several>
→ Recommended: <answer>. <one-line reason>

Q2 — ...

Reply "yes" to take all recommendations, or answer only the ones you want to change.
```

If the user is away or the run is unattended: take the recommendation, mark the decision `decided_by: planner`, `trust: unverified`, and list it under `open_questions` so it is visible on return. Never block a whole plan on one answer; block only the nodes downstream of it.

## Mining past failures

Before writing the dossier, look for what already went wrong on this codebase or this kind of task:

- handoff logs and their "risks / not run" lines;
- reverted or fixup commits, and the commit messages that explain them;
- what the user complained about, with screenshots if any;
- bugs that came back after being fixed.

Each one becomes an `excluded` entry of kind `approach`: what not to do, the observed consequence, and — whenever possible — a `detect` check that fails if someone does it again. A test is the best detector; a grep is acceptable; prose alone is the last resort.

## Done

The frontier is empty: every branch visited, every fact sourced, every decision either made (with reason) or escalated. Nothing important lives only in the conversation. Then write the dossier.
