"""Tests for dossier.py and image_diff.py. Run: python -m pytest tests"""
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "plan-relay" / "scripts"
EXAMPLE = ROOT / "examples" / "csv-export" / ".plan-dossier"


def run(*args, cwd=None):
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, capture_output=True, text=True)


def dossier(*args, cwd=None):
    return run(SCRIPTS / "dossier.py", *args, cwd=cwd)


@pytest.fixture
def repo(tmp_path):
    """A git repo with a small dossier whose checks really run."""
    r = tmp_path / "repo"
    (r / "src" / "a").mkdir(parents=True)
    (r / "src" / "a" / "x.txt").write_text("hello\n")
    (r / "src" / "b.txt").write_text("b\n")
    git = lambda *a: subprocess.run(["git", *a], cwd=r, check=True, capture_output=True)
    git("init", "-q")
    git("-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()

    d = r / ".plan-dossier"
    (d / "tasks").mkdir(parents=True)
    (d / "bin").mkdir()
    shutil.copy(SCRIPTS / "dossier.py", d / "bin" / "dossier.py")
    plan = {
        "task_id": "t", "version": 1, "base": {"commit": base}, "objective": "o",
        "constraints": [], "decisions": [],
        "excluded": [{"id": "x1", "kind": "path", "locator": "src/legacy/**", "reason": "old"},
                     {"id": "x2", "kind": "approach", "text": "no y", "reason": "broke", "detect": "k3"}],
        "checks": [{"id": "k1", "kind": "command", "run": "grep -q hello src/a/x.txt", "expects": "exit 0"},
                   {"id": "k2", "kind": "command", "run": "test -f src/a/new.txt", "expects": "exit 0"},
                   {"id": "k3", "kind": "command", "run": "! grep -rq FORBIDDEN src", "expects": "exit 0"},
                   {"id": "k4", "kind": "manual", "text": "look", "why_manual": "eyes"}],
        "acceptance": [{"id": "a1", "text": "x", "checks": ["k1"]}],
        "dag": [{"id": "s1", "task": "tasks/01_a.yaml", "depends_on": []}],
        "risks": [{"id": "r1", "text": "r", "mitigated_by": ["s1.a1"]}],
        "gaps": [], "open_questions": [],
    }
    card = {"id": "s1", "action": "do a", "depends_on": [], "cites": ["L-1"], "touch": ["src/a/**"],
            "acceptance": [{"id": "s1.a1", "text": "y", "checks": ["k1", "k2"]}], "stop_if": ["z"]}
    (d / "plan.yaml").write_text(yaml.safe_dump(plan, sort_keys=False))
    (d / "tasks" / "01_a.yaml").write_text(yaml.safe_dump(card, sort_keys=False))
    (d / "ledger.jsonl").write_text('{"id":"L-1","locator":{"path":"src/a/x.txt"},"verdict":"relevant","intent":"i"}\n')
    (d / "EXECUTOR.md").write_text("contract\n")
    return r


def edit(path, fn):
    data = yaml.safe_load(path.read_text())
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False))


# ------------------------------------------------------------------ validate

def test_example_is_valid():
    r = dossier("--dir", EXAMPLE, "validate")
    assert r.returncode == 0, r.stdout
    assert "valid: 0 error(s)" in r.stdout


def test_fixture_is_valid(repo):
    r = dossier("validate", cwd=repo)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("mutate, message", [
    (lambda p: p.pop("excluded"), "`excluded` must exist"),
    (lambda p: p.pop("checks"), "`checks` must exist"),
    (lambda p: p["acceptance"][0].update(checks=["k9"]), "check `k9` does not exist"),
    (lambda p: p["acceptance"][0].update(checks=[]), "points at no checks"),
    (lambda p: p["excluded"][1].update(detect="k9"), "detect `k9` is not a check id"),
    (lambda p: p["excluded"][1].pop("reason"), "approach exclusion needs"),
    (lambda p: p["risks"][0].update(mitigated_by=["s1.a9"]), "is not an acceptance id"),
    (lambda p: p["dag"].append({"id": "s2", "task": "tasks/02.yaml", "depends_on": ["s9"]}), "depends on unknown"),
    (lambda p: p["constraints"].append({"id": "c1", "text": "t", "trust": "unverified", "by": {"who": "x"}}), "rederive_cost"),
    (lambda p: p["constraints"].append({"id": "c1", "text": "t", "trust": "checked"}), "assertion.replay"),
    (lambda p: p["checks"].append({"id": "k1", "kind": "command", "run": "true"}), "duplicate id `k1`"),
    (lambda p: p["checks"].append({"id": "k9", "kind": "manual", "text": "t"}), "why_manual"),
])
def test_plan_errors(repo, mutate, message):
    edit(repo / ".plan-dossier" / "plan.yaml", mutate)
    r = dossier("validate", cwd=repo)
    assert r.returncode == 1
    assert message in r.stdout, r.stdout


