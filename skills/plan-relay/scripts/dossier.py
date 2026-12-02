#!/usr/bin/env python3
"""plan-relay dossier tool.

Usage (from anywhere inside the repo):
  python .plan-dossier/bin/dossier.py validate
  python .plan-dossier/bin/dossier.py check [--task sN] [--ids k1,k2] [--timeout 600]
  python .plan-dossier/bin/dossier.py scope [--task sN] [--base COMMIT]
  python .plan-dossier/bin/dossier.py packet sN
  python .plan-dossier/bin/dossier.py render

Exit codes: 0 ok, 1 problems found (invalid dossier, failed check, out-of-scope files), 2 usage error.
Needs Python 3.8+ and PyYAML (pip install pyyaml).
"""
import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import tempfile
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("dossier.py needs PyYAML: pip install pyyaml\n")
    sys.exit(2)

DOSSIER = ".plan-dossier"
HANDOFF_SECTIONS = ("Outputs", "Checks", "Deviations", "State")
VERDICTS = {"relevant", "excluded", "unknown"}
CHECK_KINDS = {"command", "evidence", "manual"}
TRUST = {"checked", "unverified"}
COSTS = {"low", "medium", "high"}


# ---------------------------------------------------------------- loading

def find_dossier(explicit=None):
    if explicit:
        d = Path(explicit).resolve()
        if not d.is_dir():
            die(f"no dossier at {d}")
        return d
    here = Path.cwd().resolve()
    for p in [here, *here.parents]:
        if (p / DOSSIER).is_dir():
            return p / DOSSIER
    script_home = Path(__file__).resolve().parent.parent
    if script_home.name == DOSSIER:
        return script_home
    die("no .plan-dossier/ found in this directory or its parents (use --dir)")


def die(msg, code=2):
    sys.stderr.write(msg + "\n")
    sys.exit(code)


def read_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class Dossier:
    def __init__(self, root):
        self.root = Path(root)
        self.repo = self.root.parent
        self.plan_path = self.root / "plan.yaml"
        if not self.plan_path.exists():
            die(f"{self.plan_path} does not exist")
        self.plan = read_yaml(self.plan_path)
        self.cards = {}       # dag id -> (path, card dict or None)
        for node in self.plan.get("dag") or []:
            if not isinstance(node, dict):
                continue
            rel = node.get("task")
            p = self.root / rel if rel else None
            card = read_yaml(p) if p and p.exists() else None
            self.cards[node.get("id")] = (p, card)
        self.ledger, self.ledger_errors = self._read_ledger()

    def _read_ledger(self):
        path = self.root / "ledger.jsonl"
        entries, errors = [], []
        if not path.exists():
            return entries, errors
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                e = json.loads(line)
                if not isinstance(e, dict):
                    raise ValueError("not an object")
                e["_line"] = n
                entries.append(e)
            except ValueError as ex:
                errors.append(f"ledger.jsonl:{n}: invalid JSON ({ex})")
        return entries, errors

    def checks(self):
        return {c.get("id"): c for c in (self.plan.get("checks") or []) if isinstance(c, dict)}

    def card(self, tid):
        if tid not in self.cards:
            die(f"unknown task {tid}; known: {', '.join(map(str, self.cards))}")
        path, card = self.cards[tid]
        if card is None:
            die(f"task file for {tid} is missing: {path}")
        return path, card

    def handoff_for(self, tid):
        path, _ = self.cards.get(tid, (None, None))
        if not path:
            return None
        m = re.match(r"(\d+)", path.name)
        if not m:
            return None
        h = self.root / "handoff" / f"{m.group(1)}.md"
        return h if h.exists() else None


# ---------------------------------------------------------------- validate

