# Notice

This project adapts two MIT-licensed works.

## plan-dossier

- Source: https://github.com/Halonnnnn/plan-dossier (commit 4432094)
- Copyright (c) 2026 Halonnnnn, MIT License
- Used for: the layered `.plan-dossier/` format (frozen plan, task cards, append-only ledger, handoffs, views), trust grading, review isolation, and the planning checklist.
- Changed: executor contract and mandatory four-section handoffs; checks as first-class objects that acceptance must point to (command / evidence / manual); excluded approaches with detectors; per-card `touch` and `stop_if`; intake skill; Python tool in place of the Node CLI; condensed rule text.

## grilling (behind grill-me)

- Source: https://github.com/mattpocock/skills, `skills/productivity/grilling/SKILL.md`
- Copyright (c) 2026 Matt Pocock, MIT License
- Used for: design tree, frontier rounds, recommended answers worded so "yes" accepts, facts vs decisions.
- Changed: the planner owns decisions by default and escalates only a fixed set of kinds to the user, in one batch; unattended runs take the recommendation and record it as an open question; added mining of past failures into excluded approaches.