@pytest.mark.parametrize("mutate, message", [
    (lambda c: c.update(cites=["L-9"]), "cites `L-9`"),
    (lambda c: c.update(touch=[]), "`touch` must list"),
    (lambda c: c.update(depends_on=["s9"]), "depends_on differs"),
    (lambda c: c.update(id="s7"), "!= dag id"),
    (lambda c: c.update(acceptance=[]), "acceptance must not be empty"),
])
def test_card_errors(repo, mutate, message):
    edit(repo / ".plan-dossier" / "tasks" / "01_a.yaml", mutate)
    r = dossier("validate", cwd=repo)
    assert r.returncode == 1
    assert message in r.stdout, r.stdout


def test_cycle_detected(repo):
    def cyc(p):
        p["dag"] = [{"id": "s1", "task": "tasks/01_a.yaml", "depends_on": ["s2"]},
                    {"id": "s2", "task": "tasks/02_b.yaml", "depends_on": ["s1"]}]
    edit(repo / ".plan-dossier" / "plan.yaml", cyc)
    r = dossier("validate", cwd=repo)
    assert "cycle" in r.stdout


def test_ledger_errors(repo):
    led = repo / ".plan-dossier" / "ledger.jsonl"
    led.write_text(led.read_text() + "not json\n"
                   '{"id":"L-2","fact":"f","verdict":"maybe"}\n'
                   '{"id":"L-3","fact":"f","verdict":"relevant","supersedes":"L-8"}\n'
                   '{"id":"L-1","fact":"f","verdict":"relevant"}\n')
    out = dossier("validate", cwd=repo).stdout
    for msg in ("invalid JSON", "verdict must be", "supersedes `L-8`", "duplicate id L-1"):
        assert msg in out, out


def test_handoff_sections(repo):
    h = repo / ".plan-dossier" / "handoff"
    h.mkdir()
    (h / "01.md").write_text("# s1 — done\n\n## Outputs\n- x\n\n## Deviations\n- none\n")
    out = dossier("validate", cwd=repo).stdout
    assert "missing section(s) Checks, State" in out


# ------------------------------------------------------------------ check

def test_check_task(repo):
    r = dossier("check", "--task", "s1", cwd=repo)
    assert r.returncode == 1  # k2 fails: new.txt does not exist yet
    assert "PASS    k1" in r.stdout and "FAIL    k2" in r.stdout and "PASS    k3" in r.stdout
    (repo / "src" / "a" / "new.txt").write_text("n\n")
    r = dossier("check", "--task", "s1", cwd=repo)
    assert r.returncode == 0, r.stdout
    assert list((repo / ".plan-dossier" / "runs").glob("*.json"))


def test_detect_check_catches_regression(repo):
    (repo / "src" / "a" / "new.txt").write_text("FORBIDDEN\n")
    r = dossier("check", "--task", "s1", cwd=repo)
    assert "FAIL    k3" in r.stdout
    assert r.returncode == 1


def test_check_manual_and_ids(repo):
    r = dossier("check", "--ids", "k1,k4", cwd=repo)
    assert r.returncode == 0
    assert "MANUAL  k4" in r.stdout


def test_runs_match_the_code_they_ran_on(repo):
    git = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=repo,
                                    check=True, capture_output=True)
    assert "no recorded runs" in dossier("runs", cwd=repo).stdout
    (repo / "src" / "a" / "new.txt").write_text("n\n")
    assert dossier("check", "--task", "s1", cwd=repo).returncode == 0
    r = dossier("runs", cwd=repo)
    assert "MATCH" in r.stdout and "k2=passed" in r.stdout
    # handoffs and run records are written after the checks: they don't make the run stale
    (repo / ".plan-dossier" / "handoff").mkdir()
    (repo / ".plan-dossier" / "handoff" / "01.md").write_text("# s1 — done\n")
    assert "MATCH" in dossier("runs", cwd=repo).stdout
    # committing the same code keeps the match; the executor usually commits after checking
    git("add", "-A"); git("commit", "-qm", "s1")
    assert "MATCH" in dossier("runs", cwd=repo).stdout
    assert "MATCH" in dossier("runs", "--commit", "HEAD", cwd=repo).stdout
    (repo / "src" / "a" / "x.txt").write_text("changed after the run\n")
    assert "STALE" in dossier("runs", cwd=repo).stdout
    assert "MATCH" in dossier("runs", "--commit", "HEAD", cwd=repo).stdout