def validate(d):
    errs, warns = list(d.ledger_errors), []
    plan = d.plan

    for key in ("objective", "dag"):
        if not plan.get(key):
            errs.append(f"plan.yaml: `{key}` is missing or empty")
    for key in ("excluded", "gaps", "checks"):
        if key not in plan or plan[key] is None:
            errs.append(f"plan.yaml: `{key}` must exist ([] is allowed)")

    ids = {}

    def claim(i, where):
        if not i:
            errs.append(f"{where}: missing id")
            return
        if i in ids:
            errs.append(f"{where}: duplicate id `{i}` (also in {ids[i]})")
        else:
            ids[i] = where

    checks = d.checks()
    for c in plan.get("checks") or []:
        where = f"checks/{c.get('id')}"
        claim(c.get("id"), where)
        kind = c.get("kind")
        if kind not in CHECK_KINDS:
            errs.append(f"{where}: kind must be one of {sorted(CHECK_KINDS)}")
        elif kind in ("command", "evidence") and not c.get("run"):
            errs.append(f"{where}: `{kind}` check needs `run`")
        elif kind == "evidence" and not c.get("produce"):
            errs.append(f"{where}: evidence check needs `produce`")
        elif kind == "manual" and not (c.get("text") and c.get("why_manual")):
            errs.append(f"{where}: manual check needs `text` and `why_manual`")

    def trust_ok(item, where, need_cost):
        t = item.get("trust")
        if t not in TRUST:
            errs.append(f"{where}: trust must be checked or unverified")
        elif t == "checked" and not (item.get("assertion") or {}).get("replay"):
            errs.append(f"{where}: trust checked needs assertion.replay")
        elif t == "unverified":
            if not item.get("by"):
                errs.append(f"{where}: trust unverified needs `by`")
            if need_cost and item.get("rederive_cost") not in COSTS:
                errs.append(f"{where}: unverified constraint needs rederive_cost low|medium|high")

    for c in plan.get("constraints") or []:
        claim(c.get("id"), f"constraints/{c.get('id')}")
        trust_ok(c, f"constraints/{c.get('id')}", True)
    for c in plan.get("decisions") or []:
        claim(c.get("id"), f"decisions/{c.get('id')}")
        trust_ok(c, f"decisions/{c.get('id')}", False)

    for x in plan.get("excluded") or []:
        where = f"excluded/{x.get('id')}"
        claim(x.get("id"), where)
        kind = x.get("kind")
        if kind == "path":
            if not x.get("locator"):
                errs.append(f"{where}: path exclusion needs `locator`")
        elif kind == "approach":
            if not (x.get("text") and x.get("reason")):
                errs.append(f"{where}: approach exclusion needs `text` and `reason`")
        else:
            errs.append(f"{where}: kind must be path or approach")
        if kind == "path" and not x.get("reason"):
            errs.append(f"{where}: needs `reason`")
        det = x.get("detect")
        if det and det not in checks:
            errs.append(f"{where}: detect `{det}` is not a check id")

    acc_ids = set()

    def acceptance(items, where, prefix=None):
        if not items:
            errs.append(f"{where}: acceptance must not be empty")
            return
        for a in items:
            if not isinstance(a, dict):
                errs.append(f"{where}: acceptance items must be {{id, text, checks}}")
                continue
            aid = a.get("id")
            claim(aid, f"{where}/{aid}")
            acc_ids.add(aid)
            if prefix and aid and not str(aid).startswith(prefix + "."):
                warns.append(f"{where}/{aid}: card acceptance ids should look like {prefix}.aN")
            if not a.get("checks"):
                errs.append(f"{where}/{aid}: points at no checks")
            for k in a.get("checks") or []:
                if k not in checks:
                    errs.append(f"{where}/{aid}: check `{k}` does not exist")

    acceptance(plan.get("acceptance"), "plan.acceptance")

    # DAG
    dag = [n for n in (plan.get("dag") or []) if isinstance(n, dict)]
    dag_ids = [n.get("id") for n in dag]
    for n in dag:
        claim(n.get("id"), f"dag/{n.get('id')}")
        for dep in n.get("depends_on") or []:
            if dep not in dag_ids:
                errs.append(f"dag/{n.get('id')}: depends on unknown `{dep}`")
    graph = {n.get("id"): list(n.get("depends_on") or []) for n in dag}
    state = {}

    def visit(v, stack):
        if state.get(v) == 1:
            errs.append(f"dag: cycle through {' -> '.join(stack + [v])}")
            return
        if state.get(v) == 2:
            return
        state[v] = 1
        for w in graph.get(v, []):
            if w in graph:
                visit(w, stack + [v])
        state[v] = 2

    for v in graph:
        visit(v, [])

    ledger_ids = set()
    for e in d.ledger:
        where = f"ledger.jsonl:{e['_line']}"
        lid = e.get("id")
        if not lid:
            errs.append(f"{where}: missing id")
        elif lid in ledger_ids:
            errs.append(f"{where}: duplicate id {lid}")
        sup = e.get("supersedes")
        if sup and sup not in ledger_ids:
            errs.append(f"{where}: supersedes `{sup}` which is not an earlier entry")
        if lid:
            ledger_ids.add(lid)
        if not (e.get("locator") or e.get("fact")):
            errs.append(f"{where}: needs `locator` or `fact`")
        if e.get("locator") and not (e["locator"] or {}).get("path"):
            errs.append(f"{where}: locator needs `path`")
        if e.get("verdict") not in VERDICTS:
            errs.append(f"{where}: verdict must be one of {sorted(VERDICTS)}")
        if "content" in e or "source" in e:
            errs.append(f"{where}: ledger must not store source content")

    for n in dag:
        tid = n.get("id")
        path, card = d.cards.get(tid, (None, None))
        where = f"task {tid}"
        if not n.get("task"):
            errs.append(f"dag/{tid}: missing `task`")
            continue
        if card is None:
            errs.append(f"dag/{tid}: task file {n.get('task')} does not exist")
            continue
        if card.get("id") != tid:
            errs.append(f"{where}: card id `{card.get('id')}` != dag id `{tid}`")
        if sorted(card.get("depends_on") or []) != sorted(n.get("depends_on") or []):
            errs.append(f"{where}: depends_on differs from plan.yaml dag")
        if not card.get("action"):
            errs.append(f"{where}: missing `action`")
        if not card.get("touch"):
            errs.append(f"{where}: `touch` must list what this task may change")
        if not card.get("stop_if"):
            warns.append(f"{where}: no `stop_if` conditions")
        for cid in card.get("cites") or []:
            if cid not in ledger_ids:
                errs.append(f"{where}: cites `{cid}` which is not in ledger.jsonl")
        acceptance(card.get("acceptance"), where, prefix=tid)
        size = len(path.read_text(encoding="utf-8")) // 4
        if size > 1000:
            warns.append(f"{where}: ~{size} tokens (target ~1000)")

    for r in plan.get("risks") or []:
        where = f"risks/{r.get('id')}"
        claim(r.get("id"), where)
        anchors = r.get("mitigated_by") or []
        if not anchors:
            errs.append(f"{where}: mitigated_by is empty (move it to open_questions if unmitigated)")
        for a in anchors:
            if a not in acc_ids:
                errs.append(f"{where}: mitigated_by `{a}` is not an acceptance id")

    if plan.get("excluded") == [] and not plan.get("open_questions"):
        warns.append("plan.yaml: excluded is empty; say 'no exclusions made' in open_questions")
    manual = [c for c in checks.values() if c.get("kind") == "manual"]
    if checks and len(manual) * 4 > len(checks):
        warns.append(f"{len(manual)}/{len(checks)} checks are manual; look for automation")
    size = len(d.plan_path.read_text(encoding="utf-8")) // 4
    if size > 2000:
        warns.append(f"plan.yaml: ~{size} tokens (target ~2000)")

    hdir = d.root / "handoff"
    if hdir.is_dir():
        for h in sorted(hdir.glob("*.md")):
            text = h.read_text(encoding="utf-8")
            found = set(re.findall(r"^##\s+(\w+)", text, re.M))
            missing = [s for s in HANDOFF_SECTIONS if s not in found]
            if missing:
                errs.append(f"handoff/{h.name}: missing section(s) {', '.join(missing)}")

    if not (d.root / "EXECUTOR.md").exists():
        warns.append("EXECUTOR.md missing; copy it from the skill's templates/")

    for w in warns:
        print(f"warn  {w}")
    for e in errs:
        print(f"error {e}")
    print(f"{'invalid' if errs else 'valid'}: {len(errs)} error(s), {len(warns)} warning(s)")
    return 1 if errs else 0