# ------------------------------------------------------------------ scope

def test_scope(repo):
    r = dossier("scope", "--task", "s1", cwd=repo)
    assert r.returncode == 0 and "all changes inside scope" in r.stdout
    (repo / "src" / "a" / "x.txt").write_text("changed\n")
    assert dossier("scope", "--task", "s1", cwd=repo).returncode == 0
    (repo / "src" / "b.txt").write_text("changed\n")
    r = dossier("scope", "--task", "s1", cwd=repo)
    assert r.returncode == 1 and "OUTSIDE   src/b.txt" in r.stdout
    (repo / "src" / "legacy").mkdir()
    (repo / "src" / "legacy" / "old.py").write_text("x\n")
    r = dossier("scope", cwd=repo)
    assert "EXCLUDED  src/legacy/old.py" in r.stdout


def test_glob():
    sys.path.insert(0, str(SCRIPTS))
    from dossier import matches
    assert matches("src/a/b/c.py", ["src/a/**"])
    assert matches("src/a.py", ["src/*.py"])
    assert not matches("src/x/a.py", ["src/*.py"])
    assert matches("a.py", ["**/a.py"]) and matches("x/y/a.py", ["**/a.py"])
    assert matches("docs/x.md", ["docs/"])
    assert matches("ime/B.kt", ["ime/{A,B,C}.kt"]) and not matches("ime/D.kt", ["ime/{A,B,C}.kt"])
    assert matches("x/y/z.md", ["{x,q}/**/*.{md,txt}"])


# ------------------------------------------------------------------ packet / render

def test_packet_and_render():
    r = dossier("--dir", EXAMPLE, "packet", "s2")
    assert r.returncode == 0
    assert "===== EXECUTOR.md =====" in r.stdout
    cited = r.stdout.split("===== ledger lines cited by this task =====")[1].split("=====")[0]
    assert '"id": "L-0005"' in cited and "L-0003" not in cited
    assert "handoff/01.md (upstream s1)" in r.stdout
    r = dossier("--dir", EXAMPLE, "packet", "s1")
    cited = r.stdout.split("===== ledger lines cited by this task =====")[1].split("=====")[0]
    assert '"id": "L-0006"' in cited  # superseding line follows the cited one
    assert dossier("--dir", EXAMPLE, "render").returncode == 0


# ------------------------------------------------------------------ image_diff

def _img(path, color, size=(100, 80), patch=None):
    a = np.full((size[1], size[0], 3), color, dtype=np.uint8)
    if patch:
        x, y, w, h, c = patch
        a[y:y + h, x:x + w] = c
    Image.fromarray(a).save(path)


def test_image_diff(tmp_path):
    ref, same, moved = tmp_path / "r.png", tmp_path / "s.png", tmp_path / "m.png"
    _img(ref, 255, patch=(10, 10, 20, 20, 0))
    _img(same, 253, patch=(10, 10, 20, 20, 2))
    _img(moved, 255, patch=(14, 10, 20, 20, 0))
    tool = SCRIPTS / "image_diff.py"
    assert run(tool, ref, same).returncode == 0
    r = run(tool, ref, moved, "--diff", tmp_path / "d.png")
    assert r.returncode == 1 and (tmp_path / "d.png").exists()
    assert run(tool, ref, moved, "--region", "50,0,50,80").returncode == 0     # outside the shift
    assert run(tool, ref, moved, "--mask", "0,0,50,80").returncode == 0        # shift masked out
    big = tmp_path / "big.png"
    _img(big, 255, size=(200, 160), patch=(20, 20, 40, 40, 0))
    r = run(tool, ref, big, "--json")
    assert r.returncode == 0 and '"resized": true' in r.stdout
    assert run(tool, ref, same, "--region", "500,500,10,10").returncode == 2