# ---------------------------------------------------------------- check

def checks_for_task(d, tid):
    _, card = d.card(tid)
    wanted = []
    for a in card.get("acceptance") or []:
        for k in a.get("checks") or []:
            if k not in wanted:
                wanted.append(k)
    for x in d.plan.get("excluded") or []:
        if x.get("detect") and x["detect"] not in wanted:
            wanted.append(x["detect"])
    return wanted


def run_checks(d, args):
    checks = d.checks()
    if args.ids:
        wanted = [i.strip() for i in args.ids.split(",") if i.strip()]
    elif args.task:
        wanted = checks_for_task(d, args.task)
    else:
        wanted = list(checks)
    unknown = [w for w in wanted if w not in checks]
    if unknown:
        die(f"unknown check(s): {', '.join(unknown)}")

    results, failed = [], 0
    for cid in wanted:
        c = checks[cid]
        kind = c.get("kind")
        if kind == "manual":
            results.append({"id": cid, "result": "manual", "detail": c.get("text", "")})
            print(f"MANUAL  {cid}  {c.get('text', '')}")
            continue
        if kind == "evidence":
            print(f"        {cid} needs evidence first: {c.get('produce', '')}")
        expects = str(c.get("expects", "exit 0")).strip()
        m = re.fullmatch(r"exit\s+(\d+)", expects)
        try:
            proc = subprocess.run(c["run"], shell=True, cwd=d.repo, capture_output=True,
                                  text=True, timeout=args.timeout, executable=_shell())
            code, out = proc.returncode, (proc.stdout + proc.stderr)
        except subprocess.TimeoutExpired:
            code, out = None, f"timed out after {args.timeout}s"
        tail = "\n".join(out.strip().splitlines()[-8:])
        if code is None:
            result = "failed"
        elif m:
            result = "passed" if code == int(m.group(1)) else "failed"
        else:
            result = "read" if code == 0 else "failed"
        failed += result == "failed"
        results.append({"id": cid, "result": result, "exit": code, "expects": expects, "tail": tail})
        label = {"passed": "PASS", "failed": "FAIL", "read": "READ"}[result]
        print(f"{label:<7} {cid}  {c['run']}   (exit {code}, expects {expects})")
        if result != "passed" and tail:
            print("        " + tail.replace("\n", "\n        "))

    runs = d.root / "runs"
    runs.mkdir(exist_ok=True)
    stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    record = {"at": stamp, "task": args.task, "commit": _git(d.repo, "rev-parse", "--short", "HEAD"),
              "tree": code_tree(d), "results": results}
    (runs / f"{stamp}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(r["result"] == "passed" for r in results)
    print(f"{passed} passed, {failed} failed, "
          f"{sum(r['result'] == 'manual' for r in results)} manual, "
          f"{sum(r['result'] == 'read' for r in results)} to read  -> runs/{stamp}.json")
    return 1 if failed else 0


def _shell():
    for s in ("/bin/bash", "/usr/bin/bash"):
        if os.path.exists(s):
            return s
    return None


def _git(repo, *args):
    try:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def code_tree(d, commit=None):
    """Git tree id of the code the checks ran against, ignoring the dossier itself.

    Executors run checks before committing, so the HEAD commit in a run record says little.
    This hashes the working tree (or `commit`) as it actually is, minus `.plan-dossier/`
    (handoffs and run records change after the checks ran). Two states with the same code
    give the same id, committed or not. None outside git.
    """
    rel = os.path.relpath(d.root, d.repo)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        def g(*a):
            return subprocess.run(["git", *a], cwd=d.repo, env=env, capture_output=True, text=True)
        if commit is None:
            head = g("rev-parse", "--verify", "-q", "HEAD")
            if head.returncode == 0:
                g("read-tree", "HEAD")
            if g("add", "-A", "--", ".").returncode != 0:
                return None
        elif g("read-tree", commit).returncode != 0:
            return None
        g("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", rel)
        out = g("write-tree")
        return out.stdout.strip() if out.returncode == 0 else None


def runs(d, args):
    """List recorded check runs and whether they still describe the current code."""
    folder = d.root / "runs"
    records = []
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if args.task and rec.get("task") != args.task:
            continue
        records.append((f.name, rec))
    if not records:
        print("no recorded runs")
        return 0
    if not args.all:  # latest per task (None = a whole-plan run)
        latest = {}
        for name, rec in records:
            latest[rec.get("task")] = (name, rec)
        records = sorted(latest.values())
    current = code_tree(d, args.commit)
    for name, rec in records:
        tree = rec.get("tree")
        state = "MATCH" if tree and tree == current else ("STALE" if tree else "UNKNOWN")
        res = rec.get("results") or []
        summary = ", ".join(f"{r['id']}={r['result']}" for r in res)
        print(f"{state:<8} {name}  task={rec.get('task') or '-'}  {summary}")
    print("MATCH: recorded results describe this code; rerun only what you doubt. "
          "STALE: code changed since; rerun. UNKNOWN: recorded by an older dossier.py.")
    return 0


# ---------------------------------------------------------------- scope

def glob_to_re(pattern):
    p = pattern.strip().lstrip("./")
    out, i = "", 0
    while i < len(p):
        if p.startswith("**/", i):
            out += r"(?:.*/)?"
            i += 3
        elif p.startswith("**", i):
            out += r".*"
            i += 2
        elif p[i] == "*":
            out += r"[^/]*"
            i += 1
        elif p[i] == "?":
            out += r"[^/]"
            i += 1
        else:
            out += re.escape(p[i])
            i += 1
    if p.endswith("/"):
        out += ".*"
    return re.compile(out + r"\Z")


def expand_braces(pattern):
    """`a/{b,c}.kt` -> [`a/b.kt`, `a/c.kt`]; nested braces are expanded left to right."""
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m:
        return [pattern]
    head, tail = pattern[:m.start()], pattern[m.end():]
    return [x for alt in m.group(1).split(",") for x in expand_braces(head + alt + tail)]


def matches(path, patterns):
    return any(glob_to_re(q).match(path) for p in patterns for q in expand_braces(p))


def scope(d, args):
    base = args.base or (d.plan.get("base") or {}).get("commit")
    if not base:
        die("no base commit: pass --base or set base.commit in plan.yaml")
    if _git(d.repo, "rev-parse", "--verify", f"{base}^{{commit}}") is None:
        die(f"base commit {base} not found in {d.repo}")
    top = Path(_git(d.repo, "rev-parse", "--show-toplevel") or d.repo)
    prefix = os.path.relpath(d.repo, top).replace(os.sep, "/")
    prefix = "" if prefix == "." else prefix + "/"
    changed = set()
    for line in (_git(d.repo, "diff", "--name-only", base) or "").splitlines():
        changed.add(line)
    for line in (_git(d.repo, "ls-files", "--others", "--exclude-standard") or "").splitlines():
        changed.add(prefix + line)
    changed = sorted(p[len(prefix):] if p.startswith(prefix) else p for p in changed)
    changed = [p for p in changed if not p.startswith(DOSSIER + "/")]

    if args.task:
        _, card = d.card(args.task)
        allowed = card.get("touch") or []
        label = f"task {args.task}"
    else:
        allowed = [g for _, c in d.cards.values() if c for g in (c.get("touch") or [])]
        label = "all tasks"
    excluded_paths = [x.get("locator") for x in d.plan.get("excluded") or []
                      if x.get("kind") == "path" and x.get("locator")]

    outside = [p for p in changed if not matches(p, allowed)]
    hit_excluded = [p for p in changed if matches(p, excluded_paths)]
    print(f"{len(changed)} file(s) changed since {base}; scope = touch of {label}")
    for p in outside:
        print(f"OUTSIDE   {p}")
    for p in hit_excluded:
        print(f"EXCLUDED  {p}")
    if not outside and not hit_excluded:
        print("all changes inside scope")
    return 1 if outside or hit_excluded else 0


# ---------------------------------------------------------------- packet / render

def packet(d, args):
    path, card = d.card(args.task)
    parts = []
    ex = d.root / "EXECUTOR.md"
    if ex.exists():
        parts.append(("EXECUTOR.md", ex.read_text(encoding="utf-8")))
    parts.append(("plan.yaml", d.plan_path.read_text(encoding="utf-8")))
    parts.append((f"tasks/{path.name}", path.read_text(encoding="utf-8")))
    cites = set(card.get("cites") or [])
    superseding = {e.get("supersedes"): e for e in d.ledger if e.get("supersedes")}
    lines = []
    for e in d.ledger:
        if e.get("id") in cites:
            lines.append(json.dumps({k: v for k, v in e.items() if k != "_line"}, ensure_ascii=False))
            newer = superseding.get(e.get("id"))
            if newer:
                lines.append(json.dumps({k: v for k, v in newer.items() if k != "_line"},
                                        ensure_ascii=False))
    if lines:
        parts.append(("ledger lines cited by this task", "\n".join(lines)))
    others = len(d.ledger) - len(lines)
    if others > 0:
        parts.append(("ledger", f"{others} other ledger entries not included; "
                                f"read .plan-dossier/ledger.jsonl if you need them"))
    for dep in card.get("depends_on") or []:
        h = d.handoff_for(dep)
        if h:
            parts.append((f"handoff/{h.name} (upstream {dep})", h.read_text(encoding="utf-8")))
    for title, body in parts:
        print(f"===== {title} =====\n{body.rstrip()}\n")
    return 0


def render(d, _args):
    p = d.plan
    out = [f"# {p.get('task_id', '')} — v{p.get('version', 1)}", "", p.get("objective", ""), ""]

    def section(title, rows):
        if rows:
            out.extend([f"## {title}", "", *rows, ""])

    section("Constraints", [f"- **{c.get('id')}** {c.get('text')} — {c.get('why', '')} "
                            f"*({c.get('trust')})*" for c in p.get("constraints") or []])
    section("Decisions", [f"- **{c.get('id')}** {c.get('text')} — {c.get('why', '')} "
                          f"*(by {c.get('decided_by', '?')})*" for c in p.get("decisions") or []])
    section("Excluded", [f"- **{x.get('id')}** {x.get('locator') or x.get('text')} — {x.get('reason', '')}"
                         + (f" (detected by {x['detect']})" if x.get("detect") else "")
                         for x in p.get("excluded") or []])
    checks = d.checks()
    section("Checks", ["| id | kind | what |", "|---|---|---|"] +
            [f"| {k} | {c.get('kind')} | `{c.get('run')}` |" if c.get("run") else
             f"| {k} | {c.get('kind')} | {c.get('text', '')} |" for k, c in checks.items()]
            if checks else [])
    section("Acceptance", [f"- **{a.get('id')}** {a.get('text')} → {', '.join(a.get('checks') or [])}"
                           for a in p.get("acceptance") or []])
    rows = ["| task | action | depends on | touch | acceptance |", "|---|---|---|---|---|"]
    for n in p.get("dag") or []:
        _, c = d.cards.get(n.get("id"), (None, None))
        c = c or {}
        carry = " (carryover)" if n.get("carryover") else ""
        rows.append(f"| {n.get('id')}{carry} | {c.get('action', '?')} | "
                    f"{', '.join(n.get('depends_on') or []) or '—'} | "
                    f"{', '.join(c.get('touch') or [])} | "
                    f"{'; '.join(str(a.get('text')) for a in c.get('acceptance') or [])} |")
    section("Tasks", rows)
    section("Risks", [f"- **{r.get('id')}** {r.get('text')} → {', '.join(r.get('mitigated_by') or [])}"
                      for r in p.get("risks") or []])
    section("Gaps", [f"- {g}" for g in p.get("gaps") or []])
    section("Open questions", [f"- {q}" for q in p.get("open_questions") or []])
    views = d.root / "views"
    views.mkdir(exist_ok=True)
    (views / "plan.view.md").write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {views / 'plan.view.md'}")
    return 0


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="plan-relay dossier tool")
    ap.add_argument("--dir", help="path to .plan-dossier (default: search upward)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    c = sub.add_parser("check")
    c.add_argument("--task")
    c.add_argument("--ids")
    c.add_argument("--timeout", type=int, default=600)
    s = sub.add_parser("scope")
    s.add_argument("--task")
    s.add_argument("--base")
    rn = sub.add_parser("runs")
    rn.add_argument("--task")
    rn.add_argument("--all", action="store_true", help="every record, not just the latest per task")
    rn.add_argument("--commit", help="compare with this commit instead of the working tree")
    pk = sub.add_parser("packet")
    pk.add_argument("task")
    sub.add_parser("render")
    args = ap.parse_args(argv)
    d = Dossier(find_dossier(args.dir))
    fn = {"validate": lambda: validate(d), "check": lambda: run_checks(d, args),
          "scope": lambda: scope(d, args), "runs": lambda: runs(d, args), "packet": lambda: packet(d, args),
          "render": lambda: render(d, args)}[args.cmd]
    return fn()


if __name__ == "__main__":
    sys.exit(main())
